package com.kraken.tv

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.app.Service
import android.content.Context
import android.content.Intent
import android.content.pm.ServiceInfo
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.media.MediaMetadata
import android.media.session.MediaSession
import android.media.session.PlaybackState
import android.os.Build
import android.os.IBinder
import android.os.PowerManager
import okhttp3.OkHttpClient
import okhttp3.Request
import java.util.concurrent.Executors
import java.util.concurrent.TimeUnit

class KrakenAudioForegroundService : Service() {
    companion object {
        const val CHANNEL_ID = "kraken_audio_playback"
        const val NOTIF_ID = 7701
        const val ACTION_UPDATE = "com.kraken.tv.AUDIO_UPDATE"
        const val ACTION_STOP = "com.kraken.tv.AUDIO_STOP"
        const val ACTION_MEDIA_CMD = "com.kraken.tv.MEDIA_CMD"
        const val EXTRA_CMD = "cmd"
        const val EXTRA_IS_PLAYING = "is_playing"
        const val EXTRA_TITLE = "title"
        const val EXTRA_ARTIST = "artist"
        const val EXTRA_COVER_URL = "cover_url"
        const val EXTRA_REL_PATH = "rel_path"
    }

    private var mediaSession: MediaSession? = null
    private var wakeLock: PowerManager.WakeLock? = null
    private var currentTitle: String = "Kraken Media"
    private var currentArtist: String = ""
    private var isPlaying: Boolean = false
    private val artExecutor = Executors.newSingleThreadExecutor { r ->
        Thread(r, "KrakenNotifArt").apply { isDaemon = true }
    }
    private val artClient = OkHttpClient.Builder()
        .connectTimeout(8, TimeUnit.SECONDS)
        .readTimeout(8, TimeUnit.SECONDS)
        .build()
    @Volatile private var currentCoverKey: String = ""
    @Volatile private var currentArtwork: Bitmap? = null

    override fun onCreate() {
        super.onCreate()
        ensureChannel()
        val pm = getSystemService(Context.POWER_SERVICE) as? PowerManager
        wakeLock = pm?.newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "Kraken::AudioPlayback")?.apply {
            setReferenceCounted(false)
        }
        mediaSession = MediaSession(this, "KrakenAudioSession").apply {
            setCallback(object : MediaSession.Callback() {
                override fun onPlay() = dispatchCmd("play")
                override fun onPause() = dispatchCmd("pause")
                override fun onSkipToNext() = dispatchCmd("next")
                override fun onSkipToPrevious() = dispatchCmd("prev")
                override fun onStop() {
                    dispatchCmd("pause")
                    stopSelf()
                }
            })
            isActive = true
        }
    }

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        when (intent?.action) {
            ACTION_STOP -> {
                releaseWakeLock()
                stopForeground(STOP_FOREGROUND_REMOVE)
                stopSelf()
                return START_NOT_STICKY
            }
            ACTION_MEDIA_CMD -> {
                val cmd = intent.getStringExtra(EXTRA_CMD) ?: return START_STICKY
                dispatchCmd(cmd)
                return START_STICKY
            }
            ACTION_UPDATE -> {
                isPlaying = intent.getBooleanExtra(EXTRA_IS_PLAYING, false)
                currentTitle = intent.getStringExtra(EXTRA_TITLE).orEmpty().ifBlank { "Kraken Media" }
                currentArtist = intent.getStringExtra(EXTRA_ARTIST).orEmpty()
                val coverUrl = intent.getStringExtra(EXTRA_COVER_URL).orEmpty().trim()
                val relPath = intent.getStringExtra(EXTRA_REL_PATH).orEmpty().trim()
                val newKey = "$relPath|$coverUrl"
                if (newKey != currentCoverKey) {
                    currentCoverKey = newKey
                    currentArtwork = null
                    if (newKey != "|") {
                        loadArtworkAsync(newKey, relPath, coverUrl)
                    }
                }
                if (isPlaying) acquireWakeLock() else releaseWakeLock()
                updateMediaSessionState()
                val notif = buildNotification()
                if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
                    startForeground(NOTIF_ID, notif, ServiceInfo.FOREGROUND_SERVICE_TYPE_MEDIA_PLAYBACK)
                } else {
                    startForeground(NOTIF_ID, notif)
                }
            }
        }
        return START_STICKY
    }

    private fun dispatchCmd(cmd: String) {
        sendBroadcast(Intent(ACTION_MEDIA_CMD).setPackage(packageName).putExtra(EXTRA_CMD, cmd))
    }

    private fun updateMediaSessionState() {
        val stateCode = if (isPlaying) PlaybackState.STATE_PLAYING else PlaybackState.STATE_PAUSED
        val actions = PlaybackState.ACTION_PLAY or PlaybackState.ACTION_PAUSE or
            PlaybackState.ACTION_PLAY_PAUSE or PlaybackState.ACTION_SKIP_TO_NEXT or
            PlaybackState.ACTION_SKIP_TO_PREVIOUS or PlaybackState.ACTION_STOP
        mediaSession?.setPlaybackState(
            PlaybackState.Builder()
                .setActions(actions)
                .setState(stateCode, PlaybackState.PLAYBACK_POSITION_UNKNOWN, 1.0f)
                .build()
        )
        val metaBuilder = MediaMetadata.Builder()
            .putString(MediaMetadata.METADATA_KEY_TITLE, currentTitle)
            .putString(MediaMetadata.METADATA_KEY_ARTIST, currentArtist)
        currentArtwork?.let { bmp ->
            metaBuilder.putBitmap(MediaMetadata.METADATA_KEY_ALBUM_ART, bmp)
            metaBuilder.putBitmap(MediaMetadata.METADATA_KEY_DISPLAY_ICON, bmp)
        }
        mediaSession?.setMetadata(metaBuilder.build())
    }

    private fun decodeScaledBitmap(bytes: ByteArray, maxDim: Int): Bitmap? {
        if (bytes.isEmpty()) return null
        return runCatching {
            val bounds = BitmapFactory.Options().apply { inJustDecodeBounds = true }
            BitmapFactory.decodeByteArray(bytes, 0, bytes.size, bounds)
            var sample = 1
            val longest = maxOf(bounds.outWidth, bounds.outHeight)
            while (longest / sample > maxDim * 2) {
                sample *= 2
            }
            val opts = BitmapFactory.Options().apply { inSampleSize = sample }
            BitmapFactory.decodeByteArray(bytes, 0, bytes.size, opts)
        }.getOrNull()
    }

    private fun loadArtworkAsync(expectedKey: String, relPath: String, coverUrl: String) {
        artExecutor.execute {
            if (currentCoverKey != expectedKey) return@execute
            var bmp: Bitmap? = null
            if (relPath.isNotBlank()) {
                val localThumb = KrakenOfflineManager.getLocalThumbFile(this, relPath)
                if (localThumb != null && localThumb.isFile) {
                    bmp = runCatching { decodeScaledBitmap(localThumb.readBytes(), 512) }.getOrNull()
                }
            }
            if (bmp == null && coverUrl.isNotBlank()) {
                val absUrl = when {
                    coverUrl.startsWith("http://", ignoreCase = true) || coverUrl.startsWith("https://", ignoreCase = true) -> coverUrl
                    coverUrl.startsWith("/") -> {
                        val base = SessionStore.server(this).trimEnd('/')
                        if (base.isNotBlank()) "$base$coverUrl" else ""
                    }
                    else -> ""
                }
                if (absUrl.isNotBlank()) {
                    runCatching {
                        val reqBuilder = Request.Builder().url(absUrl)
                        val token = SessionStore.token(this).orEmpty()
                        if (token.isNotBlank()) {
                            reqBuilder.header("Authorization", "Bearer $token")
                            reqBuilder.header("X-Auth-Token", token)
                        }
                        artClient.newCall(reqBuilder.build()).execute().use { resp ->
                            if (resp.isSuccessful) {
                                val bytes = resp.body?.bytes()
                                if (bytes != null) {
                                    bmp = decodeScaledBitmap(bytes, 512)
                                }
                            }
                        }
                    }
                }
            }
            if (bmp != null && currentCoverKey == expectedKey) {
                currentArtwork = bmp
                updateMediaSessionState()
                getSystemService(NotificationManager::class.java)?.notify(NOTIF_ID, buildNotification())
            }
        }
    }

    private fun buildNotification(): Notification {
        val openIntent = PendingIntent.getActivity(
            this, 0,
            Intent(this, MainActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP),
            PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT
        )
        fun cmdIntent(reqCode: Int, cmd: String): PendingIntent = PendingIntent.getService(
            this, reqCode,
            Intent(this, KrakenAudioForegroundService::class.java).setAction(ACTION_MEDIA_CMD).putExtra(EXTRA_CMD, cmd),
            PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT
        )

        val builder = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            Notification.Builder(this, CHANNEL_ID)
        } else {
            @Suppress("DEPRECATION")
            Notification.Builder(this)
        }
        val toggleIcon = if (isPlaying) android.R.drawable.ic_media_pause else android.R.drawable.ic_media_play
        val toggleTitle = if (isPlaying) "Pausar" else "Reproducir"

        currentArtwork?.let { builder.setLargeIcon(it) }
        return builder
            .setSmallIcon(android.R.drawable.ic_media_play)
            .setContentTitle(currentTitle)
            .setContentText(currentArtist.ifBlank { "Kraken Media Server" })
            .setContentIntent(openIntent)
            .setOngoing(isPlaying)
            .addAction(Notification.Action.Builder(android.R.drawable.ic_media_previous, "Anterior", cmdIntent(1, "prev")).build())
            .addAction(Notification.Action.Builder(toggleIcon, toggleTitle, cmdIntent(2, if (isPlaying) "pause" else "play")).build())
            .addAction(Notification.Action.Builder(android.R.drawable.ic_media_next, "Siguiente", cmdIntent(3, "next")).build())
            .setStyle(Notification.MediaStyle().setMediaSession(mediaSession?.sessionToken).setShowActionsInCompactView(0, 1, 2))
            .build()
    }

    private fun ensureChannel() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            val nm = getSystemService(NotificationManager::class.java) ?: return
            if (nm.getNotificationChannel(CHANNEL_ID) == null) {
                nm.createNotificationChannel(
                    NotificationChannel(CHANNEL_ID, "Reproducción de Audio", NotificationManager.IMPORTANCE_LOW).apply {
                        setShowBadge(false)
                    }
                )
            }
        }
    }

    private fun acquireWakeLock() {
        runCatching {
            if (wakeLock?.isHeld == false) wakeLock?.acquire(4 * 60 * 60 * 1000L)
        }
    }

    private fun releaseWakeLock() {
        runCatching {
            if (wakeLock?.isHeld == true) wakeLock?.release()
        }
    }

    override fun onDestroy() {
        artExecutor.shutdownNow()
        releaseWakeLock()
        mediaSession?.release()
        mediaSession = null
        super.onDestroy()
    }

    override fun onBind(intent: Intent?): IBinder? = null
}
