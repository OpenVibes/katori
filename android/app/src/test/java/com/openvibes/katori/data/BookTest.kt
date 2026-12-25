package com.openvibes.katori.data

import com.openvibes.katori.Demo
import com.openvibes.katori.logic.Plates
import com.openvibes.katori.logic.text
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import java.io.File

class BookTest {
    @get:Rule val folder = TemporaryFolder()
    private fun book(who: String = "one-1") = Book(folder.root) { Demo.now }.apply { open(who); load() }
    private fun Book.snap(id: String, held: Boolean = false): Op = Plates.photo(id, Demo.now, Demo.zone, held).also { newPhoto(id).writeBytes(Demo.bytes("photo-6.jpg")); add(it) }

    @Test fun `what was made survives the app being ended`() {
        book().run { snap("a"); add(Plates.water(250, Demo.now, Demo.zone)) }
        val again = book()
        assertEquals(listOf("meal", "water"), again.ops.map { it.kind })
        assertTrue(again.photo(again.ops[0])!!.exists())
        assertEquals("a", again.ops[0].body.text("client_id"))
    }

    @Test fun `ended while the sheet was open, the photo goes out as it is`() {
        book().snap("a", held = true)
        val again = book()
        assertEquals(0, again.waiting)
        assertTrue(again.release())
        assertEquals(1, again.waiting)
        assertFalse(again.release())
    }

    @Test fun `a photo saved in the last moment becomes a meal, half a photo doesn't`() {
        book().run {
            newPhoto("whole").writeBytes(Demo.bytes("photo-6.jpg"))
            newPhoto("half").writeBytes(Demo.bytes("photo-6.jpg").copyOf(5000))
        }
        val later = System.currentTimeMillis() + 1000
        val again = book()
        assertTrue(again.rescue(later))
        assertEquals(listOf("whole"), again.ops.map { it.id })
        assertFalse(again.newPhoto("half").exists())
        assertFalse(again.rescue(later))
    }

    @Test fun `a photo being taken right now is left alone`() {
        val b = book()
        b.newPhoto("now").writeBytes(Demo.bytes("photo-6.jpg"))
        assertFalse(b.rescue(System.currentTimeMillis() - 60_000))
        assertTrue(b.newPhoto("now").exists())
    }

    @Test fun `a broken new file never replaces the old one`() {
        book().snap("a")
        File(folder.root, "one-1/outbox.json.new").writeText("{\"ops\":[{")
        assertEquals(1, book().ops.size)
    }

    @Test fun `one person's plates never reach another's diary`() {
        val b = book("one-1").apply { snap("mine") }
        b.open("one-2"); b.load()
        assertEquals(0, b.ops.size)
        assertEquals(mapOf("one-1" to 1), b.elsewhere())
        b.open("one-1")
        assertEquals(listOf("mine"), b.ops.map { it.id })
    }

    @Test fun `signing out deletes the copy and keeps what waits`() {
        val b = book().apply { replace(Demo.bundle(), "t", emptySet()); snap("a"); File(album, "5-card.jpg").writeText("x"); keep("week", "{}") }
        b.close()
        assertEquals(setOf("outbox.json", "out"), File(folder.root, "one-1").list()!!.toSet())
        assertEquals("", b.view.value.now)
        val again = book()
        assertEquals(1, again.ops.size)
        assertEquals("", again.base.now)
        again.drop("a"); again.close()
        assertFalse(File(folder.root, "one-1").exists())
    }

    @Test fun `undo is simple until it may have arrived`() {
        val b = book()
        b.snap("a")
        assertTrue(b.cancel("a"))
        assertNull(b.find("a"))
        assertFalse(b.newPhoto("a").exists())
        b.snap("b"); b.update("b") { it.copy(tried = true) }
        assertFalse(b.cancel("b"))
        assertTrue(b.find("b")!!.cancelled)
    }

    @Test fun `a new copy takes only what it has`() {
        val b = book()
        b.snap("a"); b.update("a") { it.copy(sent = true) }
        b.snap("b")
        b.replace(Demo.bundle(), "tag", setOf("a"))
        assertEquals(listOf("b"), b.ops.map { it.id })
        assertFalse(b.newPhoto("a").exists())
        assertEquals("tag", book().tag)
        assertEquals(4, b.view.value.days[0].meals.size)
    }

    @Test fun `a reminder rings once a day, also after a restart`() {
        assertTrue(book().nudge("lunch", "2026-12-25"))
        assertFalse(book().nudge("lunch", "2026-12-25"))
        assertTrue(book().nudge("lunch", "2026-12-26"))
        assertTrue(book().nudge("evening", "2026-12-25"))
    }
}
