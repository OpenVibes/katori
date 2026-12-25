package com.openvibes.katori.ui

import com.openvibes.katori.Demo
import com.openvibes.katori.TestApp
import com.openvibes.katori.data.KatoriJson
import com.openvibes.katori.logic.Plates
import kotlinx.serialization.encodeToString
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode
import java.io.File

/** Draws every screen to build/shots. Each phone is its own class, so they run side by side. */
@RunWith(RobolectricTestRunner::class)
@Config(sdk = [35], application = TestApp::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
abstract class Screens(private val w: Int, private val h: Int, private val night: Boolean, private val font: Float = 1f) : Stage() {
    private val problems = mutableListOf<String>()

    @Before fun phone() = phone(w, h, night, font)

    private fun shot(name: String) {
        problems += troubles().map { "$name: $it" }
        val to = File(System.getProperty("katori.shots")!!, "$name-$w-${if (night) "dark" else "light"}${if (font != 1f) "-font$font" else ""}.png")
        to.parentFile!!.mkdirs()
        to.outputStream().use { draw().compress(android.graphics.Bitmap.CompressFormat.PNG, 100, it) }
    }

    private fun fine() = assertEquals("", problems.distinct().joinToString("\n"))

    @Test fun `signing in`() {
        open(camera = false)
        shot("sign-in")
        type("Address", "http://katori.example.com")
        shot("sign-in-exposed")
        fine()
    }

    @Test fun camera() {
        app.signIn()
        open()
        shot("camera")
        tap("Take a photo")
        shot("send")
        tap("Lunch · 14:32")
        shot("when")
        fine()
    }

    @Test fun `without a camera, and typing`() {
        app.signIn()
        open(camera = false)
        shot("camera-not-allowed")
        open("type")
        shot("type")
        type("What you ate", "dal")
        shot("type-dal")
        open("scan")
        shot("scan")
        fine()
    }

    @Test fun today() {
        app.signIn()
        open("today")
        shot("today")
        scroll("drunk")
        shot("today-end")
        open("today")
        tap("Calories")
        shot("nutrients")
        fine()
    }

    @Test fun `today without a network, with a plate that waits`() {
        app.signIn()
        open("today")
        app.offline = true
        app.reachable.value = false
        app.book.add(Plates.words("2 banana", Demo.now, Demo.zone, "snack"))
        val id = Plates.newId()
        app.book.newPhoto(id).writeBytes(Demo.bytes("photo-5.jpg"))
        app.book.add(Plates.photo(id, Demo.now.minusSeconds(600), Demo.zone).copy(refused = "Use a JPEG, PNG or WebP photo."))
        settle()
        shot("today-offline")
        model.go("waiting"); settle()
        shot("waiting")
        model.go("meal:96"); settle()
        shot("meal-offline")
        fine()
    }

    @Test fun meal() {
        app.signIn()
        open("meal:96")
        shot("meal")
        tap("Roti")
        shot("meal-item")
        tap("All nutrients", last = true)
        shot("item-nutrients")
        open("meal:96")
        tap("More about this meal")
        shot("meal-menu")
        tap("Save as favourite")
        shot("favourite")
        open("meal:97")
        shot("meal-failed")
        fine()
    }

    @Test fun `meal still looked at`() {
        app.signIn()
        app.bundle = app.bundle.replaceFirst("\"status\": \"failed\"", "\"status\": \"analysing\"").replaceFirst("\"status\":\"failed\"", "\"status\":\"analysing\"")
        open("meal:97")
        shot("meal-analysing")
        fine()
    }

    @Test fun swap() {
        app.signIn()
        open("meal:96")
        tap("Roti")
        tap("Swap")
        type("Search foods", "dal")
        shot("swap")
        type("Search foods", "xyz")
        shot("swap-nothing")
        tap("Make it a food")
        shot("food-form")
        fine()
    }

    @Test fun week() {
        app.signIn()
        open("week")
        shot("week")
        scroll("Eaten most")
        shot("week-end")
        tap("Add weight")
        shot("weight")
        open("week")
        tap("Month")
        shot("month")
        fine()
    }

    @Test fun foods() {
        app.signIn()
        open("foods")
        shot("foods")
        type("Search foods", "dal")
        shot("foods-dal")
        open("food:dish:roti")
        shot("food")
        tap("Make my version")
        shot("food-version")
        fine()
    }

    @Test fun you() {
        app.signIn()
        open("you")
        shot("you")
        tap("Sign out")
        shot("sign-out")
        open("profile")
        shot("profile")
        scroll("Fibre")
        shot("profile-targets")
        fine()
    }

    @Test fun settings() {
        app.signIn()
        open("settings")
        shot("settings")
        scroll("Sign out everywhere")
        shot("settings-end")
        tap("New key")
        shot("key")
        fine()
    }

    @Test fun `changes and trash`() {
        app.signIn()
        open("you")
        tap("What changed")
        shot("changes")
        app.special = { r, path -> if (path == "/meals" && r.url.queryParameter("deleted") != null) """{"meals":[${KatoriJson.encodeToString(Demo.bundle().meal(95)!!)}]}""" else null }
        open("you")
        tap("Trash")
        shot("trash")
        fine()
    }

    @Test fun `the first start`() {
        app.signIn()
        app.bundle = app.bundle.replace(Regex("\"note_seen\":\\s*true"), "\"note_seen\":false")
        app.special = { r, path -> if (path == "/profile" && r.method == "PATCH") Demo.text("profile.json") else null }
        open()
        assertTrue(sees("About you"))
        shot("about")
        scroll("Start")
        shot("about-end")
        fine()
    }
}

class SmallDarkTest : Screens(360, 780, true)
class SmallLightTest : Screens(360, 780, false)
class LargeDarkTest : Screens(412, 915, true)
class LargeLightTest : Screens(412, 915, false)
class BigFontTest : Screens(360, 780, true, 1.3f)
