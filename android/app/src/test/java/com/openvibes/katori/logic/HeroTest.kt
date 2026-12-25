package com.openvibes.katori.logic

import com.openvibes.katori.Demo
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class HeroTest {
    private val day = Demo.bundle().day("2026-12-25")!!
    private fun protein(total: Double?, left: Double?, unknown: Int = 0) = day.copy(totals = day.totals + ("protein_g" to total), left = day.left + ("protein_g" to left), unknown = if (unknown > 0) mapOf("protein_g" to unknown) else emptyMap())

    @Test fun `the biggest line is what is left`() {
        assertEquals(Hero("41 g protein left", "597 kcal left"), Hero.of(day))
        assertEquals("41 g protein left · 597 kcal left", Hero.line(day))
        assertEquals("Protein reached", Hero.of(protein(80.0, -6.8))!!.big)
        assertEquals("120 kcal over", Hero.of(day.copy(left = day.left + ("kcal" to -120.0)))!!.small)
    }

    @Test fun `with an unknown food nothing is promised`() {
        assertEquals(Hero("At least 32 g protein eaten", "597 kcal left", "of 73 g · 2 foods unknown"), Hero.of(protein(31.8, null, 2)))
        assertEquals("Protein unknown", Hero.of(protein(null, null, 1))!!.big)
        assertEquals("Protein reached", Hero.of(protein(90.0, null, 1))!!.big)
    }

    @Test fun `without targets there is no such line`() = assertNull(Hero.of(day.copy(targets = emptyList())))

    @Test fun `rings say how much of how much`() {
        assertEquals("32 of 73 g" to null, Hero.ring(day, "protein_g"))
        assertEquals("943 of 1540" to null, Hero.ring(day, "kcal"))
        assertEquals("80 of 73 g" to "7 g over", Hero.ring(protein(80.0, -6.8), "protein_g"))
        assertEquals("at least 80 of 73 g" to null, Hero.ring(protein(80.0, null, 1), "protein_g"))
        assertEquals("unknown of 73 g" to null, Hero.ring(protein(null, null, 1), "protein_g"))
    }
}
