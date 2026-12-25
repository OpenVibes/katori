package com.openvibes.katori.logic

import com.openvibes.katori.data.Food
import com.openvibes.katori.data.GapOption
import com.openvibes.katori.data.Item
import com.openvibes.katori.data.Meal
import com.openvibes.katori.data.Nutrients
import com.openvibes.katori.data.Usual
import java.time.Duration
import java.time.Instant
import java.time.LocalDate
import java.time.ZoneId
import kotlin.math.abs
import kotlin.math.floor
import kotlin.math.roundToLong

data class Nutrient(val key: String, val label: String, val unit: String, val whole: Boolean = false) {
    val inline: String get() = if (label.startsWith("Vitamin")) label.replaceFirst("V", "v") else label.lowercase()
}

/** The words of `docs/PRODUCT.md`, the same as in the web app. An unknown amount is always said, never shown as 0. */
object Words {
    val nutrients = listOf(
        Nutrient("kcal", "Calories", "kcal", true), Nutrient("protein_g", "Protein", "g"), Nutrient("carbs_g", "Carbs", "g"), Nutrient("fat_g", "Fat", "g"),
        Nutrient("fibre_g", "Fibre", "g"), Nutrient("sugar_g", "Sugar", "g"), Nutrient("sodium_mg", "Sodium", "mg", true), Nutrient("iron_mg", "Iron", "mg"),
        Nutrient("calcium_mg", "Calcium", "mg", true), Nutrient("b12_ug", "Vitamin B12", "µg"), Nutrient("vitd_ug", "Vitamin D", "µg"), Nutrient("water_g", "Water", "ml", true),
    )
    val main = nutrients.take(4)
    fun nutrient(key: String) = nutrients.firstOrNull { it.key == key } ?: Nutrient(key, key, "")

    val slots = listOf("breakfast" to "Breakfast", "lunch" to "Lunch", "snack" to "Snack", "dinner" to "Dinner")
    fun slot(key: String) = slots.firstOrNull { it.first == key }?.second ?: key

    val units = listOf("piece", "slice", "katori", "bowl", "glass", "cup", "plate", "tbsp", "tsp", "serving", "g")
    private val halves = setOf("katori", "bowl", "glass", "cup", "plate")
    fun step(unit: String?): Double = if (unit in halves) 0.5 else 1.0

    // ---- numbers

    fun num(v: Double): String {
        val r = (v * 100).roundToLong() / 100.0
        return if (r == floor(r) && abs(r) < 1e15) r.toLong().toString() else r.toString()
    }
    fun whole(v: Double): String = floor(v + 0.5).toLong().toString()

    fun kilos(v: Double): String = String.format(java.util.Locale.ENGLISH, "%.1f kg", v)

    fun amount(key: String, v: Double?, rounded: Boolean = false): String {
        if (v == null) return "unknown"
        val n = nutrient(key)
        return (if (rounded || n.whole) whole(v) else num(v)) + " " + n.unit
    }

    /** "18 g", "at least 2.7 mg", "unknown" */
    fun known(key: String, v: Double?, unknown: Int, rounded: Boolean = false): String =
        if (v == null) "unknown" else (if (unknown > 0) "at least " else "") + amount(key, v, rounded)

    fun kcal(v: Double?, unknown: Int = 0): String = if (v == null) "kcal unknown" else (if (unknown > 0) "at least " else "") + whole(v) + " kcal"
    fun protein(v: Double?, unknown: Int = 0, rounded: Boolean = false): String =
        if (v == null) "protein unknown" else (if (unknown > 0) "at least " else "") + (if (rounded) whole(v) else num(v)) + " g protein"

    fun energy(totals: Nutrients, unknown: Map<String, Int> = emptyMap(), rounded: Boolean = false): String {
        val k = totals["kcal"]
        val p = totals["protein_g"]
        if (k == null && p == null) return "nutrients unknown"
        return kcal(k, unknown["kcal"] ?: 0) + " · " + protein(p, unknown["protein_g"] ?: 0, rounded)
    }

    fun foods(n: Int) = if (n == 1) "1 food" else "$n foods"

    // ---- amounts of food

    private val plural = mapOf("piece" to "pieces", "slice" to "slices", "katori" to "katoris", "bowl" to "bowls", "glass" to "glasses", "cup" to "cups", "plate" to "plates", "serving" to "servings")

    // Said without an s after a number: "2 roti".
    private val same = setOf(
        "roti", "chapati", "phulka", "paratha", "puri", "poori", "naan", "kulcha", "bhakri", "thepla", "idli", "dosa", "uttapam", "vada", "samosa", "pakora",
        "kachori", "dhokla", "chilla", "cheela", "poha", "upma", "dal", "khichdi", "sabzi", "paneer", "tofu", "dahi",
    )

    fun unit(unit: String, count: Double?): String = if (count == null || count == 1.0) unit else plural[unit] ?: unit

    private fun many(word: String): String = when {
        word.isEmpty() || word in same || word.endsWith("s") -> word
        word.endsWith("sh") || word.endsWith("ch") || word.endsWith("x") || word.endsWith("z") -> word + "es"
        word.endsWith("y") && word.length > 1 && word[word.length - 2] !in "aeiou" -> word.dropLast(1) + "ies"
        else -> word + "s"
    }

    /** "2 eggs, boiled", "2 roti" */
    fun counted(name: String, count: Double): String {
        val low = name.trim().lowercase()
        if (count == 1.0) return low
        val head = low.substringBefore(',')
        val words = head.trim().split(' ')
        return (words.dropLast(1) + many(words.last())).joinToString(" ") + low.removePrefix(head)
    }

    fun inline(i: Item): String = when {
        i.count != null && i.unit == "piece" -> "${num(i.count)} ${counted(i.name, i.count)}"
        i.count != null && i.unit != null && i.unit != "g" -> "${num(i.count)} ${unit(i.unit, i.count)} ${i.name.lowercase()}"
        i.unit == "g" -> "${num(i.grams)} g ${i.name.lowercase()}"
        else -> "${i.name} (${num(i.grams)} g)"
    }

    /** "2 pieces · 90 g" */
    fun size(count: Double?, unit: String?, grams: Double): String =
        if (count != null && unit != null && unit != "g") "${num(count)} ${unit(unit, count)} · ${num(grams)} g" else "${num(grams)} g"

    fun usual(u: Usual): String = if (u.count != null && u.unit != null && u.unit != "g") "${num(u.count)} ${unit(u.unit, u.count)} (${num(u.grams)} g)" else "${num(u.grams)} g"

    /** Energy of an amount, only as a hint in a list of foods; what is saved always comes from the server. */
    fun hint(f: Food, grams: Double): String {
        fun of(key: String) = f.per100[key]?.let { it * grams / 100 }
        return kcal(of("kcal"), if ("kcal" in f.partial) 1 else 0) + " · " + protein(of("protein_g")?.let { floor(it * 10 + 0.5) / 10 }, if ("protein_g" in f.partial) 1 else 0)
    }

    fun option(o: GapOption): String = when {
        o.count == null || o.unit == null || o.unit == "g" -> "${o.name}, ${whole(o.grams)} g"
        o.unit == "piece" -> "${num(o.count)} ${counted(o.name, o.count)}, ${whole(o.grams)} g"
        else -> "${o.name}, ${num(o.count)} ${unit(o.unit, o.count)} (${whole(o.grams)} g)"
    }

    // ---- meals

    fun plate(m: Meal): String = when {
        m.items.isNotEmpty() -> m.items.joinToString(", ", transform = ::inline).replaceFirstChar { it.uppercase() }
        m.words.isNotEmpty() -> m.words
        m.title.isNotEmpty() && m.title != slot(m.slot) -> m.title
        else -> ""
    }

    /** "Lunch · Today, 13:05" */
    fun mealTime(m: Meal, zone: ZoneId, today: LocalDate): String =
        "${slot(m.slot)} · ${Times.date(m.day)?.let { Times.dayName(it, today) }.orEmpty()}, ${Times.clock(m.eatenAt, zone)}"

    fun status(m: Meal): String = when {
        m.waiting != null -> "Waiting to send"
        m.status == "confirmed" -> "Confirmed"
        m.status == "analysing" -> if (m.photo != null) "Looking at your photo…" else "Looking up what you ate…"
        m.status == "failed" -> "Couldn't analyse"
        else -> "Estimate"
    }

    /** What is happening to a meal that has no numbers yet. */
    fun progress(m: Meal, now: Instant, zone: ZoneId): String {
        val a = m.analysis
        val asked = Times.instant(a.askedAt)
        return when {
            a.step == "local_queue" -> "In line for the model on your server"
            a.step == "local" -> "The model on your server is looking…"
            a.step == "waiting" && a.localAt != null && asked != null && Duration.between(asked, now).seconds >= 30 ->
                "The model on your server takes over at ${Times.clock(a.localAt, zone)}"
            m.photo != null -> "Looking at your photo…"
            else -> "Looking up what you ate…"
        }
    }

    fun reason(reason: String?): String = when (reason) {
        "not_food" -> "No food found in this photo."
        "unreadable" -> "The photo is too dark or blurred."
        "no_answer" -> "No agent answered."
        "local_unavailable" -> "The model on your server isn't running."
        "local_failed" -> "The model couldn't read this one."
        "barcode_unknown" -> "This packet isn't in Open Food Facts."
        "barcode_unreachable" -> "Couldn't reach Open Food Facts."
        else -> "Couldn't analyse this meal."
    }

    fun sure(confidence: String?): String? = when (confidence) { "high" -> "sure"; "medium" -> "fairly sure"; "low" -> "not sure"; else -> null }

    fun waitingMeals(n: Int) = if (n == 1) "1 waiting to send" else "$n waiting to send"
}
