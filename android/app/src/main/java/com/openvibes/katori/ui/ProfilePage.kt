package com.openvibes.katori.ui

import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableFloatStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import com.openvibes.katori.data.Bundle
import com.openvibes.katori.data.KatoriJson
import com.openvibes.katori.data.ProfileAnswer
import com.openvibes.katori.logic.Nutrient
import com.openvibes.katori.logic.Words
import kotlinx.coroutines.delay
import kotlinx.serialization.json.JsonNull
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.put
import java.io.IOException

/** The same facts as at the start, saved when changed, and the targets that follow from them. */
@Composable
fun ProfilePage(model: Model, b: Bundle) {
    var got by remember { mutableStateOf(model.app.book.kept("profile")?.let { runCatching { KatoriJson.decodeFromString<ProfileAnswer>(it) }.getOrNull() } ?: ProfileAnswer(b.profile, b.targets)) }
    var a by remember { mutableStateOf(About(got.profile)) }
    var saved by remember { mutableStateOf(a) }
    var how by remember { mutableStateOf(false) }
    var own by remember { mutableStateOf<Nutrient?>(null) }
    val reach by model.app.reachable.collectAsState()

    suspend fun set(body: JsonObject) {
        got = (model.app.api() ?: return).setProfile(body)
        model.say("Targets updated from today.")
        model.direct {}
    }
    LaunchedEffect(b.seq) {
        try {
            val text = model.app.api()?.profile() ?: return@LaunchedEffect
            got = KatoriJson.decodeFromString<ProfileAnswer>(text)
            model.app.book.keep("profile", text)
            // Changed somewhere else, and nothing is being typed here.
            if (a == saved) { saved = About(got.profile); a = saved }
        } catch (_: IOException) {
            // The ones from before stay.
        }
    }
    LaunchedEffect(a) {
        if (!model.writes || a == saved || !a.ready) return@LaunchedEffect
        delay(700)
        val body = a.body()
        try {
            // The weight is sent only when it was changed: it makes a new weighing.
            set(if (a.weight == saved.weight) JsonObject(body - "weight_kg") else body)
            saved = a
        } catch (e: IOException) {
            model.failed(e)
        }
    }

    Box(Modifier.imePadding()) {
        PageList {
            item { Header("Profile", model::back) }
            item { StateLine(model) }
            if (model.writes) item { Panel(gap = 14.dp) { AboutFields(a) { if (reach) a = it else model.say("Connect to change your profile.") } } }
            if (model.writes) item {
                Panel(gap = 4.dp) {
                    Slider("Protein per kg", got.profile.proteinPerKg.toFloat(), 0.6f..3f, { Math.round(it * 10) / 10.0 }, { "${Words.num(it)} g for each kg" }) { v -> model.direct { set(buildJsonObject { put("protein_per_kg", v) }) } }
                    Slider("Carbs / fat split", got.profile.carbsShare.toFloat(), 0f..100f, { Math.round(it / 5) * 5.0 }, { "${Words.whole(it)} % carbs, ${Words.whole(100 - it)} % fat" }) { v -> model.direct { set(buildJsonObject { put("carbs_share", v.toInt()) }) } }
                }
            }
            item { Title("Your targets", Modifier.padding(top = 4.dp)) }
            items(got.warnings.size) { Text(got.warnings[it], style = Type.body, color = Skin.warn) }
            got.targets.firstOrNull { it.nutrient == "kcal" && "resting energy" in it.how }?.let { t -> item { Hint("Kept at your resting energy, ${Words.amount("kcal", t.value)}.") } }
            if (got.formula.isNotEmpty()) item {
                Btn("How this is worked out", { how = !how }, look = Look.Quiet, edge = 0.dp)
                if (how) Column { got.formula.forEach { Hint(it) } }
            }
            item {
                Rows(Words.nutrients) { n ->
                    val t = got.targets.firstOrNull { it.nutrient == n.key }
                    Entry(n.label, when { t == null -> "No target"; t.from == "mine" -> "your own number"; else -> t.how }, value = t?.let { (if (it.limit) "at most " else "") + Words.amount(n.key, it.value) }, enabled = reach, onClick = if (model.writes) ({ own = n }) else null)
                }
            }
        }
    }
    own?.takeIf { model.writes }?.let { n ->
        val t = got.targets.firstOrNull { it.nutrient == n.key }
        suspend fun put(value: Double?) = set(JsonObject(mapOf("own" to JsonObject(mapOf(n.key to (value?.let(::JsonPrimitive) ?: JsonNull))))))
        Prompt(
            n.label, "Use my own number", t?.value?.let(Words::num).orEmpty(), unit = n.unit, about = t?.takeIf { it.from != "mine" }?.how?.let { "Now: $it" },
            more = if (t?.from == "mine") "Back to the formula" to suspend { put(null) } else null, onClose = { own = null },
        ) { text -> put(text.number()?.takeIf { it > 0 } ?: throw Say("Type a number above 0.")) }
    }
}

@Composable
private fun Slider(label: String, start: Float, range: ClosedFloatingPointRange<Float>, snap: (Float) -> Double, say: (Double) -> String, onDone: (Double) -> Unit) {
    var v by remember(start) { mutableFloatStateOf(start) }
    Row(verticalAlignment = Alignment.CenterVertically) {
        Text(label, style = Type.label, color = Skin.quiet, modifier = Modifier.weight(1f))
        Text(say(snap(v)), style = Type.strong)
    }
    Slide(v, range, label, { onDone(snap(v)) }) { v = it }
}
