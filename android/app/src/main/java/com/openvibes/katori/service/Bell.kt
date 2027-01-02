package com.openvibes.katori.service

import android.app.AlarmManager
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import com.openvibes.katori.KatoriApp
import com.openvibes.katori.logic.Notices
import com.openvibes.katori.logic.Notices.Kind
import com.openvibes.katori.logic.Times
import java.time.ZonedDateTime

/** The two reminders, set by the phone itself so they come without a network. A few minutes late is fine, so no exact alarms. */
class Bell(private val app: KatoriApp) {
    private val alarms = app.getSystemService(AlarmManager::class.java)

    private fun here(): ZonedDateTime = app.now().atZone(Times.zone(app.book.base.settings.tz))

    fun set() = Kind.entries.forEach { kind ->
        val intent = pending(app, kind)
        val at = if (app.signedIn && wanted(kind)) Notices.next(kind, app.book.base.settings.nudges, here()) else null
        if (at == null) alarms.cancel(intent) else alarms.setAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, at.toInstant().toEpochMilli(), intent)
    }

    /** The day's sum is for whoever sees the diary; "No lunch yet" only for whoever can log one. */
    private fun wanted(kind: Kind) = app.store.user.value.may(if (kind == Kind.Lunch) "log" else "see")

    /** Whether to say it now: it is on, it is about that time, and it wasn't said today. */
    fun ring(kind: Kind) {
        val now = here()
        val book = app.book
        if (!wanted(kind) || !Notices.fresh(kind, book.base.settings.nudges, now)) return
        val today = now.toLocalDate()
        val notice = if (kind == Kind.Lunch) Notices.lunch(book.view.value, today) else Notices.evening(book.base, book.ops, today)
        if (notice != null && app.notifier.allowed() && book.nudge(kind.name, today.toString())) app.notifier.reminder(kind, notice)
    }

    companion object {
        const val ACTION = "com.openvibes.katori.REMIND"

        private fun pending(context: Context, kind: Kind): PendingIntent = PendingIntent.getBroadcast(
            context, kind.ordinal, Intent(context, RemindReceiver::class.java).setAction(ACTION).putExtra(RemindReceiver.KIND, kind.name),
            PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE,
        )
    }
}
