package com.openvibes.katori.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.material3.Slider
import androidx.compose.material3.SliderDefaults
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableFloatStateOf
import androidx.compose.runtime.mutableStateMapOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import com.openvibes.katori.data.Food
import com.openvibes.katori.logic.Words
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlinx.serialization.json.add
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.put
import kotlinx.serialization.json.putJsonArray
import kotlinx.serialization.json.putJsonObject
import java.io.IOException

/** A food from its label. What the label doesn't say stays unknown. [code] is kept as an alias, so the packet is found next time. */
@Composable
fun FoodForm(model: Model, name: String = "", code: String = "", onClose: () -> Unit, onSaved: (Food) -> Unit) {
    var called by rememberSaveable { mutableStateOf(name) }
    var diet by rememberSaveable { mutableStateOf("veg") }
    var more by rememberSaveable { mutableStateOf(false) }
    var piece by rememberSaveable { mutableStateOf("") }
    var unit by rememberSaveable { mutableStateOf("serving") }
    val values = remember { mutableStateMapOf<String, String>() }
    var error by remember { mutableStateOf("") }
    var busy by remember { mutableStateOf(false) }
    val scope = rememberCoroutineScope()

    fun save() {
        val wrong = values.filter { it.value.isNotBlank() && (it.value.number() ?: -1.0) < 0 }.keys.firstOrNull()
        error = when {
            called.isBlank() -> "Give it a name."
            values["kcal"].isNullOrBlank() -> "Calories per 100 g are needed."
            wrong != null -> "${Words.nutrient(wrong).label} isn't a number."
            piece.isNotBlank() && piece.number()?.let { it in 1.0..2000.0 } != true -> "The weight of one is from 1 to 2000 grams."
            else -> ""
        }
        if (error.isNotEmpty() || busy) return
        busy = true
        scope.launch {
            try {
                val api = model.app.api() ?: throw Say("Sign in first.")
                val done = api.addFood(buildJsonObject {
                    put("name", called.trim())
                    if (code.isNotEmpty()) putJsonArray("aliases") { add(code) }
                    put("diet", diet)
                    putJsonObject("per100") { values.forEach { (k, v) -> v.number()?.let { put(k, it) } } }
                })
                piece.number()?.let { api.setPortion(done.value.id, unit, it) }
                model.say("Saved “${done.value.name}”.", *model.undo(done.change).toTypedArray())
                onSaved(done.value)
                model.direct {}
            } catch (e: IOException) {
                error = e.message.orEmpty()
            } finally {
                busy = false
            }
        }
    }

    Sheet("New food from a label", onClose) {
        Field(called, { called = it }, "Name")
        if (code.isNotEmpty()) Hint("Barcode $code")
        Text("Per 100 g", style = Type.strong)
        Hint("Leave empty what the label doesn't say.")
        Numbers(Words.main.map { it.key }, values)
        if (more) Numbers(Words.nutrients.drop(4).map { it.key }, values) else Btn("More", { more = true }, look = Look.Quiet, icon = Icons.Down, edge = 0.dp)
        Text("Weight of one, if you know it", style = Type.strong)
        Choice(listOf("serving" to "Serving", "piece" to "Piece", "slice" to "Slice", "katori" to "Katori", "glass" to "Glass"), unit) { unit = it }
        Field(piece, { piece = it }, "Weight of one $unit", unit = "g", keyboard = KeyboardType.Decimal, showLabel = false)
        Text("Suits", style = Type.strong)
        Choice(listOf("veg" to "Veg", "egg" to "Veg and egg", "non-veg" to "Everything"), diet) { diet = it }
        if (error.isNotEmpty()) Text(error, style = Type.body, color = Skin.bad)
        Btn(if (busy) "Saving…" else "Save", ::save, Modifier.fillMaxWidth(), Look.Primary, enabled = !busy)
    }
}

@Composable
private fun Numbers(keys: List<String>, values: MutableMap<String, String>) = keys.chunked(2).forEach { pair ->
    Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
        pair.forEach { k ->
            val n = Words.nutrient(k)
            Field(values[k].orEmpty(), { values[k] = it }, n.label, Modifier.weight(1f), hint = if (k == "kcal") null else "unknown", unit = if (k == "water_g") "g" else n.unit, keyboard = KeyboardType.Decimal)
        }
    }
}

/** A thinner or richer version of a dish: "Home dal". The server works out the numbers while the slider moves. */
@Composable
fun VersionForm(model: Model, food: Food, onClose: () -> Unit, onSaved: (Food) -> Unit) {
    var called by rememberSaveable { mutableStateOf("Home ${food.name.lowercase()}") }
    var strength by remember { mutableFloatStateOf(1f) }
    var shown by remember { mutableStateOf(food) }
    var error by remember { mutableStateOf("") }
    val scope = rememberCoroutineScope()
    val factor = Math.round(strength * 20) / 20.0
    fun body() = buildJsonObject { put("name", called.trim().ifEmpty { food.name }); put("based_on", food.id); put("strength", factor) }
    LaunchedEffect(factor) {
        delay(200)
        try {
            shown = model.app.api()?.addFood(body(), dry = true)?.value ?: return@LaunchedEffect
            error = ""
        } catch (e: IOException) {
            error = e.message.orEmpty()
        }
    }
    Sheet("Make my version", onClose) {
        Field(called, { called = it }, "Name")
        Text(when { factor == 1.0 -> "As in the table"; factor < 1 -> "Thinner, × ${Words.num(factor)}"; else -> "Richer, × ${Words.num(factor)}" }, style = Type.strong)
        Slide(strength, 0.5f..1.5f, "How rich it is, compared with the table") { strength = it }
        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) { Hint("Thinner"); Hint("As in the table"); Hint("Richer") }
        Column {
            Hint("per 100 g")
            Text(Words.main.joinToString(" · ") { n -> Words.known(n.key, shown.per100[n.key], if (n.key in shown.partial) 1 else 0) + if (n.key == "kcal") "" else " ${n.inline}" }, style = Type.body)
        }
        if (error.isNotEmpty()) Text(error, style = Type.body, color = Skin.bad)
        Btn("Save", {
            scope.launch {
                try {
                    val done = (model.app.api() ?: throw Say("Sign in first.")).addFood(body())
                    model.say("Saved “${done.value.name}”.", *model.undo(done.change).toTypedArray())
                    onSaved(done.value)
                    model.direct {}
                } catch (e: IOException) {
                    error = e.message.orEmpty()
                }
            }
        }, Modifier.fillMaxWidth(), Look.Primary)
    }
}

@Composable
fun Slide(value: Float, range: ClosedFloatingPointRange<Float>, label: String, onDone: () -> Unit = {}, onChange: (Float) -> Unit) = Slider(
    value, onChange, Modifier.fillMaxWidth().semantics { contentDescription = label }, valueRange = range, onValueChangeFinished = onDone,
    colors = SliderDefaults.colors(thumbColor = Skin.beet, activeTrackColor = Skin.beet, inactiveTrackColor = Skin.line),
)
