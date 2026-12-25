package com.openvibes.katori.data

import com.openvibes.katori.logic.Overlay
import com.openvibes.katori.logic.Plates
import com.openvibes.katori.logic.Times
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.serialization.KSerializer
import kotlinx.serialization.Serializable
import java.io.File
import java.time.Instant

/**
 * What the phone keeps, one folder per diary (server and person): the server's last copy, what is still on its way, and what was said already.
 * Small files, each replaced in one step, so a crash or an empty battery leaves the old one whole.
 */
class Book(private val root: File, private val clock: () -> Instant = Instant::now) {
    @Serializable private data class Outbox(val ops: List<Op> = emptyList())
    @Serializable private data class Copy(val tag: String = "", val at: String = "", val bundle: Bundle = Bundle())

    /** [watch]: meals sent from here that have no numbers yet. [nudged]: the last day each reminder rang. */
    @Serializable private data class Marks(val watch: Set<Long> = emptySet(), val nudged: Map<String, String> = emptyMap())

    private var owner = ""
    private var copy = Copy()
    private var outbox = Outbox()
    private var marks = Marks()
    private var loaded = false

    private val shown = MutableStateFlow(Bundle())
    private val waits = MutableStateFlow<List<Op>>(emptyList())

    /** The copy with this phone's own changes on it: what every screen and the widget read. */
    val view: StateFlow<Bundle> = shown
    /** Everything made here and not on the server yet, oldest first. */
    val outgoing: StateFlow<List<Op>> = waits

    private val dir get() = File(root, owner)
    private val out get() = File(dir, "out")
    val album: File get() = File(dir, "photos").apply { mkdirs() }

    val base: Bundle @Synchronized get() = copy.bundle
    val tag: String @Synchronized get() = copy.tag
    val synced: String @Synchronized get() = copy.at
    val ops: List<Op> @Synchronized get() = outbox.ops
    val watched: Set<Long> @Synchronized get() = marks.watch

    /** Meals that wait, without the one whose sheet is still open. */
    val waiting: Int @Synchronized get() = outbox.ops.count { !it.sent && !it.held && it.refused == null }

    /** Opens the diary of [who]; another one's waiting meals stay in their own folder. Reads only the outbox: [load] does the rest. */
    @Synchronized
    fun open(who: String) {
        owner = who.replace(Regex("[^A-Za-z0-9-]"), "_")
        copy = Copy(); marks = Marks(); loaded = false
        outbox = if (owner.isEmpty()) Outbox() else read("outbox.json", Outbox.serializer()) ?: Outbox()
        if (owner.isNotEmpty()) out.mkdirs()
        publish()
    }

    /** The big copy takes a moment to read, so the camera doesn't wait for it. */
    @Synchronized
    fun load() {
        if (loaded || owner.isEmpty()) return
        copy = read("copy.json", Copy.serializer()) ?: Copy()
        marks = read("marks.json", Marks.serializer()) ?: Marks()
        loaded = true
        publish()
    }

    // ---- the outbox

    fun photo(op: Op): File? = op.photo?.let { File(out, it) }
    fun newPhoto(id: String): File = File(out.apply { mkdirs() }, "$id.jpg")

    @Synchronized
    fun add(op: Op) {
        check(owner.isNotEmpty()) { "Not signed in" }
        save(outbox.ops + op)
    }

    /** Changes one that hasn't been tried yet, or how far it got. */
    @Synchronized
    fun update(id: String, change: (Op) -> Op) = save(outbox.ops.map { if (it.id == id) change(it) else it })

    @Synchronized
    fun find(id: String): Op? = outbox.ops.firstOrNull { it.id == id }

    @Synchronized
    fun drop(id: String) {
        val op = find(id) ?: return
        save(outbox.ops.filterNot { it.id == id })
        photo(op)?.delete()
    }

    /** Undo: gone at once if it can't have arrived, else it is deleted on the server too. True when it is simply gone. */
    @Synchronized
    fun cancel(id: String): Boolean {
        val op = find(id) ?: return false
        if (!op.tried || op.refused != null) drop(id) else update(id) { it.copy(cancelled = true) }
        return !op.tried
    }

    /** What is on the sheet goes out: it was sent, the app was left, or Android killed the app in the middle. */
    @Synchronized
    fun release(): Boolean {
        if (outbox.ops.none { it.held }) return false
        save(outbox.ops.map { it.copy(held = false) })
        return true
    }

    /** A photo that was saved, but Android ended the app before its meal was: it becomes a meal of the moment it was taken. */
    @Synchronized
    fun rescue(before: Long): Boolean {
        // Half-made copies of photos that were being turned or shrunk.
        out.listFiles().orEmpty().filter { !it.name.endsWith(".jpg") && it.lastModified() < before }.forEach { it.delete() }
        val known = outbox.ops.mapNotNull { it.photo }.toSet()
        val lost = out.listFiles().orEmpty().filter { it.name.endsWith(".jpg") && it.name !in known && it.lastModified() < before }
        val (whole, broken) = lost.partition(::isWhole)
        broken.forEach { it.delete() }
        if (whole.isEmpty()) return false
        val zone = Times.zone(copy.bundle.settings.tz)
        save(outbox.ops + whole.map { Plates.photo(it.name.removeSuffix(".jpg"), Instant.ofEpochMilli(it.lastModified()), zone) })
        return true
    }

    /** A JPEG that was written to its end. */
    private fun isWhole(f: File): Boolean = f.length() > 1000 && java.io.RandomAccessFile(f, "r").use { r ->
        r.seek(f.length() - 2)
        r.read() == 0xFF && r.read() == 0xD9
    }

    /** The photo is on the server as [id]: keep ours instead of loading it back. */
    @Synchronized
    fun adopt(op: Op, id: Long) {
        photo(op)?.takeIf { it.exists() }?.renameTo(File(album, "$id-full.jpg"))
    }

    // ---- the copy

    /** A new copy from the server. It has everything in [included]; what was added since stays on top. */
    @Synchronized
    fun replace(bundle: Bundle, tag: String, included: Set<String>) {
        load()
        copy = Copy(tag, clock().toString(), bundle)
        write("copy.json", Copy.serializer(), copy)
        val (done, left) = outbox.ops.partition { it.id in included && !it.cancelled }
        save(left)
        done.forEach { photo(it)?.delete() }
    }

    /** Nothing changed on the server since the last copy. */
    @Synchronized
    fun fresh() {
        copy = copy.copy(at = clock().toString())
        write("copy.json", Copy.serializer(), copy)
    }

    /** A meal the server just answered with, shown until the next copy, which follows at once. */
    @Synchronized
    fun put(meal: Meal) {
        copy = copy.copy(tag = "", bundle = copy.bundle.copy(days = copy.bundle.days.map { d -> d.copy(meals = d.meals.map { if (it.id == meal.id) meal else it }) }))
        publish()
    }

    /** The day may have changed since the last look. */
    @Synchronized
    fun publish() {
        shown.value = Overlay.apply(copy.bundle, outbox.ops, clock())
        waits.value = outbox.ops
    }

    // ---- what was said

    @Synchronized
    fun watch(ids: Set<Long>) {
        load()
        if (ids == marks.watch) return
        marks = marks.copy(watch = ids)
        write("marks.json", Marks.serializer(), marks)
    }

    /** True the first time it is asked for this reminder on this day. */
    @Synchronized
    fun nudge(kind: String, day: String): Boolean {
        load()
        if (marks.nudged[kind] == day) return false
        marks = marks.copy(nudged = marks.nudged + (kind to day))
        write("marks.json", Marks.serializer(), marks)
        return true
    }

    // ---- other answers, kept for reading offline

    fun keep(name: String, text: String) = synchronized(this) { if (owner.isNotEmpty()) replaceFile("kept-$name.json", text.toByteArray()) }
    fun kept(name: String): String? = synchronized(this) { runCatching { File(dir, "kept-$name.json").readText() }.getOrNull() }

    // ---- other diaries

    /** Meals that wait for another server or person, by folder. */
    fun elsewhere(): Map<String, Int> = root.listFiles().orEmpty().filter { it.isDirectory && it.name != owner }.associate { d ->
        d.name to (runCatching { KatoriJson.decodeFromString(Outbox.serializer(), File(d, "outbox.json").readText()).ops.count { it.kind == Op.MEAL && !it.sent } }.getOrNull() ?: 0)
    }.filterValues { it > 0 }

    fun deleteElsewhere() = root.listFiles().orEmpty().filter { it.isDirectory && it.name != owner }.forEach { it.deleteRecursively() }

    /** Signing out: the copy and its photos go. What still waits stays, and goes out after the next sign-in here. */
    @Synchronized
    fun close() {
        if (owner.isEmpty()) return
        if (outbox.ops.any { !it.sent }) dir.listFiles().orEmpty().filter { it.name != "outbox.json" && it.name != "out" }.forEach { it.deleteRecursively() }
        else dir.deleteRecursively()
        open("")
    }

    private fun save(ops: List<Op>) {
        outbox = Outbox(ops)
        write("outbox.json", Outbox.serializer(), outbox)
        publish()
    }

    private fun <T> read(name: String, s: KSerializer<T>): T? = runCatching { KatoriJson.decodeFromString(s, File(dir, name).readText()) }.getOrNull()
    private fun <T> write(name: String, s: KSerializer<T>, value: T) = replaceFile(name, KatoriJson.encodeToString(s, value).toByteArray())

    private fun replaceFile(name: String, bytes: ByteArray) {
        if (owner.isEmpty()) return
        dir.mkdirs()
        val new = File(dir, "$name.new")
        new.outputStream().use { out ->
            out.write(bytes)
            out.fd.sync()
        }
        check(new.renameTo(File(dir, name))) { "Couldn't save $name" }
    }
}
