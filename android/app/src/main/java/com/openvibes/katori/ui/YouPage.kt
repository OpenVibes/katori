package com.openvibes.katori.ui

import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Icon
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import com.openvibes.katori.BuildConfig
import com.openvibes.katori.data.Bundle
import com.openvibes.katori.data.Change
import com.openvibes.katori.data.Meal
import com.openvibes.katori.data.Op
import com.openvibes.katori.logic.Times
import com.openvibes.katori.logic.Words
import kotlinx.coroutines.launch
import java.io.IOException

@Composable
fun YouPage(model: Model, b: Bundle) {
    val out by model.app.book.outgoing.collectAsState()
    var elsewhere by remember { mutableIntStateOf(model.app.book.elsewhere().values.sum()) }
    var leaving by remember { mutableStateOf(false) }
    var deleting by remember { mutableStateOf(false) }
    val waiting = out.count { !it.held && !it.sent && !it.cancelled && it.kind != Op.CONFIRM }
    PageList {
        item { Header(model.app.store.name.ifEmpty { "You" }) }
        item { StateLine(model) }
        item {
            Panel(inset = 0.dp) {
                val kcal = b.targets.firstOrNull { it.nutrient == "kcal" }
                val protein = b.targets.firstOrNull { it.nutrient == "protein_g" }
                Entry("Profile", if (kcal != null && protein != null) "${Words.amount("kcal", kcal.value)} · ${Words.amount("protein_g", protein.value)} protein a day" else if (protein != null) "${Words.amount("protein_g", protein.value)} protein a day" else "Your weight, height and targets", Icons.Target, onClick = { model.open(Page.Profile) }) { Go() }
                Line()
                Entry("Settings", "Photos, reminders, notifications, account", Icons.Settings, onClick = { model.open(Page.Settings) }) { Go() }
                Line()
                Entry("What changed", "By you and by agents, with undo", Icons.History, onClick = { model.open(Page.Changes) }) { Go() }
                Line()
                Entry("Trash", "Deleted meals, for 30 days", Icons.Trash, onClick = { model.open(Page.Trash) }) { Go() }
            }
        }
        if (waiting > 0) item { Rows(listOf(waiting)) { Entry(Words.waitingMeals(it), "Tap to see them", Icons.Send, Skin.warn, onClick = { model.open(Page.Waiting) }) { Go() } } }
        if (elsewhere > 0) item {
            Panel(gap = 6.dp) {
                Text(if (elsewhere == 1) "1 meal is waiting for your other server." else "$elsewhere meals are waiting for your other server.", style = Type.strong)
                Hint("They go out when you sign in there again.")
                Btn("Delete", { deleting = true }, look = Look.Danger)
            }
        }
        item {
            Panel(inset = 0.dp) {
                Entry(model.app.store.server, model.app.store.email)
                Line()
                Entry("Sign out", icon = Icons.SignOut, tint = Skin.bad, onClick = { leaving = true })
            }
        }
        item { Hint("Katori ${BuildConfig.VERSION_NAME} · Snap the plate, see what's left.", Modifier.padding(start = 4.dp)) }
    }
    if (leaving) Confirm(
        "Sign out?", (when (waiting) { 0 -> ""; 1 -> "1 thing isn't on your server yet. It stays on this phone and goes out when you sign in here again. "; else -> "$waiting things aren't on your server yet. They stay on this phone and go out when you sign in here again. " }) + "The phone's copy of your diary is deleted.",
        "Sign out", danger = true, onClose = { leaving = false },
    ) { model.signOut() }
    if (deleting) Confirm("Delete them?", "Their photos are only on this phone. They will be gone.", "Delete", danger = true, onClose = { deleting = false }) { model.app.book.deleteElsewhere(); elsewhere = 0 }
}

@Composable
private fun Go() = Icon(Icons.Right, null, tint = Skin.quiet)

/** Who changed what, by day, with the way back. */
@Composable
fun ChangesPage(model: Model) {
    val b by model.book.collectAsState()
    var kinds by remember { mutableStateOf("") }
    var all by remember { mutableStateOf<List<Change>>(emptyList()) }
    var next by remember { mutableStateOf<String?>(null) }
    var note by remember { mutableStateOf("Loading…") }
    suspend fun load(more: Boolean) { try {
        val got = model.app.api()?.changes(kinds, if (more) next else null)
        if (got != null) { all = if (more) all + got.changes else got.changes; next = got.next; note = if (all.isEmpty()) "Nothing changed yet." else "" }
    } catch (e: IOException) {
        note = e.message.orEmpty()
    } }
    LaunchedEffect(kinds, b.seq) { load(false) }
    val scope = rememberCoroutineScope()
    PageList {
        item { Header("What changed", model::back) }
        item {
            fun of(what: String, vararg events: String) = events.joinToString(",") { "katori.$what.$it" }
            Choice(listOf("" to "All", of("meal", "created", "analysed", "failed", "confirmed", "updated", "deleted", "restored") to "Meals", of("portion", "created", "updated", "deleted") + "," + of("food", "created", "updated", "deleted") to "Foods", of("weight", "created", "deleted") to "Weight"), kinds) { kinds = it }
        }
        if (note.isNotEmpty()) item { Text(note, style = Type.body, color = Skin.quiet) }
        all.groupBy { Times.wall(it.at, model.zone)?.toLocalDate() }.forEach { (day, list) ->
            if (day != null) item { Text(Times.dayName(day, model.today()), style = Type.label, color = Skin.quiet, modifier = Modifier.padding(top = 4.dp)) }
            item {
                Rows(list) { c ->
                    val who = when (c.actor.type) { "me" -> "You, ${c.actor.via}"; "app" -> "Katori"; else -> c.actor.name }
                    Entry(c.title.ifEmpty { c.summary }, (if (c.title.isEmpty() || c.summary == c.title) "" else c.summary.removePrefix(c.title + ": ") + " · ") + who + " · " + Times.clock(c.at, model.zone) + if (c.undone) " · undone" else "") {
                        if (model.writes && c.canUndo && !c.undone) Btn("Undo", { model.direct { it.undo(c.id); model.say("Undone.") } }, look = Look.Quiet, edge = 8.dp)
                    }
                }
            }
        }
        if (next != null) item { Btn("Show more", { scope.launch { load(true) } }, Modifier.fillMaxWidth()) }
    }
}

@Composable
fun TrashPage(model: Model) {
    val b by model.book.collectAsState()
    var all by remember { mutableStateOf<List<Meal>>(emptyList()) }
    var note by remember { mutableStateOf("Loading…") }
    var asking by remember { mutableStateOf<Meal?>(null) }
    LaunchedEffect(b.seq) {
        try {
            all = model.app.api()?.trash().orEmpty()
            note = if (all.isEmpty()) "The trash is empty. Deleted meals stay here for 30 days." else ""
        } catch (e: IOException) {
            note = e.message.orEmpty()
        }
    }
    PageList {
        item { Header("Trash", model::back) }
        if (note.isNotEmpty()) item { Text(note, style = Type.body, color = Skin.quiet) }
        if (all.isNotEmpty()) item {
            Rows(all) { m ->
                Row(Modifier.padding(horizontal = 16.dp, vertical = 10.dp)) {
                    Column {
                        Text(m.title.ifEmpty { Words.slot(m.slot) }, style = Type.strong)
                        Hint(Words.mealTime(m, model.zone, model.today()))
                        if (model.writes) Buttons {
                            Btn("Restore", { model.direct { val done = it.restore(m.id); model.say("Restored.", *model.undo(done.change).toTypedArray()) } })
                            Btn("Delete forever", { asking = m }, look = Look.Danger)
                        }
                    }
                }
            }
        }
    }
    asking?.let { m -> Confirm("Delete forever?", "The photo is removed for good.", "Delete forever", danger = true, onClose = { asking = null }) { model.direct { it.deleteForever(m.id); model.say("Deleted for good.") } } }
}
