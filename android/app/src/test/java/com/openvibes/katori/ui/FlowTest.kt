package com.openvibes.katori.ui

import android.Manifest
import android.app.AlarmManager
import android.app.Notification
import android.app.NotificationManager
import android.content.Intent
import android.graphics.Bitmap
import android.net.Uri
import android.os.Looper
import androidx.exifinterface.media.ExifInterface
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.ProcessLifecycleOwner
import androidx.test.core.app.ActivityScenario
import com.openvibes.katori.Demo
import com.openvibes.katori.MainActivity
import com.openvibes.katori.TestApp
import com.openvibes.katori.data.KatoriJson
import com.openvibes.katori.data.Nudge
import com.openvibes.katori.data.Nudges
import com.openvibes.katori.data.Pictures
import com.openvibes.katori.logic.Notices
import com.openvibes.katori.logic.Plates
import com.openvibes.katori.logic.text
import com.openvibes.katori.service.RemindReceiver
import kotlinx.serialization.encodeToString
import okhttp3.Request
import okio.Buffer
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.Shadows.shadowOf
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode
import java.io.File
import java.util.concurrent.TimeUnit

/** The things a person does, on the real activity: what they tap, and what is saved and sent because of it. */
@RunWith(RobolectricTestRunner::class)
@Config(sdk = [35], application = TestApp::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
class FlowTest : Stage() {
    private val sent = java.util.Collections.synchronizedList(mutableListOf<String>())
    private val lunch = Demo.bundle().meal(96)!!

    @Before fun phone() {
        phone(360, 780, night = true)
        app.special = ::special
    }

    private fun body(r: Request) = Buffer().also { r.body?.writeTo(it) }.readUtf8()

    private fun special(r: Request, path: String): String? {
        if (r.method == "GET" && path != "/meals/96") return null
        if (r.method != "GET") sent += "${r.method} $path " + body(r).let { if ("Content-Disposition" in it) "photo" + (if ("less oil" in it) " less oil" else "") else it }
        return when {
            path == "/meals" -> """{"id":300,"status":"analysing"}"""
            path == "/meals/96/items/224" -> {
                val i = lunch.items[0]
                val meal = lunch.copy(items = listOf(i.copy(count = 3.0, grams = 120.0, checked = true)) + lunch.items.drop(1))
                """{"meal":${KatoriJson.encodeToString(meal)},"learned":{"portion":{"id":1,"food":"dish:roti","name":"Roti","unit":"piece","grams":40},"change_id":9,"was":35}}"""
            }
            path == "/meals/96" -> KatoriJson.encodeToString(if (r.method == "PATCH") lunch.copy(status = "confirmed") else lunch)
            path == "/water" -> """{"id":70,"ml":250}"""
            else -> "{}"
        }
    }

    private val shade get() = app.getSystemService(NotificationManager::class.java).activeNotifications.toList()

    @Test fun `one tap and the plate is safe, before anything else happens`() {
        app.signIn(); open()
        app.offline = true
        tap("Take a photo")
        val op = app.book.ops.single()
        assertTrue(op.held && app.book.photo(op)!!.length() > 1000)
        assertTrue(sees("Or put the phone away"))
        assertEquals(0, sent.size)
    }

    @Test fun `putting the phone away sends it`() {
        app.signIn(); open()
        tap("Take a photo")
        type("Anything to add?", "less oil")
        scene!!.moveToState(Lifecycle.State.CREATED)
        // On a phone the system says this 0.7 s after the last screen has gone; Robolectric doesn't.
        rule.runOnUiThread { app.onStop(ProcessLifecycleOwner.get()) }
        repeat(100) { if (sent.isEmpty()) { Thread.sleep(10); shadowOf(Looper.getMainLooper()).idleFor(20, TimeUnit.MILLISECONDS) } }
        assertEquals(listOf("POST /meals photo less oil"), sent.toList())
    }

    @Test fun `several plates in a row without a network, and undo`() {
        app.signIn(); open()
        app.offline = true
        repeat(2) { tap("Take a photo"); tap("Send") }
        assertEquals(2, app.book.waiting)
        assertTrue(sees("2 waiting to send"))
        tap("Undo")
        assertEquals(1, app.book.waiting)
        app.offline = false
        rule.runOnUiThread { app.send() }
        settle()
        assertEquals(1, sent.size)
        assertEquals(0, app.book.waiting)
    }

    @Test fun `retake leaves nothing behind`() {
        app.signIn(); open()
        tap("Take a photo"); tap("Retake")
        assertEquals(0, app.book.ops.size)
        assertEquals(0, File(app.filesDir, "diary").walk().count { it.extension == "jpg" && "out" in it.path })
        assertTrue(sees("Take a photo"))
    }

    @Test fun `a wrong number of rotis is two taps`() {
        app.signIn(); open("meal:96")
        tap("Roti")
        tap("One more Roti")
        rule.mainClock.advanceTimeBy(100)
        shadowOf(Looper.getMainLooper()).idleFor(500, TimeUnit.MILLISECONDS)
        settle()
        assertEquals(listOf("PATCH /meals/96/items/224 {\"count\":3.0}"), sent.toList())
        assertTrue(sees("Your roti is now 40 g, was 35 g."))
        assertTrue(sees("Just this time"))
    }

    @Test fun `a glass of water is one tap and counts at once`() {
        app.signIn(); open("today")
        app.offline = true
        scroll("drunk")
        tap("+ Glass")
        assertTrue(sees("500 ml drunk"))
        assertEquals("250", app.book.ops.single().body.text("ml"))
    }

    @Test fun `back leads to the camera from everywhere`() {
        app.signIn(); open("today")
        rule.runOnUiThread { model.open(Page.OfMeal(96)) }; settle()
        assertTrue(sees("Looks right"))
        scene!!.onActivity { it.onBackPressedDispatcher.onBackPressed() }; settle()
        assertTrue(model.pages.isEmpty() && model.tab == Tab.Today)
        scene!!.onActivity { it.onBackPressedDispatcher.onBackPressed() }; settle()
        assertEquals(Tab.Camera, model.tab)
    }

    @Test fun `turning the phone keeps the words on the sheet`() {
        app.signIn(); open()
        tap("Take a photo")
        type("Anything to add?", "less oil")
        scene!!.recreate(); settle()
        assertTrue(sees("less oil"))
        assertEquals(1, app.book.ops.size)
    }

    @Test fun `photos from another app wait on the sheet one after the other`() {
        app.signIn()
        shadowOf(app).grantPermissions(Manifest.permission.CAMERA)
        val uris = listOf("photo-5.jpg", "photo-6.jpg").map { n -> Uri.fromFile(File(app.cacheDir, n).apply { writeBytes(Demo.bytes(n)) }) }
        val share = Intent(app, MainActivity::class.java).setAction(Intent.ACTION_SEND_MULTIPLE).setType("image/jpeg").putParcelableArrayListExtra(Intent.EXTRA_STREAM, ArrayList(uris))
        scene = ActivityScenario.launch(share)
        settle()
        rule.waitUntil(20_000) { settle(); sees("1 more after this") }      // two photos are decoded first, which a busy computer does slowly
        assertEquals(2, app.book.ops.count { it.held })
    }

    @Test fun `signed out by the server, plates still wait`() {
        app.signIn(); app.store.expired = true
        open()
        app.offline = true
        tap("Take a photo"); tap("Send")
        assertEquals(1, app.book.waiting)
        tap("Today")
        assertTrue(sees("Sign in again to send 1 waiting meal."))
    }

    @Test fun `one quiet line per meal, with looks right on it`() {
        shadowOf(app).grantPermissions(Manifest.permission.POST_NOTIFICATIONS)
        app.signIn(); open()
        app.book.watch(setOf(96))
        repeat(2) { rule.runOnUiThread { app.send() }; settle() }
        val n = shade.single { it.tag == "meal:96" }.notification
        assertEquals("Lunch: 553 kcal, 22 g protein. Looks right?", n.extras.getString(Notification.EXTRA_TITLE))
        assertEquals("Looks right", n.actions.single().title)
        assertEquals("meals", n.channelId)
        n.actions.single().actionIntent.send()
        settle()
        assertTrue(sent.toString(), "PATCH /meals/96 {\"confirmed\":true}" in sent)
        assertTrue(shade.none { it.tag == "meal:96" })
    }

    @Test fun `reminders are set by the phone and stay silent when lunch is there`() {
        shadowOf(app).grantPermissions(Manifest.permission.POST_NOTIFICATIONS)
        app.signIn(); open()
        val on = Demo.bundle().let { b -> b.copy(settings = b.settings.copy(nudges = Nudges(Nudge(true, "14:00"), Nudge(true, "21:30")))) }
        fun ring() { app.sendBroadcast(Intent(app, RemindReceiver::class.java).putExtra(RemindReceiver.KIND, Notices.Kind.Lunch.name)); settle() }
        app.bundle = KatoriJson.encodeToString(on)
        ring()
        assertEquals(2, shadowOf(app.getSystemService(AlarmManager::class.java)).scheduledAlarms.size)
        assertEquals(0, shade.size)
        app.bundle = KatoriJson.encodeToString(on.copy(days = on.days.map { d -> d.copy(meals = d.meals.filter { it.slot != "lunch" }) }))
        ring(); ring()
        assertEquals("No lunch logged yet", shade.single().notification.extras.getString(Notification.EXTRA_TITLE))
    }

    @Test fun `signing out leaves nothing to read, and nothing that rings`() {
        app.signIn(); open("you")
        app.book.add(Plates.words("dal", Demo.now, Demo.zone, "lunch").copy(refused = "x"))
        app.offline = true
        tap("Sign out"); tap("Sign out", last = true)
        assertFalse(app.signedIn)
        assertNull(app.api())
        assertEquals("", app.book.base.now)
        assertTrue(sees("Password"))
        assertEquals(1, app.book.elsewhere().values.sum())
    }

    @Test fun `big photos are made small, upright and without notes`() {
        val big = File(app.cacheDir, "big.jpg")
        Bitmap.createBitmap(4000, 3000, Bitmap.Config.ARGB_8888).run { big.outputStream().use { compress(Bitmap.CompressFormat.JPEG, 80, it) } }
        ExifInterface(big.path).run {
            setAttribute(ExifInterface.TAG_ORIENTATION, "6")
            setAttribute(ExifInterface.TAG_MAKE, "Phone")
            setAttribute(ExifInterface.TAG_DATETIME_ORIGINAL, "2026:12:25 13:05:11")
            saveAttributes()
        }
        val to = File(app.cacheDir, "to.jpg")
        assertEquals("2026-12-25T07:35:11Z", Pictures.take(Uri.fromFile(big), app.contentResolver, to, Demo.zone).toString())
        for (f in listOf(to, big.also(Pictures::shrink))) {
            val e = ExifInterface(f.path)
            assertNull(e.getAttribute(ExifInterface.TAG_MAKE))
            assertEquals(0, e.rotationDegrees)
            assertNotNull(Pictures.read(f, 5000)!!.also { assertEquals(1536 to 2048, it.width to it.height) })
        }
    }
}
