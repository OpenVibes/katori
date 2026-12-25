package com.openvibes.katori.data

import android.content.ContentResolver
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.Matrix
import android.net.Uri
import android.util.LruCache
import androidx.exifinterface.media.ExifInterface
import com.openvibes.katori.KatoriApp
import com.openvibes.katori.logic.Times
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import java.io.File
import java.io.IOException
import java.time.Instant
import java.time.LocalDateTime
import java.time.ZoneId
import java.time.format.DateTimeFormatter

/** Reading, turning and shrinking photos. */
object Pictures {
    const val SIDE = 2048

    private fun bounds(file: File) = BitmapFactory.Options().apply { inJustDecodeBounds = true }.also { BitmapFactory.decodeFile(file.path, it) }
    private fun turn(file: File): Int = runCatching { ExifInterface(file.path).rotationDegrees }.getOrDefault(0)

    /** Upright, at most [side] pixels long. */
    fun read(file: File, side: Int): Bitmap? {
        val b = bounds(file)
        val long = maxOf(b.outWidth, b.outHeight)
        if (long <= 0) return null
        var sample = 1
        while (long / (sample * 2) >= side) sample *= 2
        val raw = try {
            BitmapFactory.decodeFile(file.path, BitmapFactory.Options().apply { inSampleSize = sample }) ?: return null
        } catch (_: OutOfMemoryError) {
            return null
        }
        val scale = minOf(1f, side.toFloat() / maxOf(raw.width, raw.height))
        val degrees = turn(file)
        if (scale == 1f && degrees == 0) return raw
        return Bitmap.createBitmap(raw, 0, 0, raw.width, raw.height, Matrix().apply { postScale(scale, scale); postRotate(degrees.toFloat()) }, true)
    }

    /** At most 2048 px, upright, JPEG, without the camera's notes about place and phone. Replaced in one step. */
    fun shrink(file: File) {
        val b = bounds(file)
        if (b.outMimeType == "image/jpeg" && maxOf(b.outWidth, b.outHeight) <= SIDE && turn(file) == 0 && !notes(file)) return
        val small = read(file, SIDE) ?: return          // the server says what is wrong with it
        write(small, file)
    }

    private fun notes(file: File) = runCatching { ExifInterface(file.path).run { hasAttribute(ExifInterface.TAG_MAKE) || hasAttribute(ExifInterface.TAG_GPS_LATITUDE) } }.getOrDefault(false)

    private fun write(picture: Bitmap, to: File) {
        val new = File(to.path + ".new")
        new.outputStream().use { out ->
            picture.compress(Bitmap.CompressFormat.JPEG, 85, out)
            out.fd.sync()
        }
        if (!new.renameTo(to)) throw IOException("Couldn't save the photo.")
    }

    /** A picture from the gallery or another app, saved in [to]. Answers when it was taken, if it says so. */
    fun take(from: Uri, resolver: ContentResolver, to: File, zone: ZoneId): Instant? {
        val raw = File(to.path + ".raw")
        try {
            (resolver.openInputStream(from) ?: throw IOException("That photo can't be opened.")).use { i -> raw.outputStream().use { i.copyTo(it) } }
            val taken = runCatching { ExifInterface(raw.path) }.getOrNull()?.let { takenAt(it.getAttribute(ExifInterface.TAG_DATETIME_ORIGINAL), it.getAttribute(ExifInterface.TAG_OFFSET_TIME_ORIGINAL), zone) }
            write(read(raw, SIDE) ?: throw IOException("Use a JPEG, PNG or WebP photo."), to)
            return taken
        } finally {
            raw.delete()
        }
    }

    /** The camera writes "2026:12:25 13:05:11", in local time, on newer phones with the offset beside it. */
    fun takenAt(text: String?, offset: String?, zone: ZoneId): Instant? = runCatching {
        LocalDateTime.parse(text!!, DateTimeFormatter.ofPattern("yyyy:MM:dd HH:mm:ss")).atZone(if (offset != null) ZoneId.of(offset) else zone).toInstant()
    }.getOrNull()
}

/** The photos of the last 14 days, on the phone. A photo never changes, so its number and size are its name. */
class Album(private val app: KatoriApp) {
    private val memory = object : LruCache<String, Bitmap>(48 * 1024) {
        override fun sizeOf(key: String, value: Bitmap) = value.byteCount / 1024
    }

    fun ready(id: Long, size: String): Bitmap? = memory.get("$id-$size")

    /** From memory, the phone, or the server. Null when it can't be had now. */
    suspend fun load(id: Long, size: String): Bitmap? = ready(id, size) ?: withContext(Dispatchers.IO) {
        val dir = app.book.album
        val own = File(dir, "$id-$size.jpg")
        val full = File(dir, "$id-full.jpg")
        val file = when {
            own.exists() -> own
            full.exists() -> full
            else -> try {
                app.api()?.photo(id, size, own) ?: return@withContext null
                own
            } catch (_: IOException) {
                // A smaller one is better than none.
                File(dir, "$id-card.jpg").takeIf { it.exists() } ?: return@withContext null
            }
        }
        Pictures.read(file, if (size == "full") Pictures.SIDE else 1000)?.also { memory.put("$id-$size", it) }
    }

    /** Loads what isn't here yet, newest first, and deletes what has left the bundle. */
    suspend fun fetch(b: Bundle) = withContext(Dispatchers.IO) {
        val dir = app.book.album
        val api = app.api() ?: return@withContext
        val ids = b.days.flatMap { d -> d.meals.mapNotNull { it.photo?.id } }
        val keep = ids.toSet()
        dir.listFiles().orEmpty().forEach { f -> if (f.name.substringBefore('-').toLongOrNull() !in keep) f.delete() }
        for (id in ids) {
            if (File(dir, "$id-card.jpg").exists() || File(dir, "$id-full.jpg").exists()) continue
            try {
                api.photo(id, "card", File(dir, "$id-card.jpg"))
            } catch (e: ApiError) {
                if (e.status == 404) continue else return@withContext
            } catch (_: IOException) {
                return@withContext
            }
        }
    }

    fun forget() = memory.evictAll()
}
