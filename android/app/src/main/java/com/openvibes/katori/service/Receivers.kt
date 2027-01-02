package com.openvibes.katori.service

import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import com.openvibes.katori.KatoriApp
import com.openvibes.katori.data.Op
import com.openvibes.katori.logic.Notices.Kind
import com.openvibes.katori.logic.Times
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import kotlinx.coroutines.withTimeoutOrNull
import kotlinx.serialization.json.JsonObject
import java.io.IOException
import java.util.UUID

/** It is time for a reminder. A quick look at the server first, so a lunch logged on the computer isn't asked for. */
class RemindReceiver : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent) {
        val app = context.applicationContext as KatoriApp
        val kind = Kind.entries.firstOrNull { it.name == intent.getStringExtra(KIND) } ?: return
        if (!app.signedIn) return
        val pending = goAsync()
        app.appScope.launch {
            try {
                withContext(Dispatchers.IO) { app.book.load() }
                withTimeoutOrNull(6_000) { app.syncNow() }
            } catch (_: IOException) {
                // Then with what the phone knows.
            }
            app.book.publish()
            app.bell.ring(kind)
            app.bell.set()
            pending.finish()
        }
    }

    companion object {
        const val KIND = "kind"
    }
}

/** "Looks right" on a meal's notification: kept in the outbox, so it also counts without a network. */
class ConfirmReceiver : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent) {
        val app = context.applicationContext as KatoriApp
        val meal = intent.getLongExtra(MEAL, 0)
        if (meal == 0L || !app.signedIn) return
        app.notifier.cancel(meal)
        if (!app.store.user.value.may("log")) return
        val pending = goAsync()
        app.make(confirm(app, meal, intent.getStringExtra(SEEN).orEmpty()))
        app.appScope.launch {
            withTimeoutOrNull(8_000) { runCatching { app.syncNow() } }
            pending.finish()
        }
    }

    companion object {
        const val MEAL = "meal"
        const val SEEN = "seen"

        fun confirm(app: KatoriApp, meal: Long, seen: String) =
            Op(UUID.randomUUID().toString(), Op.CONFIRM, JsonObject(emptyMap()), Times.stamp(app.now()), meal = meal, seen = seen)
    }
}

/** Android forgets every alarm in a restart or an update, and a new clock or time zone may move them. */
class WakeReceiver : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent) {
        if (intent.action !in wanted) return
        val app = context.applicationContext as KatoriApp
        if (!app.signedIn) return
        app.book.load()
        app.startWatching()
    }

    private companion object {
        val wanted = setOf(Intent.ACTION_BOOT_COMPLETED, Intent.ACTION_MY_PACKAGE_REPLACED, Intent.ACTION_TIME_CHANGED, Intent.ACTION_TIMEZONE_CHANGED)
    }
}
