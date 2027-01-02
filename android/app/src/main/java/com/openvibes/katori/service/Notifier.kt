package com.openvibes.katori.service

import android.Manifest
import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.Intent
import android.content.pm.PackageManager
import android.net.Uri
import android.os.Build
import androidx.core.app.NotificationCompat
import androidx.core.app.NotificationManagerCompat
import androidx.core.content.ContextCompat
import com.openvibes.katori.KatoriApp
import com.openvibes.katori.MainActivity
import com.openvibes.katori.R
import com.openvibes.katori.data.Bundle
import com.openvibes.katori.data.Meal
import com.openvibes.katori.logic.Notices

class Notifier(private val app: KatoriApp) {
    private val manager = NotificationManagerCompat.from(app)
    private val system = app.getSystemService(NotificationManager::class.java)

    fun createChannels() {
        fun channel(id: String, name: String, about: String, importance: Int) =
            system.createNotificationChannel(NotificationChannel(id, name, importance).apply { description = about; setShowBadge(false) })
        channel(MEALS, "Meals", "The numbers of a meal you sent, without a sound", NotificationManager.IMPORTANCE_LOW)
        channel(REMINDERS, "Reminders", "No lunch yet, and the day in the evening", NotificationManager.IMPORTANCE_DEFAULT)
        channel(STAY, "Stay connected", "Shown while the phone keeps listening", NotificationManager.IMPORTANCE_MIN)
    }

    fun allowed(): Boolean = manager.areNotificationsEnabled() &&
        (Build.VERSION.SDK_INT < 33 || ContextCompat.checkSelfPermission(app, Manifest.permission.POST_NOTIFICATIONS) == PackageManager.PERMISSION_GRANTED)

    private fun build(channel: String, notice: Notices.Notice, where: String) = NotificationCompat.Builder(app, channel)
        .setSmallIcon(R.drawable.ic_notification).setColor(BEET)
        .setContentTitle(notice.title).setContentText(notice.text.substringBefore('\n'))
        .setStyle(if (notice.text.isEmpty()) null else NotificationCompat.BigTextStyle().bigText(notice.text))
        .setVisibility(NotificationCompat.VISIBILITY_PRIVATE)
        .setContentIntent(open(where)).setAutoCancel(true)

    /** One per meal: a new analysis replaces the old line. */
    fun meal(m: Meal, notice: Notices.Notice) {
        val built = build(MEALS, notice, "meal:${m.id}").setSilent(true)
        if (m.estimate && app.store.user.value.may("log")) built.addAction(0, "Looks right", PendingIntent.getBroadcast(
            app, 0, Intent(app, ConfirmReceiver::class.java).putExtra(ConfirmReceiver.MEAL, m.id).putExtra(ConfirmReceiver.SEEN, m.updatedAt)
                .setData(Uri.parse("katori:confirm/${m.id}")), FLAGS,
        ))
        post(tag(m.id), MEAL, built.build())
    }

    fun refused(n: Int) {
        if (n == 0) return
        val notice = Notices.Notice(if (n == 1) "One meal wasn't accepted" else "$n meals weren't accepted", "Tap to see why.")
        post("refused", REFUSED, build(MEALS, notice, "waiting").setSilent(true).setOnlyAlertOnce(true).build())
    }

    fun reminder(kind: Notices.Kind, notice: Notices.Notice) =
        post(kind.name, REMINDER, build(REMINDERS, notice, if (kind == Notices.Kind.Lunch) "camera" else "today").setCategory(NotificationCompat.CATEGORY_REMINDER).build())

    /** Takes away what was confirmed or deleted somewhere else. */
    fun settle(b: Bundle) {
        for (n in system.activeNotifications) {
            val id = n.tag?.removePrefix("meal:")?.toLongOrNull() ?: continue
            if (b.meal(id)?.let { it.status == "confirmed" || it.analysing } != false) manager.cancel(n.tag, n.id)
        }
    }

    fun cancel(meal: Long) = manager.cancel(tag(meal), MEAL)
    fun cancelRefused() = manager.cancel("refused", REFUSED)
    fun cancelAll() = manager.cancelAll()

    fun open(where: String): PendingIntent = PendingIntent.getActivity(app, 0, MainActivity.intent(app, where), FLAGS)

    private fun tag(meal: Long) = "meal:$meal"

    private fun post(tag: String, id: Int, n: Notification) {
        if (!allowed()) return
        try {
            manager.notify(tag, id, n)
        } catch (_: SecurityException) {
            // Notifications were switched off a moment ago.
        }
    }

    companion object {
        const val MEALS = "meals"
        const val REMINDERS = "reminders"
        const val STAY = "stay"
        private const val MEAL = 10
        private const val REFUSED = 11
        private const val REMINDER = 12
        private const val BEET = 0xFFE8588A.toInt()
        private const val FLAGS = PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
    }
}
