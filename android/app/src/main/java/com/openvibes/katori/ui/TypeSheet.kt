@file:OptIn(ExperimentalLayoutApi::class)

package com.openvibes.katori.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusRequester
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.unit.dp
import com.openvibes.katori.data.Bundle
import com.openvibes.katori.logic.Plates
import com.openvibes.katori.logic.Times
import com.openvibes.katori.logic.Words
import java.time.LocalDateTime
import kotlinx.coroutines.delay

/** When it was eaten and which meal it is, as chosen on a sheet. Until something is picked it is now. */
class Moment(private val model: Model) {
    var picked by mutableStateOf<LocalDateTime?>(null)
    var slot by mutableStateOf<String?>(null)
    val at get() = picked ?: model.now()
    val meal get() = slot ?: Times.slot(at.toLocalTime())
    val instant get() = at.atZone(model.zone).toInstant()
    val label get() = "${Words.slot(meal)} · " + (if (at.toLocalDate() == model.today()) "" else Times.dayName(at.toLocalDate(), model.today()) + ", ") + Times.clock(at.toLocalTime())
}

@Composable
fun MomentButton(model: Model, moment: Moment) {
    var picking by remember { mutableStateOf(false) }
    Btn(moment.label, { picking = true }, icon = Icons.Down)
    if (picking) WhenSheet(moment.meal, moment.at, model.now(), { picking = false }) { slot, at -> moment.slot = slot; moment.picked = at }
}

/** Typed words, or one tap on something eaten often. All of it works without a network. */
@Composable
fun TypeSheet(model: Model, b: Bundle) {
    var words by rememberSaveable { mutableStateOf(model.typed) }
    var error by remember { mutableStateOf("") }
    val moment = remember { Moment(model) }
    val close = { model.type(false) }
    val field = remember { FocusRequester() }
    LaunchedEffect(Unit) {
        delay(150)                                   // the sheet has to be there before the keyboard can come
        runCatching { field.requestFocus() }
    }

    fun add() {
        if (words.isBlank()) { error = "Type what you ate."; return }
        model.make(Plates.words(words.trim(), moment.instant, model.zone, moment.meal))
        close()
    }

    Sheet("Type a meal", close) {
        MomentButton(model, moment)
        Field(words, { words = it.take(500); model.typed = words; error = "" }, "What you ate", Modifier.focusRequester(field), hint = "1 banana, 1 glass milk", action = ImeAction.Done, onDone = ::add)
        if (error.isNotEmpty()) Text(error, style = Type.body, color = Skin.bad)
        Btn("Add", ::add, Modifier.fillMaxWidth(), Look.Primary)

        val yesterday = b.day(moment.at.toLocalDate().minusDays(1).toString())?.meals?.firstOrNull { it.slot == moment.meal && it.items.isNotEmpty() }
        val often = b.foods.filter { it.timesEaten > 0 }.sortedByDescending { it.timesEaten }.take(8)
        if (yesterday != null || b.favourites.isNotEmpty() || often.isNotEmpty()) {
            Text("One tap adds it", style = Type.label, color = Skin.quiet)
            FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                if (yesterday != null) Chip("Yesterday's ${Words.slot(moment.meal).lowercase()} · ${Words.kcal(yesterday.totals["kcal"], yesterday.unknown["kcal"] ?: 0)}") {
                    model.make(Plates.copy(yesterday.id, yesterday.title, moment.instant, model.zone, moment.meal)); close()
                }
                b.favourites.take(4).forEach { f ->
                    Chip(f.name + (f.kcal?.let { " · ${Words.kcal(it)}" } ?: "")) { model.make(Plates.favourite(f.id, f.name, moment.instant, model.zone, moment.meal)); close() }
                }
                often.forEach { f ->
                    Chip(f.name) { model.make(Plates.food(f.id, f.name, f.tap, moment.instant, model.zone, moment.meal)); close() }
                }
            }
        }
    }
}
