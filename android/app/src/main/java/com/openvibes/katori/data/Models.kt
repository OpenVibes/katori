package com.openvibes.katori.data

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonObject

/** The server's objects (CONTRACT.md, section 5). Fields this app doesn't know are ignored, so the server can add some. */
val KatoriJson = Json { ignoreUnknownKeys = true; coerceInputValues = true; explicitNulls = false; encodeDefaults = false }

/** Amounts by nutrient; null, or no entry at all, means unknown. */
typealias Nutrients = Map<String, Double?>

@Serializable data class Analysis(
    val step: String? = null, val path: String? = null, val by: String = "", val tries: Int = 0,
    @SerialName("asked_at") val askedAt: String? = null, @SerialName("local_at") val localAt: String? = null, val reason: String? = null,
)

@Serializable data class Photo(val id: Long, val width: Int = 0, val height: Int = 0)

@Serializable data class Item(
    val id: Long, val food: String? = null, val name: String, val count: Double? = null, val unit: String? = null,
    @SerialName("unit_grams") val unitGrams: Double? = null, val grams: Double = 0.0, @SerialName("grams_from") val gramsFrom: String = "",
    val confidence: String? = null, val checked: Boolean = false, val nutrients: Nutrients = emptyMap(), val unknown: List<String> = emptyList(),
)

@Serializable data class Meal(
    val id: Long, @SerialName("client_id") val clientId: String? = null, val title: String = "", val slot: String = "snack", val day: String = "",
    @SerialName("eaten_at") val eatenAt: String = "", val words: String = "", val note: String = "", val source: String = "", val barcode: String? = null,
    val status: String = "estimate", val analysis: Analysis = Analysis(), val photo: Photo? = null, val items: List<Item> = emptyList(),
    val totals: Nutrients = emptyMap(), val unknown: Map<String, Int> = emptyMap(),
    @SerialName("created_at") val createdAt: String = "", @SerialName("updated_at") val updatedAt: String = "", @SerialName("deleted_at") val deletedAt: String? = null,
    /** Set only on the phone: the change in the outbox this card stands for. */
    val waiting: String? = null,
) {
    val analysing get() = status == "analysing"
    val estimate get() = status == "estimate"
    val failed get() = status == "failed"
}

@Serializable data class FoodPortion(val unit: String, val grams: Double, val mine: Boolean = false)
@Serializable data class Usual(val count: Double? = null, val unit: String? = null, val grams: Double)

@Serializable data class Food(
    val id: String, val kind: String = "table", val name: String, val aliases: List<String> = emptyList(), val group: String = "", val state: String = "",
    val diet: String = "", @SerialName("per100") val per100: Nutrients = emptyMap(), val partial: List<String> = emptyList(),
    val portions: List<FoodPortion> = emptyList(), val usual: Usual? = null, @SerialName("serving_g") val servingG: Double? = null,
    @SerialName("based_on") val basedOn: String? = null, val strength: Double? = null, val source: String = "", val basis: String = "",
    @SerialName("times_eaten") val timesEaten: Int = 0,
) {
    /** What one tap adds: my usual amount, else the first portion, else 100 g. */
    val tap: Usual get() = usual ?: portions.firstOrNull()?.let { Usual(1.0, it.unit, it.grams) } ?: Usual(grams = 100.0)
}

@Serializable data class Portion(val id: Long, val food: String, val name: String, val unit: String, val grams: Double)
@Serializable data class Favourite(val id: Long, val name: String, val kcal: Double? = null, @SerialName("protein_g") val protein: Double? = null)
@Serializable data class Weight(val id: Long, @SerialName("client_id") val clientId: String? = null, val kg: Double, val at: String, @SerialName("average_7d") val average: Double? = null)
@Serializable data class Drink(val id: Long, @SerialName("client_id") val clientId: String? = null, val ml: Int, val at: String = "")
@Serializable data class Water(@SerialName("drunk_ml") val drunk: Int = 0, val entries: List<Drink> = emptyList())

@Serializable data class SuggestedFood(val food: String, val name: String, val grams: Double, val kcal: Double? = null, @SerialName("protein_g") val protein: Double? = null)
@Serializable data class Suggestion(val id: Long, val day: String = "", val text: String, val foods: List<SuggestedFood> = emptyList(), val by: String = "")

@Serializable data class Target(val nutrient: String, val value: Double, val kind: String = "aim", val from: String = "formula", val how: String = "") {
    val limit get() = kind == "max"
}

@Serializable data class GapOption(
    val food: String, val name: String, val count: Double? = null, val unit: String? = null, val grams: Double,
    @SerialName("protein_g") val protein: Double? = null, val kcal: Double? = null,
)
@Serializable data class Gap(val left: Double = 0.0, @SerialName("at_most") val atMost: Boolean = false, val options: List<GapOption> = emptyList(), val text: String = "")

@Serializable data class Profile(
    val sex: String? = null, @SerialName("birth_year") val birthYear: Int? = null, @SerialName("height_cm") val heightCm: Double? = null,
    @SerialName("weight_kg") val weightKg: Double? = null, val activity: String? = null, val goal: String = "keep",
    @SerialName("rate_kg_week") val rate: Double = 0.5, val diet: String = "egg", @SerialName("protein_per_kg") val proteinPerKg: Double = 1.2,
    @SerialName("carbs_share") val carbsShare: Int = 60, val own: Map<String, Double?> = emptyMap(), val complete: Boolean = false,
)
@Serializable data class ProfileAnswer(
    val profile: Profile = Profile(), val targets: List<Target> = emptyList(), val formula: List<String> = emptyList(), val warnings: List<String> = emptyList(),
)

@Serializable data class Day(
    val day: String, val meals: List<Meal> = emptyList(), val totals: Nutrients = emptyMap(), val unknown: Map<String, Int> = emptyMap(),
    val targets: List<Target> = emptyList(), val left: Map<String, Double?> = emptyMap(), val water: Water = Water(),
    val gap: Gap? = null, val suggestions: List<Suggestion> = emptyList(),
) {
    fun target(nutrient: String) = targets.firstOrNull { it.nutrient == nutrient }
}

@Serializable data class RangeDay(
    val day: String, val logged: Boolean = false, val kcal: Double? = null, @SerialName("protein_g") val protein: Double? = null,
    @SerialName("carbs_g") val carbs: Double? = null, @SerialName("fat_g") val fat: Double? = null, val estimates: Int = 0,
) {
    fun value(nutrient: String): Double? = if (!logged) null else when (nutrient) { "kcal" -> kcal; "protein_g" -> protein; "carbs_g" -> carbs; else -> fat }
}
@Serializable data class TopFood(val food: String, val name: String, val times: Int, val grams: Double = 0.0)
@Serializable data class Range(
    val from: String, val to: String, @SerialName("days_counted") val counted: Int = 0, @SerialName("today_left_out") val todayLeftOut: Boolean = false,
    val averages: Nutrients = emptyMap(), val unknown: Map<String, Int> = emptyMap(), val targets: List<Target> = emptyList(), val days: List<RangeDay> = emptyList(),
    @SerialName("protein_streak") val streak: Int = 0, @SerialName("top_foods") val topFoods: List<TopFood> = emptyList(), val weights: List<Weight> = emptyList(),
)

@Serializable data class WorksNow(
    @SerialName("agent_hook") val agentHook: Boolean = false, val alerts: Boolean = false, val local: Boolean = false,
    @SerialName("local_error") val localError: String = "", @SerialName("local_model") val localModel: String = "",
)
@Serializable data class Nudge(val on: Boolean = false, val at: String = "")
@Serializable data class Nudges(val lunch: Nudge = Nudge(at = "15:00"), val evening: Nudge = Nudge(at = "21:30"))
@Serializable data class Settings(
    val analysis: String = "agent_then_local", @SerialName("works_now") val works: WorksNow = WorksNow(), val tz: String = "",
    val nudges: Nudges = Nudges(), @SerialName("note_seen") val noteSeen: Boolean = true,
)

/** All the phone keeps of the server (section 12). [now] is empty until the first copy has arrived. */
@Serializable data class Bundle(
    @SerialName("instance_id") val instance: String = "", val seq: Long = 0, val now: String = "", val profile: Profile = Profile(), val targets: List<Target> = emptyList(),
    val settings: Settings = Settings(), val days: List<Day> = emptyList(), val favourites: List<Favourite> = emptyList(), val foods: List<Food> = emptyList(),
) {
    fun day(date: String) = days.firstOrNull { it.day == date }
    fun meal(id: Long) = days.firstNotNullOfOrNull { d -> d.meals.firstOrNull { it.id == id } }
}

@Serializable data class Actor(val type: String = "me", val name: String = "", val via: String = "")
@Serializable data class Change(
    val id: Long, val at: String, val kind: String = "", val title: String = "", val actor: Actor = Actor(), val summary: String = "",
    @SerialName("can_undo") val canUndo: Boolean = false, val undone: Boolean = false,
)
@Serializable data class Key(val id: Long, val name: String, val scope: String = "read", val prefix: String = "", @SerialName("last_used_at") val lastUsed: String? = null)

/** [features] and [status] come from servers with shared accounts; an older one sends neither, and refuses nothing. */
@Serializable data class User(
    val id: Long, val email: String = "", val name: String = "", val admin: Boolean = false, val features: List<String>? = null, val status: String = "active",
) {
    /** "see", "log" or "agents". An admin decides on the server. */
    fun may(feature: String) = admin || features == null || feature in features
    /** What only an admin changes: who looks at the photos, and the reminders. */
    val manages get() = admin || features == null
}
@Serializable data class Session(val token: String, val user: User)
@Serializable data class Me(val user: User? = null, val name: String = "", @SerialName("instance_id") val instance: String = "")
@Serializable data class Health(val app: String = "", val version: String = "")
@Serializable data class SsoOffer(val name: String = "single sign-on")
/** [sso] is null when the server has no single sign-on, or is too old to know it. */
@Serializable data class AuthState(@SerialName("needs_owner") val needsOwner: Boolean = false, val sso: SsoOffer? = null)

@Serializable data class Foods(val foods: List<Food> = emptyList())
@Serializable data class Portions(val portions: List<Portion> = emptyList())
@Serializable data class Changes(val changes: List<Change> = emptyList(), @SerialName("next_cursor") val next: String? = null)
@Serializable data class Meals(val meals: List<Meal> = emptyList())
@Serializable data class Keys(val keys: List<Key> = emptyList())
@Serializable data class NewKey(val key: Key, val token: String)
@Serializable data class Learned(val portion: Portion, @SerialName("change_id") val changeId: Long? = null, val was: Double? = null)
@Serializable data class Corrected(val meal: Meal, val learned: Learned? = null)
@Serializable data class Problem(val detail: JsonElement? = null, val code: String? = null)

/**
 * One thing made on the phone and not (known to be) on the server yet: a meal, water, a weight, or "Looks right" on a meal.
 * [body] never changes once it was [tried], so sending it twice is the same request twice.
 */
@Serializable data class Op(
    val id: String, val kind: String, val body: JsonObject, val at: String, val title: String = "",
    /** File name in the outbox folder. */
    val photo: String? = null,
    /** The send sheet is still open on it. It goes out when the sheet closes, the app is left, or the app starts again. */
    val held: Boolean = false,
    val tried: Boolean = false, val sent: Boolean = false,
    /** Undone after it may have arrived: send it, learn its number, then delete it there. */
    val cancelled: Boolean = false,
    /** The server's sentence, when it said no. */
    val refused: String? = null,
    val meal: Long = 0, val seen: String = "",
) {
    companion object {
        const val MEAL = "meal"
        const val WATER = "water"
        const val WEIGHT = "weight"
        const val CONFIRM = "confirm"
    }
}
