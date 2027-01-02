package com.openvibes.katori.service

import android.content.Context
import android.os.Build
import androidx.work.BackoffPolicy
import androidx.work.Constraints
import androidx.work.CoroutineWorker
import androidx.work.ExistingPeriodicWorkPolicy
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.OutOfQuotaPolicy
import androidx.work.PeriodicWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.WorkerParameters
import com.openvibes.katori.KatoriApp
import com.openvibes.katori.data.ApiError
import com.openvibes.katori.logic.Notices
import java.io.IOException
import java.time.Instant
import java.util.concurrent.TimeUnit

/** The look every 15 minutes, and the one that waits for a connection after something was made without one. */
class SyncWorker(context: Context, params: WorkerParameters) : CoroutineWorker(context, params) {
    override suspend fun doWork(): Result {
        val app = applicationContext as KatoriApp
        if (!app.signedIn) return Result.success()
        val soon = tags.contains(SOON)
        return try {
            app.syncNow()
            if (soon && app.store.user.value.may("see")) wait(app)
            // The server may have been unwell with one of them.
            if (soon && app.book.waiting > 0 && app.store.user.value.may("log")) Result.retry() else Result.success()
        } catch (e: IOException) {
            // The server may be out of reach although there is a network (Tailscale is off): keep trying.
            val refused = (e as? ApiError)?.status.let { it == 401 || it == 403 }
            if (soon && !refused && app.book.waiting > 0) Result.retry() else Result.success()
        }
    }

    /** With the app closed: waits for the numbers of what was just sent, at most 9 minutes. After that the 15-minute look finds them. */
    private suspend fun wait(app: KatoriApp) {
        val began = Instant.now()
        while (!isStopped && !app.visible && Notices.worthWaiting(began, Instant.now())) {
            val meal = app.book.watched.minOrNull() ?: return
            val got = try {
                app.api()?.meal(meal, wait = 50) ?: return
            } catch (e: ApiError) {
                if (e.status != 404) throw e
                app.book.watch(app.book.watched - meal)
                continue
            }
            if (!got.analysing) app.syncNow()
        }
    }

    companion object {
        private const val EVERY = "katori-sync"
        private const val SOON = "katori-send"
        private val network = Constraints.Builder().setRequiredNetworkType(NetworkType.CONNECTED).build()

        fun schedule(context: Context) {
            val request = PeriodicWorkRequestBuilder<SyncWorker>(15, TimeUnit.MINUTES).setConstraints(network).build()
            WorkManager.getInstance(context).enqueueUniquePeriodicWork(EVERY, ExistingPeriodicWorkPolicy.KEEP, request)
        }

        /** 30 s after a failed try, then twice as long each time. [again] starts that over, because the person did something. */
        fun soon(context: Context, again: Boolean = false) {
            val request = OneTimeWorkRequestBuilder<SyncWorker>().addTag(SOON).setConstraints(network)
                .setBackoffCriteria(BackoffPolicy.EXPONENTIAL, 30, TimeUnit.SECONDS)
                .apply { if (Build.VERSION.SDK_INT >= 31) setExpedited(OutOfQuotaPolicy.RUN_AS_NON_EXPEDITED_WORK_REQUEST) }
                .build()
            WorkManager.getInstance(context).enqueueUniqueWork(SOON, if (again) ExistingWorkPolicy.REPLACE else ExistingWorkPolicy.KEEP, request)
        }

        fun cancel(context: Context) {
            WorkManager.getInstance(context).cancelUniqueWork(EVERY)
            WorkManager.getInstance(context).cancelUniqueWork(SOON)
        }
    }
}
