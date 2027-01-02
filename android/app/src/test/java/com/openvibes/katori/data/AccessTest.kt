package com.openvibes.katori.data

import com.openvibes.katori.Demo
import com.openvibes.katori.logic.Plates
import kotlinx.coroutines.runBlocking
import okhttp3.OkHttpClient
import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.MockWebServer
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import java.io.File

class AccessTest {
    @get:Rule val folder = TemporaryFolder()

    private fun user(json: String) = KatoriJson.decodeFromString<User>(json)

    @Test fun `an older server sends no rights, so nothing is hidden`() {
        val u = user("""{"id":1,"email":"demo@example.com","name":"Demo"}""")
        assertTrue(u.may("see") && u.may("log") && u.may("agents") && u.manages)
        assertNull(u.features)
        assertEquals("active", u.status)
    }

    @Test fun `what is switched on, and nothing else`() {
        val reader = user("""{"id":2,"admin":false,"features":["see"],"status":"active"}""")
        assertTrue(reader.may("see"))
        assertFalse(reader.may("log") || reader.may("agents") || reader.manages)
        val waiting = user("""{"id":3,"admin":false,"features":[],"status":"waiting"}""")
        assertFalse(waiting.may("see"))
        val admin = user("""{"id":4,"admin":true,"features":[],"status":"active"}""")
        assertTrue(admin.may("see") && admin.may("log") && admin.manages)
    }

    @Test fun `what is kept on the phone reads back the same`() {
        val none = User(3, features = emptyList(), status = "waiting")
        assertEquals(none, KatoriJson.decodeFromString<User>(KatoriJson.encodeToString(User.serializer(), none)))
    }

    @Test fun `single sign-on is offered only when the server says so`() {
        fun state(json: String) = KatoriJson.decodeFromString<AuthState>(json)
        assertNull(state("""{"needs_owner":false}""").sso)
        assertNull(state("""{"needs_owner":false,"sso":null}""").sso)
        assertEquals("single sign-on", state("""{"sso":{"name":"single sign-on","start":"/api/v1/auth/sso/start"}}""").sso?.name)
    }

    private fun waiting(book: Book) = Plates.words("dal", Demo.now, Demo.zone, "lunch").also(book::add)

    @Test fun `without the right to write, what waits stays and nothing is sent`() {
        MockWebServer().use { server ->
            server.start()
            server.enqueue(MockResponse().setBody(Demo.text("bundle.json")))
            val book = Book(File(folder.root, "diary")).apply { open("a-1") }
            val op = waiting(book)
            runBlocking { Sync(book, { Api(server.url("/").toString().trimEnd('/'), "t", OkHttpClient()) }, {}, {}, { false }).run() }
            assertEquals("GET", server.takeRequest().method)
            assertEquals(1, server.requestCount)
            assertEquals(listOf(op.id), book.ops.map { it.id })
        }
    }

    @Test fun `refused for the account is not refused for the meal`() {
        MockWebServer().use { server ->
            server.start()
            server.enqueue(MockResponse().setResponseCode(403).setBody("""{"detail":"That isn't switched on for you."}"""))
            val book = Book(File(folder.root, "diary")).apply { open("a-1") }
            waiting(book)
            val error = runCatching { runBlocking { Sync(book, { Api(server.url("/").toString().trimEnd('/'), "t", OkHttpClient()) }, {}, {}).run() } }.exceptionOrNull() as ApiError
            assertEquals("That isn't switched on for you.", error.message)
            val kept = book.ops.single()
            assertNull(kept.refused)
            assertFalse(kept.tried)
        }
    }
}
