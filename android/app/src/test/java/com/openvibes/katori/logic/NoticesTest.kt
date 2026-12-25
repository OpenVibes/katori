package com.openvibes.katori.logic

import com.openvibes.katori.Demo
import com.openvibes.katori.data.Nudge
import com.openvibes.katori.data.Nudges
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import java.time.LocalTime
import java.time.ZonedDateTime

class NoticesTest {
    private val base = Demo.bundle()
    private val lunch = base.meal(96)!!
    private val on = Nudges(Nudge(true, "15:00"), Nudge(true, "21:30"))
    private fun at(h: Int, m: Int = 0): ZonedDateTime = Demo.today.atTime(LocalTime.of(h, m)).atZone(Demo.zone)

    @Test fun `one line per meal, with the plate and the day under it`() {
        val n = Notices.meal(lunch, base.days[0])!!
        assertTrue(n.title, Regex("Lunch: \\d+ kcal, \\d+ g protein\\. Looks right\\?").matches(n.title))
        assertTrue(n.text, n.text.startsWith("2 roti, 1 katori sambar") && n.text.endsWith("41 g protein left today"))
    }

    @Test fun `a failed one says why, one still looked at says nothing`() {
        assertEquals("No food found in this photo.", Notices.meal(base.meal(97)!!, null)!!.text)
        assertNull(Notices.meal(lunch.copy(status = "analysing"), null))
        assertNull(Notices.meal(lunch.copy(status = "confirmed"), null))
    }

    @Test fun `unknown stays unknown in the shade too`() {
        val n = Notices.meal(lunch.copy(totals = mapOf("kcal" to 300.0), unknown = mapOf("kcal" to 1, "protein_g" to 4)), null)!!
        assertEquals("Lunch: at least 300 kcal, protein unknown. Looks right?", n.title)
    }

    @Test fun `reminders ring on their time, today or tomorrow`() {
        assertEquals(at(15), Notices.next(Notices.Kind.Lunch, on, at(14)))
        assertEquals(at(15).plusDays(1), Notices.next(Notices.Kind.Lunch, on, at(15)))
        assertNull(Notices.next(Notices.Kind.Evening, Nudges(), at(14)))
        assertTrue(Notices.fresh(Notices.Kind.Lunch, on, at(15, 20)))
        assertFalse(Notices.fresh(Notices.Kind.Lunch, on, at(18)))
        assertFalse(Notices.fresh(Notices.Kind.Lunch, on, at(9)))
    }

    @Test fun `lunch is quiet when it is in the bundle or in the outbox`() {
        assertNull(Notices.lunch(base, Demo.today))
        val without = base.copy(days = base.days.map { d -> d.copy(meals = d.meals.filter { it.slot != "lunch" }) })
        assertNotNull(Notices.lunch(without, Demo.today))
        val op = Plates.photo("a", Demo.now, Demo.zone)
        assertNull(Notices.lunch(Overlay.apply(without, listOf(op), Demo.now), Demo.today))
    }

    @Test fun `the evening line has the day, what waits, and the agent's sentence`() {
        val n = Notices.evening(base, listOf(Plates.words("dal", Demo.now, Demo.zone, "dinner")), Demo.today)
        assertEquals("Today: 943 kcal, 32 of 73 g protein", n.title)
        assertEquals("1 waiting to send\nClaude: No green vegetables yet today.", n.text)
        assertEquals("Nothing logged today", Notices.evening(base.copy(days = emptyList()), emptyList(), Demo.today).title)
    }

    @Test fun `each meal is news once`() {
        val b = base.copy(days = base.days.map { d -> d.copy(meals = d.meals.map { if (it.id == 95L) it.copy(status = "analysing") else it }) })
        val (news, rest) = Notices.news(setOf(95, 96, 5000), b)
        assertEquals(listOf(96L), news.map { it.id })
        assertEquals(setOf(95L), rest)
    }
}
