package com.openvibes.katori.ui

import androidx.activity.compose.BackHandler
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.imePadding
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import com.openvibes.katori.data.Bundle
import com.openvibes.katori.data.Profile
import com.openvibes.katori.data.ProfileAnswer
import com.openvibes.katori.logic.Words
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.put
import java.io.IOException

private val activities = listOf(
    "sitting" to "Mostly sitting", "light" to "Light: on your feet a bit", "moderate" to "Moderate: sport 3–5 times a week",
    "active" to "Active: sport most days", "very_active" to "Very active: hard work or sport every day",
)

/** The fields of a profile, as they were typed. */
data class About(
    val sex: String?, val year: String, val height: String, val weight: String, val activity: String?, val goal: String, val rate: Double, val diet: String,
) {
    constructor(p: Profile) : this(p.sex, p.birthYear?.toString().orEmpty(), p.heightCm?.let(Words::num).orEmpty(), p.weightKg?.let(Words::num).orEmpty(), p.activity, p.goal, p.rate, p.diet)

    /** Only what is filled in; an empty field changes nothing. */
    fun body(): JsonObject = buildJsonObject {
        if (sex != null) put("sex", sex)
        year.number()?.let { put("birth_year", it.toInt()) }
        height.number()?.let { put("height_cm", it) }
        weight.number()?.let { put("weight_kg", it) }
        if (activity != null) put("activity", activity)
        put("goal", goal); put("rate_kg_week", rate); put("diet", diet)
    }

    /** Half-typed numbers aren't sent: 19 isn't a year of birth yet. */
    val ready: Boolean get() = (year.isEmpty() || year.length == 4) && (height.isEmpty() || (height.number() ?: 0.0) >= 80) && (weight.isEmpty() || (weight.number() ?: 0.0) >= 20)
}

@Composable
fun AboutFields(a: About, onChange: (About) -> Unit) {
    var picking by remember { mutableStateOf(false) }
    @Composable fun part(label: String, hint: String? = null, content: @Composable () -> Unit) = Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
        Text(label, style = Type.label, color = Skin.quiet)
        content()
        if (hint != null) Hint(hint)
    }
    part("Sex", "Used only for the energy formula") { Choice(listOf("female" to "Female", "male" to "Male", "other" to "Other"), a.sex) { onChange(a.copy(sex = it)) } }
    Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
        Field(a.year, { onChange(a.copy(year = it.filter(Char::isDigit).take(4))) }, "Year of birth", Modifier.weight(1f), hint = "1990", keyboard = KeyboardType.Number, action = ImeAction.Next)
        Field(a.height, { onChange(a.copy(height = it)) }, "Height", Modifier.weight(1f), unit = "cm", keyboard = KeyboardType.Decimal, action = ImeAction.Next)
    }
    Field(a.weight, { onChange(a.copy(weight = it)) }, "Weight", Modifier.fillMaxWidth(0.5f), unit = "kg", keyboard = KeyboardType.Decimal, action = ImeAction.Done)
    part("Activity") { Btn(activities.firstOrNull { it.first == a.activity }?.second ?: "Choose one", { picking = true }, icon = Icons.Down) }
    part("Goal") { Choice(listOf("lose" to "Lose", "keep" to "Keep", "gain" to "Gain"), a.goal) { onChange(a.copy(goal = it)) } }
    if (a.goal != "keep") part("Pace") { Choice(listOf(0.25 to "¼ kg", 0.5 to "½ kg", 0.75 to "¾ kg a week"), a.rate) { onChange(a.copy(rate = it)) } }
    part("Diet") { Choice(listOf("veg" to "Veg", "egg" to "Veg and egg", "non-veg" to "Everything"), a.diet) { onChange(a.copy(diet = it)) } }
    if (picking) MenuSheet("Activity", { picking = false }, activities.map { (id, label) -> MenuItem(label, if (id == a.activity) Icons.Check else null) { onChange(a.copy(activity = id)) } })
}

/** The first start: a few facts, and what they mean, live. */
@Composable
fun AboutPage(model: Model, b: Bundle) {
    var a by remember { mutableStateOf(About(b.profile)) }
    var got by remember { mutableStateOf<ProfileAnswer?>(null) }
    var how by remember { mutableStateOf(false) }
    var error by remember { mutableStateOf("") }
    val scope = rememberCoroutineScope()
    LaunchedEffect(a) {
        if (!a.ready) return@LaunchedEffect
        delay(300)
        try {
            got = model.app.api()?.setProfile(a.body(), dry = true)
            error = ""
        } catch (e: IOException) {
            error = e.message.orEmpty()
        }
    }
    fun finish(save: Boolean) = scope.launch {
        try {
            val api = model.app.api() ?: return@launch
            if (save) api.setProfile(a.body())
            api.setSettings { put("note_seen", true) }
            model.aboutDone = true
            model.refresh()
        } catch (e: IOException) {
            error = e.message.orEmpty()
        }
    }
    BackHandler { finish(false) }
    Box(Modifier.imePadding()) {
        PageList {
            item { Header("About you") }
            item { Panel(gap = 14.dp) { AboutFields(a) { a = it } } }
            item {
                Panel(gap = 6.dp) {
                    val kcal = got?.targets?.firstOrNull { it.nutrient == "kcal" }
                    val protein = got?.targets?.firstOrNull { it.nutrient == "protein_g" }
                    if (kcal != null && protein != null) Text("${Words.amount("kcal", kcal.value)} · ${Words.amount("protein_g", protein.value)} protein a day", style = Type.heading)
                    else if (protein != null) Text("${Words.amount("protein_g", protein.value)} protein a day", style = Type.heading)
                    else Text("Fill in all of it and your day shows up here.", style = Type.body, color = Skin.quiet)
                    got?.warnings?.forEach { Text(it, style = Type.body, color = Skin.warn) }
                    if (!got?.formula.isNullOrEmpty()) Btn("How this is worked out", { how = !how }, look = Look.Quiet, edge = 0.dp)
                    if (how) got?.formula?.forEach { Hint(it) }
                }
            }
            item { Text("These are estimates, not medical advice. You can set your own numbers at any time.", style = Type.body, color = Skin.quiet) }
            if (error.isNotEmpty()) item { Text(error, style = Type.body, color = Skin.bad) }
            item {
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    Btn("Later", { finish(false) }, Modifier.weight(1f))
                    Btn("Start", { finish(true) }, Modifier.weight(2f), Look.Primary)
                }
            }
        }
    }
}
