package com.kraken.tv

import android.content.Context
import android.os.Handler
import android.os.Looper
import java.util.concurrent.Executors
import java.util.concurrent.atomic.AtomicBoolean

interface RadarCommandListener {
    fun onRemotePlay() {}
    fun onRemotePause() {}
    fun onRemoteNext() {}
    fun onRemotePrevious() {}
    fun onRemoteSeek(seconds: Int) {}
    fun onRemoteVolumeUp() {}
    fun onRemoteVolumeDown() {}
    fun onRemoteVolumeSet(volume: Float) {}
    fun onRemotePlayMedia(path: String, title: String, artist: String, type: String, id: Int = -1) {}
    fun onRemoteMessage(sender: String, message: String) {}
    fun onRemoteEmoji(sender: String, emoji: String) {}
    fun onRemoteAdminStop(reason: String) {}
}

data class TvPlaybackState(
    val isPlaying: Boolean = false,
    val song: String = "",
    val artist: String = "",
    val path: String = "",
    val currentTimeSec: Long = 0,
    val durationSec: Long = 0,
    val volume: Float = 1.0f,
    val mediaType: String = "audio"
)

object TvRadarManager {
    private val executor = Executors.newSingleThreadExecutor()
    private val mainHandler = Handler(Looper.getMainLooper())
    private var activeListener: RadarCommandListener? = null
    private var currentState = TvPlaybackState()
    private val isRunning = AtomicBoolean(false)
    private var appContext: Context? = null

    fun init(context: Context) {
        appContext = context.applicationContext
        start()
    }

    fun setListener(listener: RadarCommandListener?) {
        activeListener = listener
    }

    fun updatePlaybackState(state: TvPlaybackState) {
        currentState = state
    }

    private fun start() {
        if (isRunning.compareAndSet(false, true)) {
            scheduleNext(1_000)
        }
    }

    private fun scheduleNext(delayMs: Long) {
        mainHandler.postDelayed({
            executor.execute {
                tick()
            }
        }, delayMs)
    }

    private fun tick() {
        val ctx = appContext ?: return
        val server = SessionStore.server(ctx)
        val token = SessionStore.token(ctx)
        if (server.isBlank() || token.isNullOrBlank()) {
            scheduleNext(5_000)
            return
        }

        val sid = SessionStore.radarSessionId(ctx)
        val username = SessionStore.email(ctx)?.substringBefore('@') ?: "Kraken TV"
        val state = currentState
        val api = KrakenApi(ctx)

        val commands = api.sendRadarHeartbeat(
            sid = sid,
            username = username,
            isPlaying = state.isPlaying,
            song = state.song,
            artist = state.artist,
            path = state.path,
            timeSec = state.currentTimeSec,
            durationSec = state.durationSec,
            volume = state.volume,
            mediaType = state.mediaType
        )

        if (commands.isNotEmpty()) {
            mainHandler.post {
                for (cmd in commands) {
                    dispatchCommand(cmd)
                }
            }
        }

        val nextDelay = if (state.isPlaying) 2_000L else 5_000L
        scheduleNext(nextDelay)
    }

    private fun dispatchCommand(cmd: RemoteCommand) {
        val action = cmd.action
        val listener = activeListener

        if (action == "play") {
            listener?.onRemotePlay()
        } else if (action == "pause") {
            listener?.onRemotePause()
        } else if (action == "next") {
            listener?.onRemoteNext()
        } else if (action == "prev") {
            listener?.onRemotePrevious()
        } else if (action == "vol_up") {
            listener?.onRemoteVolumeUp()
        } else if (action == "vol_down") {
            listener?.onRemoteVolumeDown()
        } else if (action.startsWith("set_volume_")) {
            val vol = action.removePrefix("set_volume_").toFloatOrNull() ?: 1.0f
            listener?.onRemoteVolumeSet(vol)
        } else if (action.startsWith("seek_to_")) {
            val sec = action.removePrefix("seek_to_").toIntOrNull() ?: 0
            listener?.onRemoteSeek(sec)
        } else if (action.startsWith("play_media_")) {
            try {
                val json = org.json.JSONObject(action.removePrefix("play_media_"))
                val path = json.optString("path")
                val title = json.optString("title")
                val artist = json.optString("artist")
                val type = json.optString("type", "audio")
                val id = json.optInt("id", -1)
                listener?.onRemotePlayMedia(path, title, artist, type, id)
            } catch (e: Exception) {
                e.printStackTrace()
            }
        } else if (action.startsWith("party_chat_")) {
            try {
                val json = org.json.JSONObject(action.removePrefix("party_chat_"))
                val sender = json.optString("sender", cmd.fromName.ifBlank { "Amigo" })
                val text = json.optString("text")
                listener?.onRemoteMessage(sender, text)
            } catch (e: Exception) {
                e.printStackTrace()
            }
        } else if (action.startsWith("watch_party_sync_")) {
            try {
                val json = org.json.JSONObject(action.removePrefix("watch_party_sync_"))
                val syncAction = json.optString("action")
                val syncTime = json.optInt("time", 0)
                if (syncAction == "pause") {
                    listener?.onRemotePause()
                } else if (syncAction == "play") {
                    listener?.onRemotePlay()
                } else if (syncAction == "seek") {
                    listener?.onRemoteSeek(syncTime)
                }
            } catch (e: Exception) {
                e.printStackTrace()
            }
        } else if (action.startsWith("msg_")) {
            val msg = try { java.net.URLDecoder.decode(action.removePrefix("msg_"), "UTF-8") } catch (_: Exception) { action.removePrefix("msg_") }
            listener?.onRemoteMessage(cmd.fromName, msg)
        } else if (action.startsWith("emoji_")) {
            val emoji = action.removePrefix("emoji_")
            listener?.onRemoteEmoji(cmd.fromName, emoji)
        } else if (action.startsWith("admin_force_stop_")) {
            val rawSuffix = action.removePrefix("admin_force_stop_").trim()
            val reason = if (rawSuffix.isBlank()) {
                "Reproducción detenida por el administrador"
            } else {
                try {
                    org.json.JSONObject(rawSuffix)
                        .optString("reason", "Reproducción detenida por el administrador")
                } catch (_: Exception) {
                    if (!rawSuffix.startsWith("{")) rawSuffix else "Reproducción detenida por el administrador"
                }
            }
            listener?.onRemoteAdminStop(reason)
        }
    }
}
