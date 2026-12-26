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
    /** Salas visibles para este usuario, en cada latido. */
    fun onRoomsUpdated(rooms: List<CinemaRoom>) {}
    fun onRoomInvite(invite: RoomInvite) {}
    fun onRoomSync(roomId: String, action: String, timeSec: Double, playing: Boolean) {}
    fun onRoomStreamChanged(roomId: String, data: org.json.JSONObject) {}
    fun onRoomMediaChanged(roomId: String, data: org.json.JSONObject) {}
    fun onRoomUpdated(roomId: String, data: org.json.JSONObject) {}
    fun onRoomClosed(roomId: String, reason: String, kicked: Boolean) {}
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
    @Volatile private var activeListener: RadarCommandListener? = null
    @Volatile var rooms: List<CinemaRoom> = emptyList()
        private set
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

    /** Suelta el control solo si sigue siendo de `listener`: al cambiar de pantalla, la nueva ya lo tomó. */
    fun clearListener(listener: RadarCommandListener) {
        if (activeListener === listener) activeListener = null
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

        val reply = api.sendRadarHeartbeat(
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

        if (reply != null) {
            rooms = reply.rooms
            mainHandler.post {
                activeListener?.onRoomsUpdated(reply.rooms)
                for (cmd in reply.commands) {
                    dispatchCommand(cmd)
                }
            }
        }

        val nextDelay = if (state.isPlaying || RoomSession.room != null) 2_000L else 5_000L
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
        } else if (action.startsWith("party_chat_") || action.startsWith("party_reaction_")) {
            try {
                val json = org.json.JSONObject(action.substring(action.indexOf('{').coerceAtLeast(0)))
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
                val playing = when (syncAction) {
                    "pause" -> false
                    "play" -> true
                    else -> json.optBoolean("is_playing", true)
                }
                listener?.onRoomSync(json.optString("room_id"), syncAction, json.optDouble("time", 0.0), playing)
            } catch (e: Exception) {
                e.printStackTrace()
            }
        } else if (action.startsWith("watch_party_") || action.startsWith("invite_watch_party_")) {
            dispatchRoomEvent(action, cmd, listener)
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

    private fun dispatchRoomEvent(action: String, cmd: RemoteCommand, listener: RadarCommandListener?) {
        val start = action.indexOf('{')
        if (start < 0) return
        val json = try { org.json.JSONObject(action.substring(start)) } catch (_: Exception) { return }
        val roomId = json.optString("room_id")
        when (action.substring(0, start)) {
            "invite_watch_party_" -> listener?.onRoomInvite(
                RoomInvite(roomId, cmd.fromName.ifBlank { "Alguien" }, json.optString("title", "un video"))
            )
            "watch_party_stream_changed_" -> listener?.onRoomStreamChanged(roomId, json)
            "watch_party_change_media_" -> listener?.onRoomMediaChanged(roomId, json)
            "watch_party_room_" -> listener?.onRoomUpdated(roomId, json)
            "watch_party_closed_" -> listener?.onRoomClosed(roomId, json.optString("reason", "La sala se cerró"), false)
            "watch_party_kicked_" -> listener?.onRoomClosed(roomId, json.optString("reason", "Saliste de la sala"), true)
        }
    }
}
