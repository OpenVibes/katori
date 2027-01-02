package com.openvibes.katori.ui

import androidx.compose.ui.test.hasText
import androidx.compose.ui.test.onLast
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performScrollTo
import com.openvibes.katori.TestApp
import com.openvibes.katori.data.User
import com.openvibes.katori.logic.Plates
import com.openvibes.katori.Demo
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode

/** Signing in, and what somebody sees who may not use everything. */
@RunWith(RobolectricTestRunner::class)
@Config(sdk = [35], application = TestApp::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
class AccountsTest : Stage() {
    private var rights = """"admin":false,"features":["see","log","agents"],"status":"active""""
    private val user get() = """{"id":1,"email":"demo@example.com","name":"Demo",$rights}"""
    private var sso = """{"name":"single sign-on"}"""

    @Before fun phone() {
        phone(360, 780, night = true)
        app.special = { _, path ->
            when (path) {
                "/health" -> """{"app":"katori"}"""
                "/auth/state" -> """{"needs_owner":false,"sso":$sso}"""
                "/auth/me" -> """{"user":$user,"instance_id":"${Demo.bundle().instance}"}"""
                "/auth/login", "/auth/register" -> """{"token":"secret","user":$user}"""
                else -> null
            }
        }
    }

    private fun only(vararg features: String, status: String = "active") {
        rights = """"admin":false,"features":[${features.joinToString { "\"$it\"" }}],"status":"$status""""
    }

    @Test fun `both ways in are always there, and what was typed stays`() {
        open(camera = false)
        assertTrue(sees("Continue with single sign-on") && sees("Sign in") && sees("Create account"))
        type("Email", "demo@example.com")
        tap("Create account")
        assertTrue(sees("demo@example.com") && sees("At least 10 characters"))
        tap("Create account", last = true)
        assertTrue(sees("Type your server's address"))
    }

    @Test fun `a server without single sign-on has no button for it`() {
        app.store.remember("http://katori.example.com", "")
        sso = "null"
        open(camera = false)
        rule.mainClock.advanceTimeBy(1000); settle()
        assertFalse(sees("Continue with"))
    }

    @Test fun `a new account with nothing switched on is told so, and can look again`() {
        app.store.remember("http://katori.example.com", "")
        only(status = "waiting")
        open(camera = false)
        tap("Create account")
        type("Name", "Demo"); type("Email", "demo@example.com"); type("Password", "a-long-password")
        rule.onAllNodes(hasText("Create account")).onLast().performScrollTo().performClick()
        settle()
        assertTrue(app.signedIn)
        assertTrue(sees("An admin of this server has to let you in."))
        assertFalse("/bundle" in app.asked.joinToString())
        only("see", "log")
        tap("Look again")
        assertFalse(sees("Waiting for an admin"))
        assertTrue("GET /bundle" in app.asked)
    }

    @Test fun `somebody who only sees the diary has no camera and no adding`() {
        app.signIn()
        only("see")
        open()
        rule.runOnUiThread { app.send() }; settle()
        assertEquals(Tab.Today, model.tab)
        assertFalse(sees("Camera") || sees("Take a photo") || sees("+ Glass"))
        rule.runOnUiThread { model.go("camera") }; settle()
        assertEquals(Tab.Today, model.tab)
        rule.runOnUiThread { model.go("meal:96") }; settle()
        assertFalse(sees("Looks right") || sees("Add a food"))
        rule.runOnUiThread { model.go("settings") }; settle()
        assertFalse(sees("AI access") || sees("Who looks at your photos"))
    }

    @Test fun `meals made before the right went away wait quietly`() {
        app.signIn()
        app.book.add(Plates.words("dal", Demo.now, Demo.zone, "lunch"))
        only("see")
        open()
        rule.runOnUiThread { app.send() }; settle()
        assertFalse(app.asked.any { it.startsWith("POST") })
        assertEquals(1, app.book.waiting)
    }

    @Test fun `a refusal says the server's sentence`() {
        app.signIn(); open("today")
        app.refuse = { if (it == "/water/1") 403 to "That isn't switched on for you." else null }
        rule.runOnUiThread { model.direct { it.remove("water", 1) } }; settle()
        assertTrue(sees("That isn't switched on for you."))
        assertTrue(app.signedIn)
    }

    @Test fun `signed in before the update, nothing changes`() {
        app.signIn()
        app.special = { _, _ -> null }          // and the server can't say
        open()
        assertEquals(User(0).may("log"), app.store.user.value.may("log"))
        assertTrue(sees("Take a photo") && sees("Camera"))
    }
}
