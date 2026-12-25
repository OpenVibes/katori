package com.openvibes.katori.logic

import com.openvibes.katori.Demo
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test
import java.time.Instant
import java.time.LocalDate
import java.time.LocalTime
import java.time.ZoneId

class TimesTest {
    @Test fun `the day is the server's, wherever the phone is`() {
        val late = Instant.parse("2026-12-24T19:00:00Z")
        assertEquals(LocalDate.of(2026, 12, 25), Times.today(late, Demo.zone))
        assertEquals(LocalDate.of(2026, 12, 24), Times.today(late, ZoneId.of("America/New_York")))
        assertEquals("00:30", Times.clock("2026-12-24T19:00:00+00:00", Demo.zone))
        assertEquals("2026-12-25T00:30:00+05:30", Times.stamp(late, Demo.zone))
    }

    @Test fun `days are named the way people say them`() {
        assertEquals("Today", Times.dayName(Demo.today, Demo.today))
        assertEquals("Yesterday", Times.dayName(Demo.today.minusDays(1), Demo.today))
        assertEquals("Wed 23 Dec", Times.dayName(Demo.today.minusDays(2), Demo.today))
    }

    @Test fun `the slot follows the clock like on the server`() {
        fun at(h: Int, m: Int = 0) = Times.slot(LocalTime.of(h, m))
        assertEquals(listOf("dinner", "breakfast", "breakfast", "lunch", "lunch", "snack", "snack", "dinner"), listOf(at(3, 59), at(4), at(10, 59), at(11), at(15, 59), at(16), at(18, 59), at(19)))
    }

    @Test fun `a photo's own time counts for a week, and never from the future`() {
        val now = Demo.now
        assertEquals(now.minusSeconds(3600), Times.photoTime(now.minusSeconds(3600), now))
        assertEquals(now, Times.photoTime(now.plusSeconds(60), now))
        assertEquals(now, Times.photoTime(now.minusSeconds(8 * 86400), now))
        assertEquals(now, Times.photoTime(null, now))
    }

    @Test fun `nonsense is nothing`() {
        assertNull(Times.instant("yesterday"))
        assertNull(Times.date("2026-13-01"))
        assertEquals("", Times.clock(null, Demo.zone))
        assertEquals(ZoneId.systemDefault(), Times.zone("Moon/Base"))
    }
}
