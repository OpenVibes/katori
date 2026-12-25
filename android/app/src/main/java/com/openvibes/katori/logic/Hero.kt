package com.openvibes.katori.logic

import com.openvibes.katori.data.Day

/** The big line of Today, and the thin one over the camera. */
data class Hero(val big: String, val small: String = "", val note: String = "") {
    companion object {
        /** Null without targets: then Today asks for weight and height instead. */
        fun of(d: Day): Hero? {
            val pt = d.target("protein_g")
            val kt = d.target("kcal")
            if (pt == null && kt == null) return null
            val kcal = energy(d)
            if (pt == null) return Hero(kcal)
            val total = d.totals["protein_g"]
            val left = d.left["protein_g"]
            val missing = d.unknown["protein_g"] ?: 0
            val of = "${Words.whole(pt.value)} g"
            return when {
                left != null && left <= 0 -> Hero("Protein reached", kcal, "${Words.whole(total ?: pt.value)} of $of")
                left != null -> Hero("${Words.whole(left)} g protein left", kcal)
                total == null -> Hero("Protein unknown", kcal, "of $of · ${Words.foods(missing)} unknown")
                total >= pt.value -> Hero("Protein reached", kcal, "at least ${Words.whole(total)} of $of")
                else -> Hero("At least ${Words.whole(total)} g protein eaten", kcal, "of $of · ${Words.foods(missing)} unknown")
            }
        }

        private fun energy(d: Day): String {
            if (d.target("kcal") == null) return ""
            val left = d.left["kcal"]
            val total = d.totals["kcal"]
            return when {
                left == null && total == null -> "Calories unknown"
                left == null -> "At least ${Words.whole(total!!)} kcal eaten"
                left < 0 -> "${Words.whole(-left)} kcal over"
                else -> "${Words.whole(left)} kcal left"
            }
        }

        /** "66 g protein left · 2121 kcal" */
        fun line(d: Day): String? = of(d)?.let { h -> listOf(h.big, h.small).filter { it.isNotEmpty() }.joinToString(" · ") }

        /** Under a ring: "32 of 73 g". The second part is what is over, if anything. */
        fun ring(d: Day, key: String): Pair<String, String?> {
            val n = Words.nutrient(key)
            val unit = if (key == "kcal") "" else " ${n.unit}"
            val v = d.totals[key]
            val missing = d.unknown[key] ?: 0
            val t = d.target(key) ?: return Words.known(key, v, missing, rounded = true) to null
            val of = "of ${Words.whole(t.value)}$unit"
            if (v == null) return "unknown $of" to null
            val over = if (missing == 0 && v > t.value && Words.whole(v - t.value) != "0") "${Words.whole(v - t.value)}$unit over" else null
            return (if (missing > 0) "at least " else "") + "${Words.whole(v)} $of" to over
        }
    }
}
