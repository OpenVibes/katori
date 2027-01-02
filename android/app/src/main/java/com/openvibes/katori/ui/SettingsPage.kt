@file:OptIn(ExperimentalMaterial3Api::class)

package com.openvibes.katori.ui

import android.content.ActivityNotFoundException
import android.content.ClipData
import android.content.ClipDescription
import android.content.ClipboardManager
import android.content.Context
import android.content.Intent
import android.net.Uri
import android.os.Build
import android.os.PersistableBundle
import androidx.compose.foundation.border

import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.text.selection.SelectionContainer
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.RadioButton
import androidx.compose.material3.RadioButtonDefaults
import androidx.compose.material3.Text
import androidx.compose.material3.TimeInput
import androidx.compose.material3.TimePickerDefaults
import androidx.compose.material3.rememberTimePickerState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.unit.dp
import com.openvibes.katori.data.ApiError
import com.openvibes.katori.data.Bundle
import com.openvibes.katori.data.Key
import com.openvibes.katori.data.NewKey
import com.openvibes.katori.data.Nudge
import com.openvibes.katori.data.Settings
import com.openvibes.katori.logic.Times
import com.openvibes.katori.service.LiveService
import kotlinx.coroutines.launch
import kotlinx.serialization.json.JsonObjectBuilder
import kotlinx.serialization.json.put
import kotlinx.serialization.json.putJsonObject
import java.io.IOException
import java.time.LocalTime

private val modes = listOf(
    Triple("agent_then_local", "An agent, then my server", "Asks your agent first, then the model on your server."),
    Triple("agent", "An agent only", "Waits for an agent and never runs the model."),
    Triple("local", "Only my server", "No photo leaves your server."),
)

@Composable
fun SettingsPage(model: Model, b: Bundle, allowNotifications: () -> Unit) {
    val s = b.settings
    val reach by model.app.reachable.collectAsState()
    var leaving by remember { mutableStateOf<String?>(null) }
    var stay by remember { mutableStateOf(model.app.store.stayConnected) }
    var everywhere by remember { mutableStateOf(false) }
    var naming by remember { mutableStateOf(false) }
    var password by remember { mutableStateOf(false) }
    val context = LocalContext.current

    fun set(message: (Settings) -> String, body: JsonObjectBuilder.() -> Unit) = model.direct { model.say(message(it.setSettings(body))) }
    fun mode(id: String) = set({ new ->
        val agent = new.works.agentHook || new.works.alerts
        when {
            id == "local" && !new.works.local -> "The model isn't running, so photos will wait."
            id == "local" -> "Agents can't see your photos any more."
            id == "agent" && !agent -> "No agent is set up yet, so photos will wait."
            id == "agent_then_local" && !agent -> "No agent is set up yet, so your server's model does it."
            else -> "Saved."
        }
    }) { put("analysis", id) }

    Box(Modifier.imePadding()) {
        PageList {
            item { Header("Settings", model::back) }
            item { StateLine(model) }
            if (model.me.manages) item {
                Panel(gap = 8.dp) {
                    Title("Who looks at your photos")
                    modes.forEach { (id, name, about) ->
                        val on = s.analysis == id
                        Row(
                            Modifier.fillMaxWidth().clip(Corner).border(1.dp, if (on) Skin.beet else Skin.line, Corner)
                                .selectable(on, enabled = reach, role = Role.RadioButton) { if (s.analysis == "local" && id != "local") leaving = id else if (!on) mode(id) }.padding(12.dp),
                            verticalAlignment = Alignment.CenterVertically,
                        ) {
                            RadioButton(on, null, Modifier.size(20.dp), colors = RadioButtonDefaults.colors(selectedColor = Skin.beet, unselectedColor = Skin.quiet))
                            Column(Modifier.padding(start = 12.dp)) {
                                Text(name, style = Type.strong)
                                Hint(about)
                            }
                        }
                    }
                    Hint("Agents such as Claude or Codex send the photo to their provider. With 'Only my server' no photo leaves it, old ones included.")
                }
            }
            item {
                val w = s.works
                Rows(listOf(
                    "Agent hook" to if (w.agentHook) "set" else "not set", "Alerts" to if (w.alerts) "on" else "off",
                    (if (w.localModel.isEmpty()) "Model" else "Model ${w.localModel}") to when { w.local -> "ready"; w.localError.isEmpty() -> "not reachable"; else -> "not reachable (${w.localError})" },
                )) { (name, state) -> Entry(name, value = state) }
            }
            if (model.me.manages) item { Title("Reminders", Modifier.padding(top = 4.dp)) }
            if (model.me.manages) item {
                Panel(inset = 0.dp) {
                    NudgeRow("No lunch by ${s.nudges.lunch.at}", "Only when no lunch is logged", s.nudges.lunch, reach) { n -> if (n.on && !model.canNotify) allowNotifications(); set({ "Saved." }) { nudge("lunch", n, "evening", s.nudges.evening) } }
                    Line()
                    NudgeRow("The day at ${s.nudges.evening.at}", "Calories and protein so far", s.nudges.evening, reach) { n -> if (n.on && !model.canNotify) allowNotifications(); set({ "Saved." }) { nudge("evening", n, "lunch", s.nudges.lunch) } }
                }
            }
            item { Title("This phone", Modifier.padding(top = 4.dp)) }
            item {
                Panel(inset = 0.dp) {
                    Entry("Notifications", if (model.canNotify) "One quiet line when a meal's numbers are there" else "Off. Tap to allow them.", value = if (model.canNotify) "on" else "off", onClick = allowNotifications)
                    Line()
                    Toggle("Stay connected", "The numbers arrive at once, not at the next look every 15 minutes. Android shows a small notification for it.", stay) {
                        stay = it
                        model.app.store.stayConnected = it
                        LiveService.sync(model.app, it)
                    }
                }
            }
            if (model.me.may("agents")) {
                item { Title("AI access", Modifier.padding(top = 4.dp)) }
                item { KeysPanel(model, reach) }
            }
            item { Title("Account", Modifier.padding(top = 4.dp)) }
            item {
                Panel(inset = 0.dp) {
                    // Only a server with shared accounts has these pages.
                    if (model.me.features != null) {
                        Entry("People and account", "Opens in the browser", enabled = reach, onClick = {
                            val page = model.app.store.server + if (model.me.admin) "/app/#/settings/people" else "/app/#/settings/account"
                            try {
                                context.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(page)))
                            } catch (_: ActivityNotFoundException) {
                                model.say("This phone has no browser.")
                            }
                        })
                        Line()
                    }
                    Entry("Name", value = model.app.store.name, enabled = reach, onClick = { naming = true })
                    Line()
                    Entry("Change password", "At least 10 characters", enabled = reach, onClick = { password = true })
                    Line()
                    Entry("Sign out everywhere", "This also turns off all keys.", enabled = reach, onClick = { everywhere = true })
                }
            }
        }
    }
    leaving?.let { id -> Confirm("Allow agents to see your photos?", "Agents will be able to see your photos, also the ones from before.", "Allow", no = "Keep them here", onClose = { leaving = null }) { mode(id) } }
    if (everywhere) Confirm("Sign out everywhere?", "This also turns off all keys.", "Sign out everywhere", danger = true, onClose = { everywhere = false }) { model.signOut(everywhere = true) }
    if (naming) Prompt("Your name", "Name", model.app.store.name, number = false, onClose = { naming = false }) { name ->
        val new = name.trim().ifEmpty { throw Say("Type a name.") }
        (model.app.api() ?: throw Say("Sign in first.")).rename(new)
        model.app.store.saveName(new)
    }
    if (password) PasswordSheet(model) { password = false }
}

private fun JsonObjectBuilder.nudge(name: String, n: Nudge, other: String, o: Nudge) = putJsonObject("nudges") {
    putJsonObject(name) { put("on", n.on); put("at", n.at) }
    putJsonObject(other) { put("on", o.on); put("at", o.at) }
}

@Composable
private fun NudgeRow(title: String, about: String, n: Nudge, able: Boolean, onChange: (Nudge) -> Unit) {
    var picking by remember { mutableStateOf(false) }
    Toggle(title, about, n.on, able) { onChange(n.copy(on = it)) }
    if (n.on) Box(Modifier.padding(start = 8.dp, bottom = 6.dp)) { Btn("Change the time", { picking = true }, look = Look.Quiet, enabled = able, edge = 8.dp) }
    if (picking) {
        val at = Times.time(n.at) ?: LocalTime.NOON
        val clock = rememberTimePickerState(at.hour, at.minute, is24Hour = true)
        Sheet(title.substringBefore(" by").substringBefore(" at"), { picking = false }) {
            TimeInput(clock, Modifier.align(Alignment.CenterHorizontally), colors = TimePickerDefaults.colors(timeSelectorSelectedContainerColor = Skin.ground, timeSelectorSelectedContentColor = Skin.text, timeSelectorUnselectedContainerColor = Skin.ground, timeSelectorUnselectedContentColor = Skin.text))
            Btn("Save", { picking = false; onChange(n.copy(at = Times.clock(LocalTime.of(clock.hour, clock.minute)))) }, Modifier.fillMaxWidth(), Look.Primary)
        }
    }
}

private val scopes = listOf("read" to "Can read", "analyse" to "Can analyse meals", "full" to "Can do everything")

@Composable
private fun KeysPanel(model: Model, able: Boolean) {
    val b by model.book.collectAsState()
    var keys by remember { mutableStateOf<List<Key>?>(null) }
    var round by remember { mutableIntStateOf(0) }
    var making by remember { mutableStateOf(false) }
    var revoking by remember { mutableStateOf<Key?>(null) }
    LaunchedEffect(round, b.seq) {
        try {
            keys = model.app.api()?.keys()
        } catch (_: IOException) {
            // Only with a connection.
        }
    }
    Panel(inset = 0.dp) {
        keys.orEmpty().forEach { k ->
            Entry(k.name, scopes.first { it.first == k.scope }.second + " · " + (Times.wall(k.lastUsed, model.zone)?.let { "last used " + Times.dayName(it.toLocalDate(), model.today()).replaceFirstChar(Char::lowercase) } ?: "never used")) {
                Btn("Revoke", { revoking = k }, look = Look.Danger, enabled = able, edge = 10.dp)
            }
            Line()
        }
        Entry("New key", if (keys == null) "Keys are listed when your server can be reached." else "For Claude, Codex or another agent", Icons.Add, enabled = able, onClick = { making = true })
    }
    if (making) KeySheet(model) { making = false; round++ }
    revoking?.let { k -> Confirm("Revoke “${k.name}”?", "Whoever uses this key loses access at once.", "Revoke", danger = true, onClose = { revoking = null }) { model.direct { it.revoke(k.id); round++; model.say("Revoked.") } } }
}

@Composable
private fun KeySheet(model: Model, onClose: () -> Unit) {
    var name by remember { mutableStateOf("") }
    var scope by remember { mutableStateOf("analyse") }
    var made by remember { mutableStateOf<NewKey?>(null) }
    var error by remember { mutableStateOf("") }
    val work = rememberCoroutineScope()
    val context = LocalContext.current
    Sheet("New key", onClose) {
        val key = made
        if (key == null) {
            Field(name, { name = it; error = "" }, "Name", hint = "Claude", action = ImeAction.Done)
            Choice(scopes, scope) { scope = it }
            if (error.isNotEmpty()) Text(error, style = Type.body, color = Skin.bad)
            Btn("Make key", {
                if (name.isBlank()) error = "Give it a name." else work.launch {
                    try {
                        made = model.app.api()?.addKey(name.trim(), scope)
                    } catch (e: IOException) {
                        error = e.message.orEmpty()
                    }
                }
            }, Modifier.fillMaxWidth(), Look.Primary)
        } else {
            val command = "claude mcp add --transport http katori ${model.app.store.server}/mcp --header \"Authorization: Bearer ${key.token}\""
            Text("Copy it now, it isn't shown again.", style = Type.strong, color = Skin.warn)
            SelectionContainer { Text(key.token, style = Type.body) }
            Btn("Copy key", { copy(context, key.token) }, Modifier.fillMaxWidth(), Look.Primary)
            Hint("To connect Claude Code over MCP:")
            SelectionContainer { Text(command, style = Type.small, color = Skin.quiet) }
            Btn("Copy command", { copy(context, command) }, Modifier.fillMaxWidth())
        }
    }
}

/** Marked as secret, so the keyboard's clipboard list doesn't show it. */
private fun copy(context: Context, text: String) {
    val clip = ClipData.newPlainText("Katori key", text)
    clip.description.extras = PersistableBundle().apply { putBoolean(if (Build.VERSION.SDK_INT >= 33) ClipDescription.EXTRA_IS_SENSITIVE else "android.content.extra.IS_SENSITIVE", true) }
    context.getSystemService(ClipboardManager::class.java).setPrimaryClip(clip)
}

@Composable
private fun PasswordSheet(model: Model, onClose: () -> Unit) {
    var current by remember { mutableStateOf("") }
    var new by remember { mutableStateOf("") }
    var error by remember { mutableStateOf("") }
    val scope = rememberCoroutineScope()
    Sheet("Change password", onClose) {
        Field(current, { current = it; error = "" }, "Current password", password = true, action = ImeAction.Next)
        Field(new, { new = it; error = "" }, "New password", password = true, action = ImeAction.Done)
        Hint("At least 10 characters. Your other devices are signed out.")
        if (error.isNotEmpty()) Text(error, style = Type.body, color = Skin.bad)
        Btn("Change password", {
            if (new.length < 10) error = "At least 10 characters." else scope.launch {
                try {
                    val token = model.app.api()?.password(current, new) ?: return@launch
                    model.app.store.saveToken(token)
                    model.say("Password changed.")
                    onClose()
                } catch (e: IOException) {
                    error = if ((e as? ApiError)?.status == 401) "The current password is wrong." else e.message.orEmpty()
                }
            }
        }, Modifier.fillMaxWidth(), Look.Primary)
    }
}
