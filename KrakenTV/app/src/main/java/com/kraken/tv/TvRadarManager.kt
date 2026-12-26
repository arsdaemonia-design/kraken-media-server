package com.kraken.tv

import android.app.Activity
import android.app.Application
import android.content.Context
import android.content.Intent
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import java.util.concurrent.Executors

interface RadarCommandListener {
    fun onRemotePlay() {}
    fun onRemotePause() {}
    fun onRemoteNext() {}
    fun onRemotePrevious() {}
    fun onRemoteSeek(seconds: Int) {}
    fun onRemoteVolumeUp() {}
    fun onRemoteVolumeDown() {}
    fun onRemoteVolumeSet(volume: Float) {}
    fun onRemoteAudio(index: Int) {}
    /** Posición en la lista de subtítulos del video, o null para apagarlos. */
    fun onRemoteSubtitle(index: Int?) {}
    fun onRemoteMute() {}
    fun onRemoteShuffle() {}
    fun onRemoteLoop() {}
    fun onRemoteEnqueue(track: MusicTrack) {}
    /** Devuelve false si esta pantalla no puede abrirlo: entonces se vuelve a Inicio y se abre desde ahí. */
    fun onRemotePlayMedia(order: RemotePlayOrder): Boolean = false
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

data class RemotePlayOrder(
    val video: TvVideo?,
    val track: MusicTrack?,
    val queue: List<MusicTrack>,
    val startSeconds: Long
)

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
    private var appContext: Context? = null
    private var visibleActivities = 0
    @Volatile private var inForeground = false
    @Volatile private var eventCall: okhttp3.Call? = null
    private var pendingOrder: RemotePlayOrder? = null
    private var pendingOrderAt = 0L

    fun init(app: Application) {
        appContext = app
        app.registerActivityLifecycleCallbacks(object : Application.ActivityLifecycleCallbacks {
            // En el teléfono la interfaz web ya se anuncia sola; el reproductor nativo solo cuenta mientras está abierto.
            private fun counts(activity: Activity) = BuildConfig.IS_TV_FLAVOR || activity is PlayerActivity

            override fun onActivityStarted(activity: Activity) {
                if (!counts(activity)) return
                if (visibleActivities++ == 0) enterForeground()
            }
            override fun onActivityStopped(activity: Activity) {
                if (!counts(activity)) return
                visibleActivities = (visibleActivities - 1).coerceAtLeast(0)
                if (visibleActivities == 0) mainHandler.postDelayed(goBackground, 5_000)
            }
            override fun onActivityCreated(activity: Activity, savedInstanceState: Bundle?) {}
            override fun onActivityResumed(activity: Activity) {}
            override fun onActivityPaused(activity: Activity) {}
            override fun onActivitySaveInstanceState(activity: Activity, outState: Bundle) {}
            override fun onActivityDestroyed(activity: Activity) {}
        })
        Thread({ listenForEvents() }, "kraken-events").apply { isDaemon = true; start() }
    }

    private fun enterForeground() {
        mainHandler.removeCallbacks(goBackground)
        if (inForeground) return
        inForeground = true
        tickSoon()
    }

    /** Con la app cerrada no se puede obedecer nada: mejor que el control la muestre apagada. */
    private val goBackground = Runnable {
        inForeground = false
        mainHandler.removeCallbacks(tickRunnable)
        eventCall?.cancel()
    }

    fun setListener(listener: RadarCommandListener?) {
        activeListener = listener
        val order = pendingOrder ?: return
        if (listener == null) return
        pendingOrder = null
        if (System.currentTimeMillis() - pendingOrderAt < 15_000) mainHandler.post { deliver(order) }
    }

    /** Suelta el control solo si sigue siendo de `listener`: al cambiar de pantalla, la nueva ya lo tomó. */
    fun clearListener(listener: RadarCommandListener) {
        if (activeListener === listener) activeListener = null
    }

    private fun deliver(order: RemotePlayOrder) {
        if (activeListener?.onRemotePlayMedia(order) == true) return
        val ctx = appContext ?: return
        pendingOrder = order
        pendingOrderAt = System.currentTimeMillis()
        ctx.startActivity(Intent(ctx, MainActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_CLEAR_TOP))
    }

    fun updatePlaybackState(state: TvPlaybackState) {
        currentState = state
    }

    private val tickRunnable = Runnable { executor.execute { tick() } }

    private fun scheduleNext(delayMs: Long) {
        mainHandler.removeCallbacks(tickRunnable)
        if (inForeground) mainHandler.postDelayed(tickRunnable, delayMs)
    }

    private fun tickSoon() = scheduleNext(0)

    /**
     * Conexión abierta con el servidor que solo sirve de timbre: al sonar se piden las órdenes por el
     * camino normal, así cada una se recoge (y se confirma) una sola vez.
     */
    private fun listenForEvents() {
        val client = okhttp3.OkHttpClient.Builder()
            .connectTimeout(12, java.util.concurrent.TimeUnit.SECONDS)
            .readTimeout(25, java.util.concurrent.TimeUnit.SECONDS)
            .build()
        var wait = 2_000L
        while (true) {
            val ctx = appContext
            if (!inForeground || ctx == null || SessionStore.server(ctx).isBlank() || SessionStore.token(ctx).isNullOrBlank()) {
                Thread.sleep(2_000)
                continue
            }
            val startedAt = System.currentTimeMillis()
            try {
                val call = client.newCall(KrakenApi(ctx).eventsRequest(SessionStore.radarSessionId(ctx)))
                eventCall = call
                call.execute().use { response ->
                    val source = response.body?.source()
                    while (response.isSuccessful && source != null) {
                        val line = source.readUtf8Line() ?: break
                        if (line.startsWith("data:")) mainHandler.post { tickSoon() }
                    }
                }
            } catch (_: Exception) {
            } finally {
                eventCall = null
            }
            wait = if (System.currentTimeMillis() - startedAt > 30_000) 2_000L else (wait * 2).coerceAtMost(30_000L)
            Thread.sleep(wait)
        }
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

        // Tras una orden, el control espera ver enseguida el nuevo estado.
        if (reply?.commands?.isNotEmpty() == true) { scheduleNext(800); return }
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
        } else if (action.startsWith("switch_audio_")) {
            action.removePrefix("switch_audio_").toIntOrNull()?.let { listener?.onRemoteAudio(it) }
        } else if (action.startsWith("switch_sub_")) {
            listener?.onRemoteSubtitle(action.removePrefix("switch_sub_").toIntOrNull())
        } else if (action == "toggle_mute") {
            listener?.onRemoteMute()
        } else if (action == "toggle_shuffle") {
            listener?.onRemoteShuffle()
        } else if (action == "toggle_loop") {
            listener?.onRemoteLoop()
        } else if (action.startsWith("enqueue_media_")) {
            val json = try { org.json.JSONObject(action.removePrefix("enqueue_media_")) } catch (_: Exception) { return }
            if (!isVideo(json)) listener?.onRemoteEnqueue(musicTrack(json))
        } else if (action.startsWith("play_media_")) {
            val json = try { org.json.JSONObject(action.removePrefix("play_media_")) } catch (_: Exception) { return }
            val path = json.optString("path")
            if (path.isBlank()) return
            val start = json.optLong("start", 0L)
            deliver(if (isVideo(json)) {
                val title = json.optString("title").ifBlank { path.substringAfterLast('/') }
                RemotePlayOrder(TvVideo(json.optInt("id", -1), title, path, null, "", null, false), null, emptyList(), start)
            } else {
                val track = musicTrack(json)
                val rest = json.optJSONArray("queue")
                RemotePlayOrder(null, track, listOf(track) + (0 until (rest?.length() ?: 0)).mapNotNull { rest!!.optJSONObject(it)?.let(::musicTrack) }, start)
            })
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

    private fun isVideo(json: org.json.JSONObject) = json.optString("type") == "video" ||
        json.optString("path").matches(Regex(".*\\.(mp4|mkv|avi|webm|m4v|mov)$", RegexOption.IGNORE_CASE))

    private fun musicTrack(json: org.json.JSONObject): MusicTrack {
        val path = json.optString("path")
        val mime = when (path.substringAfterLast('.').lowercase()) {
            "flac" -> "audio/flac"
            "m4a", "aac" -> "audio/mp4"
            "ogg", "opus" -> "audio/ogg"
            "wav" -> "audio/wav"
            else -> "audio/mpeg"
        }
        return MusicTrack(json.optInt("id", -1), json.optString("title").ifBlank { path.substringAfterLast('/') },
            json.optString("artist"), "", "", 0, "", "Música", mime, path)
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
