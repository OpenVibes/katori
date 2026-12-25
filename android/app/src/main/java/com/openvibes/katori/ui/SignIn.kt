package com.openvibes.katori.ui

import androidx.activity.compose.BackHandler
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawingPadding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import com.openvibes.katori.data.ApiError
import com.openvibes.katori.logic.Address
import kotlinx.coroutines.launch
import java.io.IOException

private const val SHORTEST = 10          // the server's rule, said the same everywhere

/** The server first, then an account on it: a new one when it has none yet. */
@Composable
fun SignIn(model: Model) {
    val store = model.app.store
    var server by rememberSaveable { mutableStateOf(store.server) }
    var step by rememberSaveable { mutableStateOf(if (store.server.isEmpty()) "server" else "in") }
    var name by rememberSaveable { mutableStateOf("") }
    var email by rememberSaveable { mutableStateOf(store.email) }
    var password by remember { mutableStateOf("") }
    var error by rememberSaveable { mutableStateOf("") }
    var busy by remember { mutableStateOf(false) }
    val scope = rememberCoroutineScope()
    val focus = LocalFocusManager.current
    BackHandler(step != "server") { step = "server"; error = "" }

    fun run(check: String, work: suspend () -> Unit) {
        error = check
        if (error.isNotEmpty() || busy) return
        busy = true
        focus.clearFocus()
        scope.launch {
            try {
                work()
            } catch (e: IOException) {
                error = if (e is ApiError && e.status == 401 && step == "in") "Email or password is wrong." else e.message.orEmpty()
            } finally {
                busy = false
            }
        }
    }
    val address = Address.tidy(server)
    fun connect() = run(if (address == null) "Type your server's address, for example http://my-server:8670." else "") { step = if (model.connect(address!!)) "new" else "in" }
    fun enter() = run(
        when {
            step == "new" && name.isBlank() -> "Type your name."
            email.isBlank() || password.isEmpty() -> "Type your email and password."
            step == "new" && password.length < SHORTEST -> "The password needs at least $SHORTEST characters."
            else -> ""
        },
    ) { model.signIn(address!!, email, password, if (step == "new") name else null) }

    Column(Modifier.fillMaxSize().safeDrawingPadding().verticalScroll(rememberScrollState()).padding(horizontal = 24.dp, vertical = 40.dp), verticalArrangement = Arrangement.spacedBy(14.dp)) {
        Mark(64.dp)
        Column(Modifier.padding(bottom = 10.dp)) {
            Text("Katori", style = Type.title.copy(fontSize = Type.hero.fontSize, lineHeight = Type.hero.lineHeight))
            Text("Snap the plate, see what's left.", style = Type.body, color = Skin.quiet)
        }
        Text(when (step) { "server" -> "Your server"; "new" -> "Make your account"; else -> "Sign in" }, style = Type.heading, modifier = Modifier.semantics { heading() })
        if (step == "server") {
            Field(server, { server = it; error = "" }, "Address", hint = "http://my-server:8670", keyboard = KeyboardType.Uri, action = ImeAction.Go, onDone = ::connect)
        } else {
            if (step == "new") Field(name, { name = it }, "Name", action = ImeAction.Next)
            Field(email, { email = it }, "Email", keyboard = KeyboardType.Email, action = ImeAction.Next)
            Field(password, { password = it }, "Password", password = true, action = ImeAction.Go, onDone = ::enter)
            if (step == "new") Hint("At least $SHORTEST characters")
        }
        if (address != null && Address.isExposed(address)) Text(
            "This address isn't on a private network, and it doesn't use HTTPS. Others on the way could read your password, meals and photos.", style = Type.body, color = Skin.warn,
        )
        if (error.isNotEmpty()) Text(error, style = Type.body, color = Skin.bad)
        if (step == "server") Btn(if (busy) "Connecting…" else "Connect", ::connect, Modifier.fillMaxWidth(), Look.Primary, enabled = !busy)
        else {
            Btn(if (busy) "One moment…" else if (step == "new") "Make account" else "Sign in", ::enter, Modifier.fillMaxWidth(), Look.Primary, enabled = !busy)
            Btn("Another server", { step = "server"; error = "" }, Modifier.fillMaxWidth(), Look.Quiet, enabled = !busy)
            Hint(address.orEmpty())
        }
    }
}
