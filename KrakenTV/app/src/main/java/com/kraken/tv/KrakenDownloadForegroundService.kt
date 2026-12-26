package com.kraken.tv

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.app.Service
import android.content.Context
import android.content.Intent
import android.content.pm.ServiceInfo
import android.os.Build
import android.os.IBinder
import android.os.PowerManager

class KrakenDownloadForegroundService : Service() {
    companion object {
        const val CHANNEL_ID = "kraken_downloads"
        const val NOTIF_ID = 7702
        const val DONE_NOTIF_ID = 7703
        const val ACTION_START = "com.kraken.tv.DL_START"
        const val ACTION_CANCEL = "com.kraken.tv.DL_CANCEL"
    }

    private var wakeLock: PowerManager.WakeLock? = null
    private var lastNotifAt = 0L

    override fun onCreate() {
        super.onCreate()
        ensureChannel()
        val pm = getSystemService(Context.POWER_SERVICE) as? PowerManager
        wakeLock = pm?.newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "Kraken::OfflineDownloads")?.apply {
            setReferenceCounted(false)
        }
    }

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        if (intent?.action == ACTION_CANCEL) {
            KrakenDownloadQueue.cancel(this, "*")
            return START_NOT_STICKY
        }

        postForeground(buildNotification("Preparando descarga...", "", 0, 0, true))
        try {
            wakeLock?.acquire(6 * 60 * 60 * 1000L)
        } catch (_: Exception) {
        }

        KrakenDownloadQueue.notificationListener = { snap ->
            val now = System.currentTimeMillis()
            if (snap.total == 0 || now - lastNotifAt > 700L) {
                lastNotifAt = now
                if (snap.total > 0) {
                    val title = if (snap.queued > 1) "Descargando ${snap.label} (+${snap.queued - 1} en cola)" else "Descargando ${snap.label}"
                    val text = "${snap.done}/${snap.total}" + if (snap.current.isNotBlank()) " · ${snap.current}" else ""
                    notify(buildNotification(title, text, snap.done, snap.total, false))
                }
            }
        }
        KrakenDownloadQueue.idleListener = {
            finishAndNotify()
        }
        KrakenDownloadQueue.resumePending(this)
        if (!KrakenDownloadQueue.hasActive()) {
            finishAndNotify()
        }
        return START_STICKY
    }

    private fun finishAndNotify() {
        releaseWakeLock()
        val summary = KrakenDownloadQueue.lastSummary
        KrakenDownloadQueue.notificationListener = null
        KrakenDownloadQueue.idleListener = null
        runCatching { stopForeground(STOP_FOREGROUND_REMOVE) }
        if (summary.isNotBlank()) {
            val nm = getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager
            nm.notify(DONE_NOTIF_ID, buildDoneNotification(summary))
        }
        stopSelf()
    }

    private fun postForeground(n: Notification) {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
            startForeground(NOTIF_ID, n, ServiceInfo.FOREGROUND_SERVICE_TYPE_DATA_SYNC)
        } else {
            startForeground(NOTIF_ID, n)
        }
    }

    private fun notify(n: Notification) {
        val nm = getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager
        nm.notify(NOTIF_ID, n)
    }

    private fun builder(): Notification.Builder {
        return if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            Notification.Builder(this, CHANNEL_ID)
        } else {
            @Suppress("DEPRECATION")
            Notification.Builder(this)
        }
    }

    private fun openAppIntent(): PendingIntent = PendingIntent.getActivity(
        this, 0,
        Intent(this, MainActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP),
        PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT
    )

    private fun buildNotification(title: String, text: String, done: Int, total: Int, indeterminate: Boolean): Notification {
        val cancelIntent = PendingIntent.getService(
            this, 1,
            Intent(this, KrakenDownloadForegroundService::class.java).setAction(ACTION_CANCEL),
            PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT
        )
        return builder()
            .setSmallIcon(android.R.drawable.stat_sys_download)
            .setContentTitle(title)
            .setContentText(text)
            .setContentIntent(openAppIntent())
            .setOngoing(true)
            .setOnlyAlertOnce(true)
            .setProgress(total, done, indeterminate || total <= 0)
            .addAction(Notification.Action.Builder(android.R.drawable.ic_menu_close_clear_cancel, "Cancelar", cancelIntent).build())
            .build()
    }

    private fun buildDoneNotification(summary: String): Notification {
        return builder()
            .setSmallIcon(android.R.drawable.stat_sys_download_done)
            .setContentTitle("Descarga Offline terminada")
            .setContentText(summary)
            .setContentIntent(openAppIntent())
            .setAutoCancel(true)
            .build()
    }

    private fun ensureChannel() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            val nm = getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager
            if (nm.getNotificationChannel(CHANNEL_ID) == null) {
                val ch = NotificationChannel(CHANNEL_ID, "Descargas Offline", NotificationManager.IMPORTANCE_LOW)
                ch.setSound(null, null)
                nm.createNotificationChannel(ch)
            }
        }
    }

    private fun releaseWakeLock() {
        try {
            if (wakeLock?.isHeld == true) wakeLock?.release()
        } catch (_: Exception) {
        }
    }

    override fun onDestroy() {
        releaseWakeLock()
        super.onDestroy()
    }

    override fun onBind(intent: Intent?): IBinder? = null
}
