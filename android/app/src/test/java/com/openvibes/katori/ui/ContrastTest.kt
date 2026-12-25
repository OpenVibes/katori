package com.openvibes.katori.ui

import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.luminance
import org.junit.Assert.assertEquals
import org.junit.Test

class ContrastTest {
    private fun ratio(a: Color, b: Color): Float = (maxOf(a.luminance(), b.luminance()) + 0.05f) / (minOf(a.luminance(), b.luminance()) + 0.05f)

    @Test fun `every ink can be read on every ground`() {
        val weak = mutableListOf<String>()
        for (p in listOf(Dark, Light)) {
            val inks = mapOf("text" to p.text, "quiet" to p.quiet, "beet" to p.beet, "ok" to p.ok, "warn" to p.warn, "bad" to p.bad)
            val grounds = mapOf("ground" to p.ground, "panel" to p.panel, "raised" to p.raised)
            // Beet on a raised ground is only ever the camera's icon in the bar, never words.
            for ((i, ink) in inks) for ((g, ground) in grounds) ratio(ink, ground).let { if (it < (if (i == "beet" && g == "raised") 3f else 4.5f)) weak += "${if (p.dark) "dark" else "light"} $i on $g: $it" }
            ratio(p.onBeet, p.beet).let { if (it < 4.5f) weak += "on beet: $it" }
            // The line under a message stands on the text colour, with the other look's beet.
            ratio(if (p.dark) Light.beet else Dark.beet, p.text).let { if (it < 4.5f) weak += "undo, ${if (p.dark) "dark" else "light"}: $it" }
            ratio(p.strong, p.panel).let { if (it < 2.5f) weak += "border: $it" }
        }
        assertEquals(emptyList<String>(), weak)
    }
}
