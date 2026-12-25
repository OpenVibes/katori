package com.openvibes.katori.logic

import com.openvibes.katori.Demo
import com.openvibes.katori.data.Analysis
import com.openvibes.katori.data.Item
import com.openvibes.katori.data.Meal
import com.openvibes.katori.data.Photo
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Test

class WordsTest {
    @Test fun `unknown is said, never shown as nothing`() {
        assertEquals("unknown", Words.amount("iron_mg", null))
        assertEquals("kcal unknown", Words.kcal(null))
        assertEquals("protein unknown", Words.protein(null))
        assertEquals("nutrients unknown", Words.energy(emptyMap()))
        assertEquals("at least 2.7 mg", Words.known("iron_mg", 2.7, 1))
        assertEquals("0 g", Words.amount("fat_g", 0.0))
    }

    @Test fun `today has whole numbers, a food has its decimals`() {
        assertEquals("32 g protein", Words.protein(31.8, rounded = true))
        assertEquals("31.8 g protein", Words.protein(31.8))
        assertEquals("at least 943 kcal · 32 g protein", Words.energy(mapOf("kcal" to 943.0, "protein_g" to 31.8), mapOf("kcal" to 1), rounded = true))
    }

    @Test fun `foods are counted the way they are spoken of`() {
        assertEquals("2 roti", "2 " + Words.counted("Roti", 2.0))
        assertEquals("eggs, boiled", Words.counted("Egg, boiled", 2.0))
        assertEquals("radishes", Words.counted("Radish", 3.0))
        assertEquals("cherries", Words.counted("Cherry", 3.0))
        assertEquals("banana", Words.counted("Banana", 1.0))
        assertEquals("2 pieces · 80 g", Words.size(2.0, "piece", 80.0))
        assertEquals("80 g", Words.size(80.0, "g", 80.0))
        assertEquals(0.5, Words.step("katori"), 0.0)
        assertEquals(1.0, Words.step("piece"), 0.0)
    }

    @Test fun `a plate reads as one line`() {
        val m = Demo.bundle().meal(96)!!
        assertEquals("2 roti, 1 katori sambar, 1 katori mix veg, 1 katori curd (dahi)", Words.plate(m))
        assertEquals("Lunch · Today, 13:05", Words.mealTime(m, Demo.zone, Demo.today))
        assertEquals("half a dosa", Words.plate(Meal(1, words = "half a dosa")))
        assertFalse(Words.inline(Item(1, name = "Laddu", grams = 40.0)).contains("0 kcal"))
    }

    @Test fun `what happens to a meal is said in plain words`() {
        fun at(step: String, asked: String, local: String? = null) = Words.progress(Meal(1, photo = Photo(1), status = "analysing", analysis = Analysis(step = step, askedAt = asked, localAt = local)), Demo.now, Demo.zone)
        assertEquals("Looking at your photo…", at("waiting", "2026-12-25T14:31:50+05:30", "2026-12-25T14:36:50+05:30"))
        assertEquals("The model on your server takes over at 14:35", at("waiting", "2026-12-25T14:30:00+05:30", "2026-12-25T14:35:00+05:30"))
        assertEquals("In line for the model on your server", at("local_queue", "2026-12-25T14:30:00+05:30"))
        assertEquals("The model on your server is looking…", at("local", "2026-12-25T14:30:00+05:30"))
        assertEquals("No food found in this photo.", Words.reason("not_food"))
        assertEquals("Couldn't analyse this meal.", Words.reason("something new"))
    }
}
