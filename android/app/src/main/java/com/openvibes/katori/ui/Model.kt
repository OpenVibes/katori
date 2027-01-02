package com.openvibes.katori.ui

import android.app.Application
import android.net.Uri
import android.os.Build
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateListOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.SavedStateHandle
import androidx.lifecycle.viewModelScope
import com.openvibes.katori.KatoriApp
import com.openvibes.katori.data.Api
import com.openvibes.katori.data.ApiError
import com.openvibes.katori.data.AuthState
import com.openvibes.katori.data.KatoriJson
import com.openvibes.katori.data.Meal
import com.openvibes.katori.data.Op
import com.openvibes.katori.data.Pictures
import com.openvibes.katori.data.Range
import com.openvibes.katori.data.Session
import com.openvibes.katori.data.Sso
import com.openvibes.katori.logic.Plates
import com.openvibes.katori.logic.Times
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import kotlinx.serialization.json.put
import java.io.File
import java.io.IOException
import java.time.Instant
import java.time.LocalDate
import java.time.LocalDateTime
import java.time.ZoneId

enum class Tab(val label: String) { Today("Today"), Week("Week"), Camera("Camera"), Foods("Foods"), You("You") }

/** A page on top of a tab. */
sealed interface Page {
    data class OfMeal(val id: Long, val typing: Boolean = false) : Page
    data class OfFood(val id: String) : Page
    data object Scan : Page
    data object Waiting : Page
    data object Profile : Page
    data object Settings : Page
    data object Changes : Page
    data object Trash : Page
}

class Said(val text: String, val actions: List<Pair<String, () -> Unit>> = emptyList())

class Model(application: Application, private val saved: SavedStateHandle) : AndroidViewModel(application) {
    val app = application as KatoriApp
    val book = app.book.view

    var signedIn by mutableStateOf(app.signedIn)
        private set
    var expired by mutableStateOf(app.store.expired)
        private set
    var tab by mutableStateOf(Tab.Camera)
    val pages = mutableStateListOf<Page>()
    var day by mutableStateOf<LocalDate?>(null)          // Today's page on another day; null follows the date
    var typing by mutableStateOf(saved.get<Boolean>("typing") == true)
        private set
    var canNotify by mutableStateOf(true)
        private set
    /** Whether to explain, once, why notifications are useful: right after the first photo. */
    var offerNotify by mutableStateOf(false)
    /** "Later" on "About you", before the settings have come back from the server. */
    var aboutDone by mutableStateOf(false)
    val said = mutableStateListOf<Said>()
    val corrections = Corrections(this)
    /** A file used instead of the camera (debug builds only). */
    var stand by mutableStateOf<File?>(null)
    private var again by mutableStateOf(false)
    private var left: Instant? = null

    /** What this account may use: the screens show only that. */
    var me by mutableStateOf(app.store.user.value)
        private set
    val writes get() = me.may("log")
    /** Where the app starts and where "back" ends: the camera, or Today for somebody who can't log. */
    val first get() = if (writes) Tab.Camera else Tab.Today
    var signingIn by mutableStateOf(false)
        private set
    var signInError by mutableStateOf("")

    init {
        viewModelScope.launch { app.store.user.collect { me = it; fit() } }
    }

    /** Nobody stays where they may not be: without "log" there is no camera, typing or scanning. */
    private fun fit() {
        if (writes) return
        if (typing) type(false)
        offerNotify = false
        pages.removeAll { it == Page.Scan }
        if (tab == Tab.Camera) tab = Tab.Today
    }

    val zone: ZoneId get() = Times.zone(book.value.settings.tz)
    fun now(): LocalDateTime = LocalDateTime.ofInstant(app.now(), zone)
    fun today(): LocalDate = now().toLocalDate()

    /** What was typed so far survives Android ending the app. */
    var typed: String
        get() = saved["typed"] ?: ""
        set(value) { saved["typed"] = value }

    fun type(open: Boolean) {
        typing = open
        saved["typing"] = open
        if (!open) typed = ""
    }

    fun look() {
        canNotify = app.notifier.allowed()
        expired = app.store.expired
        signedIn = app.signedIn && !again
    }

    // ---- coming and going

    fun came() {
        app.book.publish()
        val away = left?.let { java.time.Duration.between(it, app.now()).toMinutes() } ?: 0
        // Back after a while means a new plate, unless something is being typed.
        if (away >= 5 && !typing) home()
        left = null
        look()
    }

    fun went() { left = app.now() }

    fun home() {
        pages.clear()
        day = null
        tab = Tab.Camera
        fit()
    }

    fun open(page: Page) { if (pages.lastOrNull() != page) pages += page }
    fun back() { if (pages.isNotEmpty()) pages.removeAt(pages.lastIndex) else home() }

    /** Where a notification, the widget, a shortcut or a test wants to go. */
    fun go(where: String) {
        pages.clear()
        type(false)
        day = null
        when {
            where == "camera" -> tab = Tab.Camera
            where == "today" -> tab = Tab.Today
            where == "week" -> tab = Tab.Week
            where == "foods" -> tab = Tab.Foods
            where == "you" -> tab = Tab.You
            where == "type" -> { tab = Tab.Camera; type(true) }
            where == "scan" -> { tab = Tab.Camera; open(Page.Scan) }
            where == "waiting" -> { tab = Tab.Camera; open(Page.Waiting) }
            where == "settings" -> { tab = Tab.You; open(Page.Settings) }
            where == "profile" -> { tab = Tab.You; open(Page.Profile) }
            where.startsWith("food:") -> { tab = Tab.Foods; open(Page.OfFood(where.removePrefix("food:"))) }
            where.startsWith("meal:") -> {
                tab = Tab.Today
                where.removePrefix("meal:").toLongOrNull()?.let { open(Page.OfMeal(it)) }
            }
        }
        fit()
    }

    /** Runs while the app is on the screen. */
    suspend fun watch() {
        while (true) {
            if (app.signedIn && !app.store.expired) app.follow()
            look()
            delay(if (expired) 60_000 else 1_000)
        }
    }

    suspend fun refresh() {
        try {
            app.syncNow()
        } catch (_: IOException) {
            // `reachable` and `expired` say it on the screen.
        }
        look()
    }

    // ---- signing in

    /** What the server at [address] offers. Throws with the sentence to show. */
    suspend fun connect(address: String): AuthState {
        val api = app.guest(address)
        val health = try {
            api.health()
        } catch (e: ApiError) {
            throw Say(if (e.offline) "Nothing answers at this address. Is Tailscale on?" else "Something answers there, but it isn't Katori.")
        }
        if (health.app != "katori") throw Say("Something answers there, but it isn't Katori.")
        return api.authState()
    }

    private val device get() = "${Build.MANUFACTURER} ${Build.MODEL}".trim()

    /** [name] null signs in, else it makes the account. */
    suspend fun signIn(server: String, email: String, password: String, name: String? = null) {
        val api = app.guest(server)
        enter(server, if (name == null) api.login(email.trim(), password, device) else api.register(name.trim(), email.trim(), password, device))
    }

    /** Opens the browser; [backFromBrowser] goes on when the person returns. */
    fun single(server: String): Boolean {
        app.store.remember(server, app.store.email)      // also when Android closes the app behind the browser
        return Sso.begin(app, server, device)
    }

    fun backFromBrowser(answer: Sso.Answer?) {
        if (answer == null) {
            signInError = "That sign-in is no longer valid. Try again."
            return
        }
        signInError = ""
        signingIn = true
        viewModelScope.launch {
            try {
                enter(answer.server, app.guest(answer.server).finish(answer.code, answer.verifier, device))
            } catch (e: IOException) {
                signInError = e.message.orEmpty()
            } finally {
                signingIn = false
            }
        }
    }

    /** Where every way of signing in ends. */
    private suspend fun enter(server: String, session: Session) {
        // Whose diary it is comes first; only then is anything shown or sent.
        val owner = app.guest(server, session.token).me().let { "${it.instance}-${it.user?.id ?: session.user.id}" }
        app.store.saveSession(server, session, owner)
        withContext(Dispatchers.IO) { app.book.open(owner); app.book.load() }
        app.album.forget()
        app.syncNow()
        app.startWatching()
        again = false
        home()
        look()
    }

    /** The sign-in screen again; the copy and what waits stay. */
    fun signInAgain() {
        again = true
        look()
    }

    fun signOut(everywhere: Boolean = false) {
        val api = app.api()
        viewModelScope.launch {
            if (everywhere) try {
                api?.logoutAll()
            } catch (e: IOException) {
                return@launch say(e.message.orEmpty())
            }
            app.forget()
            home()
            look()
            if (!everywhere) runCatching { api?.logout() }          // else the session ends by itself after a month
        }
    }

    // ---- making things

    /** A photo is in the outbox folder: from now on it is a meal, whatever happens to the app. */
    fun plate(id: String, at: Instant) = app.make(Plates.photo(id, at, zone, held = true))

    /** Pictures from the gallery or another app, one after the other on the sheet. */
    fun bring(all: List<Uri>) {
        if (!app.signedIn) return say("Sign in first, then share the photo again.")
        if (!writes) return say("Writing in the diary isn't switched on for your account.")
        tab = Tab.Camera
        pages.clear()
        app.appScope.launch {
            for (uri in all) try {
                val id = Plates.newId()
                val taken = withContext(Dispatchers.IO) { Pictures.take(uri, app.contentResolver, app.book.newPhoto(id), zone) }
                plate(id, Times.photoTime(taken, app.now()))
            } catch (e: IOException) {
                say(e.message ?: "Use a JPEG, PNG or WebP photo.")
            } catch (_: SecurityException) {
                say("That photo can't be opened.")
            }
        }
    }

    fun sendPlate(op: Op) {
        app.book.update(op.id) { it.copy(held = false) }
        app.send()
        told(op)
        if (!app.store.askedNotifications && !canNotify) offerNotify = true
    }

    fun make(op: Op) {
        app.make(op)
        told(op)
    }

    private fun told(op: Op) {
        val online = app.reachable.value && !expired
        val text = when {
            op.kind == Op.WATER -> "Added ${op.title}."
            !online -> "Saved. It goes out when your server is reachable."
            op.photo != null -> "Sent. Looking at your photo…"
            op.kind == Op.MEAL -> "Added: ${op.title}"
            else -> "Saved ${op.title}."
        }
        say(text, "Undo" to { take(op.id) })
    }

    /** Takes back something made here, whether it has arrived or not. */
    fun take(id: String) {
        val number = app.book.find(id)
        if (number != null) {
            if (!app.book.cancel(id)) app.send()
            return
        }
        // It arrived and is in the server's copy already.
        val b = app.book.base
        val meal = b.days.firstNotNullOfOrNull { d -> d.meals.firstOrNull { it.clientId == id } }
        val drink = b.days.firstNotNullOfOrNull { d -> d.water.entries.firstOrNull { it.clientId == id } }
        when {
            meal != null -> direct { it.remove(Op.MEAL, meal.id) }
            drink != null -> direct { it.remove(Op.WATER, drink.id) }
            else -> direct { api -> // a weight: only the server's list knows its number
                val today = today()
                val range = KatoriJson.decodeFromString<Range>(api.range(today.minusDays(7).toString(), today.toString()))
                range.weights.firstOrNull { it.clientId == id }?.let { api.remove(Op.WEIGHT, it.id) }
            }
        }
    }

    // ---- what needs the server

    /** A correction, a setting or an undo. Says the server's sentence when it doesn't work. */
    fun direct(work: suspend (Api) -> Unit) {
        val api = app.api() ?: return
        viewModelScope.launch {
            try {
                work(api)
                refresh()
            } catch (e: CancellationException) {
                throw e
            } catch (e: IOException) {
                failed(e)
            }
        }
    }

    fun failed(e: IOException) {
        if (e is ApiError && e.signedOut) { app.store.expired = true; look() }
        if (e is ApiError && e.offline) app.reachable.value = false
        say(e.message.orEmpty())
        // Something was switched off: look what is left, so the screens match.
        if (e is ApiError && e.status == 403) viewModelScope.launch { refresh() }
    }

    fun undo(change: Long?): List<Pair<String, () -> Unit>> = if (change == null) emptyList() else listOf("Undo" to { direct { it.undo(change) } })

    /** The server's answer to a change of a meal, with a way back. */
    fun changed(meal: Meal, text: String, change: Long?) {
        app.book.put(meal)
        say(text, *undo(change).toTypedArray())
    }

    fun confirm(m: Meal) = direct { api ->
        val done = api.setMeal(m.id) { put("confirmed", true) }
        app.notifier.cancel(m.id)
        changed(done.value, "Confirmed.", done.change)
    }

    fun analyse(m: Meal, path: String? = null) = direct { api ->
        val done = api.analyse(m.id, path)
        app.book.watch(app.book.watched + m.id)
        changed(done.value, "Looking again…", done.change)
    }

    fun deleteMeal(m: Meal) = direct { api ->
        val done = api.deleteMeal(m.id)
        app.notifier.cancel(m.id)
        say("Deleted. It stays in the trash for 30 days.", *undo(done.change).toTypedArray())
    }

    /** The same foods again, today and now. Works offline too. */
    fun repeat(m: Meal) = make(Plates.copy(m.id, m.title, app.now(), zone, Times.slot(now().toLocalTime())))

    fun say(text: String, vararg actions: Pair<String, () -> Unit>) {
        said.clear()
        if (text.isNotEmpty()) said += Said(text, actions.toList())
    }

}
