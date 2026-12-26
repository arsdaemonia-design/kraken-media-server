package com.kraken.tv

import org.json.JSONObject

data class RoomMember(val sid: String, val name: String, val isHost: Boolean, val external: Boolean, val buffering: Boolean)

/** Sala de Cine (Watch Party) tal como la describe el servidor. */
data class CinemaRoom(
    val id: String,
    val code: String,
    val shareUrl: String,
    val hostSid: String,
    val hostName: String,
    val mediaId: Int,
    val path: String,
    val title: String,
    val hlsSid: String,
    val quality: String,
    val audioTrack: Int,
    val hostOnly: Boolean,
    val guestAccess: Boolean,
    val isPrivate: Boolean,
    val locked: Boolean,
    val isPlaying: Boolean,
    val currentTime: Double,
    val members: List<RoomMember>
) {
    val asVideo: TvVideo
        get() = TvVideo(id = mediaId, title = title, path = path, poster = null, category = "", year = null, adult = false)

    /** Los avisos del servidor traen solo los campos que cambiaron. */
    fun merge(json: JSONObject): CinemaRoom = copy(
        code = json.optString("room_code").ifBlank { code },
        shareUrl = json.optString("share_url").ifBlank { shareUrl },
        hostSid = json.optString("new_host_sid").ifBlank { hostSid },
        hostName = json.optString("new_host_name").ifBlank { hostName },
        hlsSid = if (json.has("hls_sid")) json.optString("hls_sid") else hlsSid,
        quality = json.optString("quality").ifBlank { quality },
        audioTrack = json.optInt("audio_track", audioTrack),
        hostOnly = json.optBoolean("host_only_control", hostOnly),
        guestAccess = json.optBoolean("guest_access", guestAccess),
        isPrivate = json.optBoolean("is_private", isPrivate),
        locked = json.optBoolean("locked", locked),
        isPlaying = json.optBoolean("is_playing", isPlaying),
        currentTime = json.optDouble("time", currentTime),
        members = if (json.has("members")) parseMembers(json) else members
    )

    companion object {
        private fun parseMembers(json: JSONObject): List<RoomMember> {
            val arr = json.optJSONArray("members") ?: return emptyList()
            return (0 until arr.length()).mapNotNull { arr.optJSONObject(it) }.map {
                RoomMember(it.optString("sid"), it.optString("name", "Invitado"), it.optString("role") == "host",
                    it.optBoolean("is_external_guest"), it.optBoolean("buffering"))
            }
        }

        fun parse(json: JSONObject): CinemaRoom? {
            val id = json.optString("room_id")
            if (id.isBlank()) return null
            return CinemaRoom(
                id = id,
                code = json.optString("room_code"),
                shareUrl = json.optString("share_url"),
                hostSid = json.optString("host_sid"),
                hostName = json.optString("host_name", "Organizador"),
                mediaId = json.optInt("media_id", -1),
                path = json.optString("path"),
                title = json.optString("title", "Video"),
                hlsSid = json.optString("hls_sid"),
                quality = json.optString("quality", "original").ifBlank { "original" },
                audioTrack = json.optInt("audio_track", 0),
                hostOnly = json.optBoolean("host_only_control", true),
                guestAccess = json.optBoolean("guest_access"),
                isPrivate = json.optBoolean("is_private"),
                locked = json.optBoolean("locked"),
                isPlaying = json.optBoolean("is_playing", true),
                currentTime = json.optDouble("current_time", 0.0),
                members = parseMembers(json)
            )
        }
    }
}

data class RoomInvite(val roomId: String, val sender: String, val title: String)

/** La sala en la que está este dispositivo; la comparten Inicio y el reproductor. */
object RoomSession {
    @Volatile var room: CinemaRoom? = null
}
