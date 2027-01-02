package com.openvibes.katori.ui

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
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import com.openvibes.katori.data.AuthState
import com.openvibes.katori.logic.Address
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import java.io.IOException

private const val SHORTEST = 10          // the server's rule, said the same everywhere
private const val NO_ADDRESS = "Type your server's address, for example http://my-server:8670."

/** The server, then single sign-on, or an email and password: an account that is there, or a new one. */
@Composable
fun SignIn(model: Model) {
    val store = model.app.store
    var server by rememberSaveable { mutableStateOf(store.server) }
    var making by rememberSaveable { mutableStateOf(false) }
    var name by rememberSaveable { mutableStateOf("") }
    var email by rememberSaveable { mutableStateOf(store.email) }
    var password by remember { mutableStateOf("") }
    var shown by remember { mutableStateOf(false) }
    var busy by remember { mutableStateOf(false) }
    var offers by remember { mutableStateOf<AuthState?>(null) }      // null: not known yet
    val scope = rememberCoroutineScope()
    val focus = LocalFocusManager.current
    val address = Address.tidy(server)
    val working = busy || model.signingIn

    // Once the address stands still, ask what the server there offers.
    LaunchedEffect(address) {
        offers = null
        if (address == null) return@LaunchedEffect
        delay(700)
        try {
            offers = model.connect(address).also { if (it.needsOwner) making = true }
        } catch (_: IOException) {
            // Said when a button is pressed.
        }
    }

    fun run(check: String, work: suspend (String) -> Unit) {
        model.signInError = if (address == null) NO_ADDRESS else check
        if (model.signInError.isNotEmpty() || working) return
        busy = true
        focus.clearFocus()
        scope.launch {
            try {
                offers = model.connect(address!!)
                work(address)
            } catch (e: IOException) {
                model.signInError = e.message.orEmpty()
            } finally {
                busy = false
            }
        }
    }
    fun single() = run("") { to ->
        if (offers?.sso == null) model.signInError = "This server has no single sign-on."
        else if (!model.single(to)) model.signInError = "This phone has no browser to sign in with."
    }
    fun enter() = run(
        when {
            making && name.isBlank() -> "Type your name."
            email.isBlank() || password.isEmpty() -> "Type your email and password."
            making && password.length < SHORTEST -> "The password needs at least $SHORTEST characters."
            else -> ""
        },
    ) { model.signIn(it, email, password, if (making) name else null) }
    fun change() { model.signInError = "" }

    Column(Modifier.fillMaxSize().safeDrawingPadding().verticalScroll(rememberScrollState()).padding(horizontal = 24.dp, vertical = 40.dp), verticalArrangement = Arrangement.spacedBy(14.dp)) {
        Mark(64.dp)
        Column(Modifier.padding(bottom = 10.dp)) {
            Text("Katori", style = Type.title.copy(fontSize = Type.hero.fontSize, lineHeight = Type.hero.lineHeight))
            Text("Snap the plate, see what's left.", style = Type.body, color = Skin.quiet)
        }
        Text("Your server", style = Type.heading, modifier = Modifier.semantics { heading() })
        Field(server, { server = it; change() }, "Address", hint = "http://my-server:8670", keyboard = KeyboardType.Uri, action = ImeAction.Next)
        if (address != null && Address.isExposed(address)) Text(
            "This address isn't on a private network, and it doesn't use HTTPS. Others on the way could read your password, meals and photos.", style = Type.body, color = Skin.warn,
        )
        val known = offers
        if (known == null || known.sso != null) Btn(
            if (model.signingIn) "Signing in…" else "Continue with ${known?.sso?.name ?: "single sign-on"}", ::single, Modifier.fillMaxWidth(), enabled = !working, icon = Icons.Key,
        )
        Choice(listOf(false to "Sign in", true to "Create account"), making, enabled = !working) { making = it; change() }
        if (making) Field(name, { name = it; change() }, "Name", action = ImeAction.Next)
        Field(email, { email = it; change() }, "Email", keyboard = KeyboardType.Email, action = ImeAction.Next)
        Field(
            password, { password = it; change() }, "Password", password = true, shown = shown, action = ImeAction.Go, onDone = ::enter,
            trailing = { Btn(if (shown) "Hide" else "Show", { shown = !shown }, look = Look.Quiet, edge = 8.dp) },
        )
        if (making) Hint("At least $SHORTEST characters")
        if (model.signInError.isNotEmpty()) Text(model.signInError, style = Type.body, color = Skin.bad, modifier = Modifier.semantics { liveRegion = LiveRegionMode.Polite })
        Btn(if (busy) "One moment…" else if (making) "Create account" else "Sign in", ::enter, Modifier.fillMaxWidth(), Look.Primary, enabled = !working)
    }
}

/** Signed in, but nothing is switched on: said plainly, with a way to look again. */
@Composable
fun NoAccess(model: Model) {
    var looking by remember { mutableStateOf(false) }
    val scope = rememberCoroutineScope()
    Column(Modifier.fillMaxSize().safeDrawingPadding().verticalScroll(rememberScrollState()).padding(horizontal = 24.dp, vertical = 40.dp), verticalArrangement = Arrangement.spacedBy(14.dp)) {
        Mark(64.dp)
        val waiting = model.me.status == "waiting"
        Text(if (waiting) "Waiting for an admin" else "Nothing is switched on yet", style = Type.title, modifier = Modifier.semantics { heading() })
        Text(
            if (waiting) "Your account is made. An admin of this server has to let you in."
            else "Your account works, but the diary isn't switched on for it. Ask an admin of this server.",
            style = Type.body, color = Skin.quiet,
        )
        StateLine(model)
        Hint(listOf(model.app.store.email, model.app.store.server).joinToString(" · "))
        Btn(if (looking) "Looking…" else "Look again", {
            looking = true
            scope.launch { model.refresh(); looking = false }
        }, Modifier.fillMaxWidth(), Look.Primary, enabled = !looking)
        Btn("Sign out", { model.signOut() }, Modifier.fillMaxWidth())
    }
}
