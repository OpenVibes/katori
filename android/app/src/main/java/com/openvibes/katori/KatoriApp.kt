package com.openvibes.katori

import android.app.Application
import androidx.glance.appwidget.updateAll
import androidx.lifecycle.DefaultLifecycleObserver
import androidx.lifecycle.LifecycleOwner
import androidx.lifecycle.ProcessLifecycleOwner
import com.openvibes.katori.data.Album
import com.openvibes.katori.data.Api
import com.openvibes.katori.data.ApiError
import com.openvibes.katori.data.Book
import com.openvibes.katori.data.KeystoreVault
import com.openvibes.katori.data.Op
import com.openvibes.katori.data.Pictures
import com.openvibes.katori.data.Store
import com.openvibes.katori.data.Sync
import com.openvibes.katori.data.Vault
import com.openvibes.katori.logic.Notices
import com.openvibes.katori.service.Bell
import com.openvibes.katori.service.LiveService
import com.openvibes.katori.service.Notifier
import com.openvibes.katori.service.SyncWorker
import com.openvibes.katori.widget.LeftWidget
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.NonCancellable
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.coroutineScope
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import java.io.File
import java.io.IOException
import java.time.Instant

open class KatoriApp : Application(), DefaultLifecycleObserver {
    /** Work that must finish even when the screen that asked for it is gone. */
    val appScope = CoroutineScope(SupervisorJob() + Dispatchers.Main.immediate)
    lateinit var store: Store
        private set
    lateinit var book: Book
        private set
    lateinit var album: Album
        private set
    lateinit var notifier: Notifier
        private set
    lateinit var bell: Bell
        private set
    private lateinit var sync: Sync
    private var fetching: Job? = null

    /** Whether the last try reached the server. */
    val reachable = MutableStateFlow(true)

    /** The app is on the screen; [looking] is the meal that is open there, or 0 for the list of today. */
    var visible = false
        private set
    var looking: Long? = null

    // Replaced in tests.
    protected open fun vault(): Vault = KeystoreVault()
    open fun now(): Instant = Instant.now()
    open fun api(): Api? = store.api()
    /** A server that is being signed in to. */
    open fun guest(server: String, token: String? = null): Api = Api(server, token)
    open val signedIn: Boolean get() = store.signedIn

    override fun onCreate() {
        super<Application>.onCreate()
        val began = System.currentTimeMillis()
        store = Store(this, vault())
        book = Book(File(filesDir, "diary"), ::now)
        album = Album(this)
        notifier = Notifier(this).apply { createChannels() }
        bell = Bell(this)
        sync = Sync(book, ::api, Pictures::shrink, { changed() }) { store.user.value.may("log") }
        book.open(store.owner)
        val left = book.release()          // Android ended the app while a photo was on the sheet: it goes out as it is
        ProcessLifecycleOwner.get().lifecycle.addObserver(this)
        if (!signedIn) return
        appScope.launch(Dispatchers.IO) {
            book.load()
            val found = book.rescue(began)
            startWatching()
            if (left || found || book.waiting > 0) SyncWorker.soon(this@KatoriApp)
        }
    }

    override fun onStart(owner: LifecycleOwner) {
        visible = true
    }

    /** The phone goes back in the pocket: what is on the sheet goes out without another tap. */
    override fun onStop(owner: LifecycleOwner) {
        visible = false
        // Something may still be looked at: from here on the worker waits for the numbers.
        if (book.release()) send() else if (signedIn && book.watched.isNotEmpty()) SyncWorker.soon(this, again = true)
    }

    fun startWatching() {
        SyncWorker.schedule(this)
        LiveService.sync(this, store.stayConnected && store.user.value.may("see"))
        bell.set()
    }

    /** Sends and fetches. The phone's copy keeps working whatever happens here. */
    suspend fun syncNow() {
        try {
            withContext(Dispatchers.IO) {
                hear()
                if (store.user.value.may("see")) sync.run()
            }
            if (store.expired) store.expired = false
            reachable.value = true
        } catch (e: ApiError) {
            reachable.value = !e.offline
            if (e.signedOut) store.expired = true
            // Something was switched off a moment ago.
            if (e.status == 403) runCatching { hear() }
            throw e
        }
    }

    /** Asks what this account may use now. A server that can't say changes nothing. */
    private suspend fun hear() {
        val api = api() ?: return
        val user = try {
            api.me().user
        } catch (e: ApiError) {
            if (e.offline || e.signedOut) throw e
            return
        } ?: return
        if (!store.signedIn || user == store.user.value) return
        val before = store.user.value
        store.saveUser(user)
        if (listOf("see", "log").all { before.may(it) == user.may(it) }) return
        // What was switched off goes quiet; what came back starts again.
        if (!user.may("see")) notifier.cancelAll() else if (!user.may("log")) notifier.cancelRefused()
        LiveService.sync(this, store.stayConnected && user.may("see"))
        bell.set()
        LeftWidget().updateAll(this)
    }

    /** Something made on the phone: saved first, on the screen and in the widget at once, on the server when it can be reached. */
    fun make(op: Op) {
        book.add(op)
        if (!op.held) send()
    }

    /** Sends now, and leaves it to the system as well, in case Android ends the app on the way. */
    fun send() {
        SyncWorker.soon(this, again = true)
        appScope.launch { LeftWidget().updateAll(this@KatoriApp) }
        appScope.launch {
            try {
                syncNow()
            } catch (_: IOException) {
                // The worker goes on trying.
            }
        }
    }

    private suspend fun changed() {
        val (news, rest) = Notices.news(book.watched, book.base)
        news.forEach { m ->
            if (!(visible && (looking == m.id || looking == 0L))) Notices.meal(m, book.base.day(m.day))?.let { notifier.meal(m, it) }
        }
        book.watch(rest)
        notifier.settle(book.base)
        if (store.user.value.may("log") && book.ops.any { it.refused != null && !it.cancelled } && !visible) notifier.refused(book.ops.count { it.refused != null && it.kind == Op.MEAL })
        bell.set()
        LeftWidget().updateAll(this)
        if (fetching?.isActive != true) fetching = appScope.launch { album.fetch(book.base) }
    }

    /** Reads the live stream and syncs after every change, for as long as the caller lives. */
    suspend fun follow() {
        var wait = 2_000L
        while (true) {
            val api = api() ?: return
            // No stream for an account that may not see the diary; only a look now and then whether it may again.
            if (!store.user.value.may("see")) {
                runCatching { syncNow() }
                if (!store.user.value.may("see")) delay(20_000L)
                continue
            }
            try {
                coroutineScope {
                    var job: Job? = null
                    api.events { type ->
                        wait = 2_000L
                        job?.cancel()
                        job = launch {
                            delay(if (type == "hello") 0 else 250)          // several changes at once are one sync
                            withContext(NonCancellable) { runCatching { syncNow() } }
                        }
                    }
                }
            } catch (e: ApiError) {
                if (e.signedOut) {
                    store.expired = true
                    return
                }
            } catch (_: IOException) {
            }
            // A stream that broke says little: networks change under it all the time. A real request decides if this is offline.
            runCatching { syncNow() }
            delay(wait)
            wait = (wait * 2).coerceAtMost(60_000L)
        }
    }

    /** Signing out: nothing rings, nothing stays in the shade, and the copy is deleted. What still waits stays for the next sign-in here. */
    suspend fun forget() {
        SyncWorker.cancel(this)
        LiveService.sync(this, false)
        store.clearSession()
        withContext(Dispatchers.IO) { book.close() }
        album.forget()
        bell.set()
        notifier.cancelAll()
        LeftWidget().updateAll(this)
    }
}
