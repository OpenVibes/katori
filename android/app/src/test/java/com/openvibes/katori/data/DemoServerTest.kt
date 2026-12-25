package com.openvibes.katori.data

import com.openvibes.katori.Demo
import com.openvibes.katori.logic.Plates
import kotlinx.coroutines.delay
import kotlinx.coroutines.runBlocking
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.buildJsonObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Assume.assumeTrue
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import java.io.File
import java.net.Socket
import java.time.Instant
import java.util.concurrent.TimeUnit

/** The app's own client and outbox against a real demo server, which this test starts on port 8674 and stops again. */
class DemoServerTest {
    @get:Rule val folder = TemporaryFolder()

    private fun free() = runCatching { Socket("127.0.0.1", 8674).close() }.isFailure

    @Test fun `sign in, read the diary, send a plate, send it twice`() {
        val repo = File(System.getProperty("katori.repo")!!)
        val python = File(repo, ".venv/bin/python")
        assumeTrue("no Python environment beside the app", python.exists())
        assertTrue("port 8674 is in use", free())
        val demo = ProcessBuilder(python.path, "-m", "katori.cli", "demo", "--port", "8674").directory(repo).redirectErrorStream(true).redirectOutput(File(folder.root, "demo.log")).start()
        try {
            val api = Api("http://127.0.0.1:8674", null)
            runBlocking {
                val until = System.nanoTime() + TimeUnit.SECONDS.toNanos(40)
                while (runCatching { api.health() }.getOrNull()?.app != "katori") {
                    check(demo.isAlive && System.nanoTime() < until) { File(folder.root, "demo.log").readText().takeLast(2000) }
                    delay(200)
                }
                use(api)
            }
        } finally {
            demo.destroy()
            if (!demo.waitFor(8, TimeUnit.SECONDS)) demo.destroyForcibly()
        }
    }

    private suspend fun use(open: Api) {
        assertEquals(401, (runCatching { open.login("demo@example.com", "wrong-password", "Test") }.exceptionOrNull() as ApiError).status)
        val session = open.login("demo@example.com", "demo-password-1", "Test")
        val api = Api(open.base, session.token)
        val me = api.me()
        val book = Book(File(folder.root, "diary")).apply { open("${me.instance}-${me.user!!.id}") }
        val sync = Sync(book, { api }, {}, {})
        sync.run()
        assertEquals(me.instance, book.base.instance)
        assertEquals(14, book.base.days.size)

        // The main thing: a photo in the outbox becomes a meal that is being looked at.
        val op = Plates.photo(Plates.newId(), Instant.now(), Demo.zone)
        book.newPhoto(op.id).writeBytes(Demo.bytes("photo-6.jpg"))
        book.add(op)
        val copy = File(folder.root, "again.jpg").apply { writeBytes(Demo.bytes("photo-6.jpg")) }
        sync.run()
        assertEquals(0, book.ops.size)
        val meal = book.base.days.flatMap { it.meals }.single { it.clientId == op.id }
        assertTrue(meal.status, meal.photo != null && meal.items.isEmpty() || !meal.analysing)

        // The same once more, as after a lost answer: the same meal, not a second one.
        assertEquals(meal.id, api.send(op, copy).id)
        sync.run()
        assertEquals(1, book.base.days.flatMap { it.meals }.count { it.clientId == op.id })

        // A wrong count is put right.
        val lunch = book.base.days.flatMap { it.meals }.first { m -> m.items.any { it.unit == "piece" && it.count != null } }
        val item = lunch.items.first { it.unit == "piece" && it.count != null }
        val done = api.correct(lunch.id, item.id, buildJsonObject { put("count", JsonPrimitive(item.count!! + 1)) })
        assertEquals(item.count!! + 1, done.value.meal.items.first { it.id == item.id }.count!!, 0.0)
        api.undo(done.change!!)
        assertEquals(item.count, api.meal(lunch.id).items.first { it.id == item.id }.count)

        // A photo comes back as the picture it is.
        val file = File(folder.root, "photo.jpg")
        api.photo(meal.photo!!.id, "card", file)
        assertEquals(0xFF.toByte(), file.readBytes()[0])
        api.remove(Op.MEAL, meal.id)
        sync.run()
        assertTrue(book.base.meal(meal.id) == null)
    }
}
