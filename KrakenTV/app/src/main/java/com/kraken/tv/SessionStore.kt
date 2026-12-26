package com.kraken.tv

import android.content.Context

object SessionStore {
    private const val PREFS = "kraken_tv_session"
    @Volatile private var unlockedMasterPin: String? = null
    private fun prefs(context: Context) = context.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
    // A community build must never silently target the developer's server.
    fun server(context: Context) = prefs(context).getString("server", "")!!.trimEnd('/')
    fun token(context: Context) = prefs(context).getString("token", null)
    fun email(context: Context) = prefs(context).getString("email", null)
    fun masterPin(context: Context) = unlockedMasterPin
    fun radarSessionId(context: Context): String {
        var sid = prefs(context).getString("radar_sid", null)
        if (sid.isNullOrBlank()) {
            sid = "tv_" + java.util.UUID.randomUUID().toString().replace("-", "").take(8)
            prefs(context).edit().putString("radar_sid", sid).apply()
        }
        return sid
    }
    fun saveServer(context: Context, server: String) {
        prefs(context).edit().putString("server", server.trim().trimEnd('/')).apply()
    }
    fun saveLogin(context: Context, server: String, email: String, token: String) {
        prefs(context).edit().putString("server", server.trim().trimEnd('/')).putString("email", email).putString("token", token).apply()
    }
    fun saveMasterPin(context: Context, pin: String?) {
        unlockedMasterPin = pin
    }
    private val VALID_VIDEO_QUALITIES = setOf("original", "1080p", "720p", "480p", "360p")
    private val VALID_AUDIO_QUALITIES = setOf("original", "normal", "saver", "ultra")

    fun videoQuality(context: Context): String {
        val q = prefs(context).getString("video_quality", "original").orEmpty().lowercase()
        return if (q in VALID_VIDEO_QUALITIES) q else "original"
    }
    fun saveVideoQuality(context: Context, quality: String) {
        val q = quality.trim().lowercase()
        prefs(context).edit().putString("video_quality", if (q in VALID_VIDEO_QUALITIES) q else "original").apply()
    }
    fun audioQuality(context: Context): String {
        val q = prefs(context).getString("audio_quality", "original").orEmpty().lowercase()
        return if (q in VALID_AUDIO_QUALITIES) q else "original"
    }
    fun saveAudioQuality(context: Context, quality: String) {
        val q = quality.trim().lowercase()
        prefs(context).edit().putString("audio_quality", if (q in VALID_AUDIO_QUALITIES) q else "original").apply()
    }
    /** Cierra la sesión, pero el aparato sigue siendo el mismo: al volver a entrar conserva su nombre en la lista. */
    fun clear(context: Context) {
        val sid = radarSessionId(context)
        unlockedMasterPin = null
        prefs(context).edit().clear().putString("radar_sid", sid).apply()
    }
}
