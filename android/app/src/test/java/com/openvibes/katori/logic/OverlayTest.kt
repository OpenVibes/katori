package com.openvibes.katori.logic

import com.openvibes.katori.Demo
import com.openvibes.katori.data.Bundle
import com.openvibes.katori.data.Op
import kotlinx.serialization.json.JsonObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import java.time.Duration

class OverlayTest {
    private val base = Demo.bundle()
    private val now = Demo.now
    private fun today(vararg ops: Op, at: java.time.Instant = now) = Overlay.apply(base, ops.toList(), at).days.first()

    @Test fun `a meal that waits is a card and never a number`() {
        val op = Plates.words("2 banana", now, Demo.zone, "snack")
        val d = today(op)
        assertEquals(4, d.meals.size)
        assertEquals("Waiting to send", Words.status(d.meals.first()))
        assertTrue(d.meals.first().id < 0)
        assertEquals(base.days.first().totals, d.totals)
        assertEquals(base.days.first().left, d.left)
    }

    @Test fun `it stands on the day it was eaten`() {
        val op = Plates.words("dal", now.minus(Duration.ofDays(1)), Demo.zone, "dinner")
        val b = Overlay.apply(base, listOf(op), now)
        assertEquals(3, b.days[0].meals.size)
        assertEquals(base.days[1].meals.size + 1, b.days[1].meals.size)
    }

    @Test fun `one that arrived isn't shown twice`() {
        val op = Plates.words("2 banana", now, Demo.zone, "snack").copy(tried = true)
        val arrived = base.copy(days = base.days.mapIndexed { i, d -> if (i > 0) d else d.copy(meals = d.meals + d.meals[0].copy(id = 200, clientId = op.id)) })
        assertEquals(4, Overlay.apply(arrived, listOf(op), now).days[0].meals.size)
        assertEquals(3, Overlay.apply(arrived, listOf(op.copy(cancelled = true)), now).days[0].meals.size)
    }

    @Test fun `the photo on the sheet isn't on the list yet`() = assertEquals(3, today(Plates.photo("a", now, Demo.zone, held = true)).meals.size)

    @Test fun `water counts at once, and not when it was refused or undone`() {
        val op = Plates.water(250, now, Demo.zone)
        assertEquals(500, today(op).water.drunk)
        assertEquals(750, today(op, Plates.water(250, now, Demo.zone)).water.drunk)
        assertEquals(250, today(op.copy(cancelled = true)).water.drunk)
        assertEquals(250, today(op.copy(refused = "no")).water.drunk)
    }

    @Test fun `looks right counts only for the numbers that were seen`() {
        val m = base.meal(96)!!
        val op = Op("c", Op.CONFIRM, JsonObject(emptyMap()), Times.stamp(now), meal = 96, seen = m.updatedAt)
        assertEquals("confirmed", today(op).meals.first { it.id == 96L }.status)
        assertEquals("estimate", today(op.copy(seen = "2026-12-25T13:00:00+05:30")).meals.first { it.id == 96L }.status)
    }

    @Test fun `after midnight everything is left again, without asking the server`() {
        val d = today(at = now.plus(Duration.ofHours(10)))
        assertEquals("2026-12-26", d.day)
        assertEquals("73 g protein left", Hero.of(d)!!.big)
        assertEquals(15, Overlay.apply(base, emptyList(), now.plus(Duration.ofHours(10))).days.size)
    }

    @Test fun `before the first copy there is nothing to show`() = assertNull(Overlay.apply(Bundle(), listOf(Plates.water(250, now, Demo.zone)), now).day("2026-12-25"))
}
