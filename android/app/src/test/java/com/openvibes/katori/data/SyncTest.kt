package com.openvibes.katori.data

import com.openvibes.katori.Demo
import com.openvibes.katori.logic.Plates
import com.openvibes.katori.logic.Times
import kotlinx.coroutines.runBlocking
import kotlinx.serialization.json.JsonObject
import okhttp3.mockwebserver.Dispatcher
import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.MockWebServer
import okhttp3.mockwebserver.RecordedRequest
import okhttp3.mockwebserver.SocketPolicy
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Assert.fail
import org.junit.Before
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import java.io.IOException
import java.util.concurrent.TimeUnit

/** The outbox against a small server that behaves like Katori's, badly when told to. */
class SyncTest {
    @get:Rule val folder = TemporaryFolder()
    private val server = MockWebServer()
    private lateinit var book: Book
    private lateinit var sync: Sync
    private val asked = mutableListOf<String>()
    private val meals = linkedMapOf<String, Long>()
    /** Answers to give instead, by method and path, each once. */
    private val instead = mutableMapOf<String, MutableList<MockResponse>>()
    private var instance = Demo.bundle().instance

    @Before fun up() {
        server.dispatcher = object : Dispatcher() {
            override fun dispatch(request: RecordedRequest): MockResponse = synchronized(asked) { answer(request) }
        }
        server.start()
        book = Book(folder.root) { Demo.now }.apply { open("one-1") }
        val api = Api(server.url("/").toString().trimEnd('/'), "secret")
        sync = Sync(book, { api }, {}, {})
    }

    @After fun down() = server.shutdown()

    private fun answer(r: RecordedRequest): MockResponse {
        val path = r.path!!.removePrefix("/api/v1").substringBefore('?')
        val body = r.body.readUtf8()
        val client = Regex("[0-9a-f]{8}-[0-9a-f-]{27}").find(body)?.value ?: ""
        asked += "${r.method} $path" + if (path == "/meals") " " + names[client] else ""
        fun json(text: String, code: Int = 200) = MockResponse().setResponseCode(code).setBody(text)
        fun keep() = meals.getOrPut(client) { 300L + meals.size }
        val odd = instead["${r.method} $path"]?.removeFirstOrNull()
        if (odd != null) {
            if (odd.socketPolicy == SocketPolicy.DISCONNECT_AFTER_REQUEST) keep()          // it arrived, the answer got lost
            return odd
        }
        return when {
            path == "/bundle" -> json(Demo.text("bundle.json").replace(Demo.bundle().instance, instance)).setHeader("ETag", "\"1\"")
            path == "/meals" -> json("""{"id":${keep()},"client_id":"$client","status":"analysing"}""", 201)
            path == "/water" -> json("""{"id":9,"client_id":"$client","ml":250}""", 201)
            r.method == "DELETE" -> json("{}")
            path == "/meals/96" -> json("""{"id":96,"status":"estimate","updated_at":"v1","items":[{"id":1,"name":"Roti"}]}""")
            else -> json("""{"detail":"Not here."}""", 404)
        }
    }

    private val names = mutableMapOf<String, String>()
    private fun words(text: String): Op = Plates.words(text, Demo.now, Demo.zone, "lunch").also { names[it.id] = text; book.add(it) }
    private fun run() = runBlocking { sync.run() }
    private fun fails(): ApiError = try { run(); fail("should have failed"); throw IllegalStateException() } catch (e: ApiError) { e }
    private fun sent() = synchronized(asked) { asked.filter { it.startsWith("POST /meals") } }
    private fun next(on: String, vararg r: MockResponse) { instead[on] = r.toMutableList() }

    @Test fun `oldest first, then the copy, then the outbox is empty`() {
        words("one"); words("two"); book.add(Plates.water(250, Demo.now, Demo.zone))
        run()
        assertEquals(listOf("POST /meals one", "POST /meals two", "POST /water", "GET /bundle"), asked)
        assertEquals(0, book.ops.size)
        assertEquals(setOf(300L, 301L), book.watched)
    }

    @Test fun `without a network everything waits, and nothing counts as tried`() {
        val op = words("one")
        server.shutdown()
        val e = fails()
        assertTrue(e.offline && !e.reached)
        assertFalse(book.find(op.id)!!.tried)
        assertEquals(1, book.waiting)
    }

    @Test fun `a lost answer means sending the same again, and one meal`() {
        val op = words("one")
        next("POST /meals", MockResponse().setSocketPolicy(SocketPolicy.DISCONNECT_AFTER_REQUEST))
        val e = fails()
        assertTrue(e.offline && e.reached)
        assertTrue(book.find(op.id)!!.tried)
        run()
        assertEquals(listOf("one", "one"), sent().map { it.substringAfterLast(' ') })
        assertEquals(1, meals.size)
        assertEquals(0, book.ops.size)
    }

    @Test fun `undone after a lost answer, it is deleted on the server`() {
        val op = words("one")
        next("POST /meals", MockResponse().setSocketPolicy(SocketPolicy.DISCONNECT_AFTER_REQUEST))
        fails()
        assertFalse(book.cancel(op.id))
        run()
        assertTrue(asked.toString(), "DELETE /meals/300" in asked)
        assertEquals(0, book.ops.size)
        assertEquals(emptySet<Long>(), book.watched)
    }

    @Test fun `a refusal is kept with the server's sentence and stops nobody`() {
        val bad = words("bad"); words("good")
        next("POST /meals", MockResponse().setResponseCode(422).setBody("""{"detail":"Use a JPEG, PNG or WebP photo.","code":"bad_photo"}"""))
        run()
        assertEquals("Use a JPEG, PNG or WebP photo.", book.find(bad.id)!!.refused)
        assertEquals(1, book.ops.size)
        run()
        assertEquals(listOf("bad", "good"), sent().map { it.substringAfterLast(' ') })
    }

    @Test fun `trouble with one meal doesn't hold up the others`() {
        val sick = words("sick"); words("well")
        next("POST /meals", MockResponse().setResponseCode(500))
        run()
        assertNull(book.find(sick.id)!!.refused)
        run()
        assertEquals(listOf("sick", "well", "sick"), sent().map { it.substringAfterLast(' ') })
        assertEquals(0, book.ops.size)
    }

    @Test fun `too busy or signed out stops the run and loses nothing`() {
        for (code in listOf(429, 401)) {
            words("a$code"); words("b$code")
            next("POST /meals", MockResponse().setResponseCode(code).setBody("""{"detail":"No."}"""))
            assertEquals(code, fails().status)
            assertEquals(2, book.waiting)
            run()
        }
    }

    @Test fun `deleted elsewhere in the meantime is simply gone`() {
        words("one")
        next("POST /meals", MockResponse().setResponseCode(409).setBody("""{"detail":"Deleted.","code":"deleted"}"""))
        run()
        assertEquals(0, book.ops.size)
    }

    @Test fun `the photo on the sheet stays here`() {
        book.add(Plates.photo("a", Demo.now, Demo.zone, held = true))
        run()
        assertEquals(listOf("GET /bundle"), asked)
        assertEquals(1, book.ops.size)
    }

    @Test fun `another database at the same address gets nothing more`() {
        run()
        instance = "another"
        assertEquals(401, fails().status)
        assertEquals(Demo.bundle().instance, book.base.instance)
    }

    @Test fun `nothing changed is a short answer`() {
        run()
        next("GET /bundle", MockResponse().setResponseCode(304))
        run()
        server.takeRequest(1, TimeUnit.SECONDS)
        assertEquals("\"1\"", server.takeRequest(1, TimeUnit.SECONDS)!!.getHeader("If-None-Match"))
        assertEquals(14, book.base.days.size)
    }

    @Test fun `looks right doesn't confirm numbers nobody saw`() {
        fun confirm(seen: String) = book.add(Op(Plates.newId(), Op.CONFIRM, JsonObject(emptyMap()), Times.stamp(Demo.now), meal = 96, seen = seen))
        confirm("v0"); run()
        assertFalse("PATCH /meals/96" in asked)
        confirm("v1"); run()
        assertTrue("PATCH /meals/96" in asked)
    }

    @Test fun `an answer that isn't Katori's is an error, not a crash`() {
        next("GET /bundle", MockResponse().setBody("<html>router login</html>"))
        assertTrue((runCatching { run() }.exceptionOrNull() as IOException).message!!.contains("can't read"))
    }
}
