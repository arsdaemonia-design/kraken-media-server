package com.kraken.tv

import android.content.Context
import okhttp3.*
import okhttp3.HttpUrl.Companion.toHttpUrl
import okhttp3.HttpUrl.Companion.toHttpUrlOrNull
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.RequestBody.Companion.toRequestBody
import org.json.JSONArray
import org.json.JSONObject
import java.io.IOException
import java.util.Locale
import java.util.UUID
import java.util.concurrent.TimeUnit

data class TvVideo(
    val id: Int, val title: String, val path: String, val poster: String?, val category: String,
    val year: String?, val adult: Boolean, val kind: String = "movie", val episodeCount: Int = 0,
    val genres: List<String> = emptyList(), val libraryCategory: String = "",
    val progressSeconds: Long = 0, val durationSeconds: Long = 0,
    val collectionName: String? = null,
    val collectionId: Int? = null,
    val director: String? = null,
    val cast: String? = null,
    val studio: String? = null,
    val keywords: String? = null,
    val voteAverage: Double? = null,
    val resolution: String? = null,
    val overview: String? = null,
    val backdrop: String? = null,
    val country: String? = null,
    val tmdbId: Int = 0,
    val seasonCount: Int = 0
)

/** `optString` convierte el null de JSON en la palabra "null"; aquí queda como ausencia. */
private fun JSONObject.text(key: String): String? =
    if (isNull(key)) null else optString(key).trim().takeIf { it.isNotBlank() && it != "null" }

private val EPISODE_CODE = Regex("^[ST](\\d{1,2})\\s*[:x]?\\s*E(\\d{1,3})$", RegexOption.IGNORE_CASE)
private val SEASON_FOLDER = Regex("^(temporadas?|seasons?|temp|t|s|specials?|especiales?|ovas?)[\\s._-]*\\d*$", RegexOption.IGNORE_CASE)

/** Un archivo llamado solo "T01E01" se muestra con el nombre de la carpeta de su serie. */
internal fun resumeTitle(title: String, path: String): String {
    val code = EPISODE_CODE.find(title.trim()) ?: return title
    val series = path.replace('\\', '/').split('/').dropLast(1).lastOrNull { it.isNotBlank() && !SEASON_FOLDER.matches(it.trim()) } ?: return title
    return "$series (T${code.groupValues[1].toInt()}:E${code.groupValues[2].toInt()})"
}

/** Quita el nombre de la serie y la temporada: en su ficha ya se leen arriba. */
internal fun episodeShortTitle(title: String, series: String): String {
    val full = title.trim()
    if (series.isBlank() || !full.startsWith(series.trim(), ignoreCase = true)) return full
    val rest = full.drop(series.trim().length)
    if (rest.firstOrNull()?.isLetterOrDigit() == true) return full
    val clean = rest.trim(' ', '-', '–', '—', '.', '_', ':', '|')
        .replace(Regex("^(temporada\\s*\\d+|S\\d{1,2}(?=\\s*E\\d))[\\s\\-–—._:|]*", RegexOption.IGNORE_CASE), "")
    Regex("^E(\\d{1,3})[\\s\\-–—._:|]*(.*)$", RegexOption.IGNORE_CASE).find(clean)?.let { m ->
        return m.groupValues[2].ifBlank { "Episodio ${m.groupValues[1].toInt()}" }
    }
    return clean.ifBlank { full }
}

private val GENRE_LABELS = mapOf(
    "action & adventure" to "Acción y aventura", "sci-fi & fantasy" to "Ciencia ficción y fantasía",
    "war & politics" to "Guerra y política", "kids" to "Infantil", "soap" to "Telenovela",
    "news" to "Noticias", "talk" to "Entrevistas", "musica" to "Música"
)

/** El filtro sigue usando el nombre original; esto solo cambia lo que se lee. */
internal fun genreLabel(raw: String): String = GENRE_LABELS[raw.trim().lowercase()] ?: raw

/** Segundo desde el que conviene seguir: un título ya terminado empieza de nuevo (mismo límite que el servidor). */
internal fun resumeFrom(progress: Long, duration: Long): Long = if (duration > 60 && progress >= duration * 0.93) 0L else progress
val TvVideo.resumeSeconds: Long get() = resumeFrom(progressSeconds, durationSeconds)
val TvEpisode.resumeSeconds: Long get() = if (isFinished) 0L else resumeFrom(progressSeconds, durationSeconds)

/** Clave con la que el servidor guarda un título en Por ver; las series se guardan por su carpeta raíz. */
fun TvVideo.watchlistKey(): String {
    val norm = path.replace('\\', '/').trim().trimEnd('/')
    if (kind.equals("series", ignoreCase = true)) {
        val parts = norm.split('/').filter { it.isNotBlank() }
        if (parts.size >= 3) return parts.take(3).joinToString("/")
    }
    return norm
}

data class TvEpisode(
    val id: Int,
    val title: String,
    val path: String,
    val season: String,
    val seasonNumber: Int? = null,
    val episodeNumber: Int? = null,
    val thumbnail: String? = null,
    val poster: String? = null,
    val progressSeconds: Long = 0,
    val durationSeconds: Long = 0,
    val isFinished: Boolean = false,
    val lastWatched: Long = 0
)

data class TvSeriesDetail(
    val title: String,
    val seriesPath: String,
    val overview: String? = null,
    val year: String? = null,
    val genres: List<String> = emptyList(),
    val poster: String? = null,
    val backdropUrl: String? = null,
    val seasons: Map<String, List<TvEpisode>> = emptyMap(),
    val resumeEpisode: TvEpisode? = null
)
data class TvLibraryPage(
    val items: List<TvVideo>, val total: Int, val nextOffset: Int?, val hasAdultVault: Boolean,
    val adultUnlocked: Boolean, val genres: List<String> = emptyList(),
    val countries: List<String> = emptyList()
)
data class MusicTrack(
    val id: Int, val title: String, val artist: String, val album: String,
    val genre: String, val durationSeconds: Long, val cover: String, val libraryCategory: String,
    val mimeType: String, val path: String = ""
)
data class TvMusicPage(
    val items: List<MusicTrack>, val total: Int, val nextOffset: Int?,
    val categories: List<String>, val genres: List<String>,
    val playlists: List<MusicPlaylist> = emptyList(), val playlistName: String? = null
)
data class MusicPlaylist(val id: String, val name: String, val trackCount: Int, val cover: String?)
data class Playback(
    val url: String,
    val direct: Boolean,
    val title: String,
    val mediaId: Int,
    val token: String,
    val sessionId: String,
    val subtitleTracks: List<SubtitleTrack>,
    val audioTracks: List<AudioTrack>,
    val durationSeconds: Long = 0L,
    val startOffsetSeconds: Long = 0L,
    val selectedAudioTrack: Int = 0,
    val virtualVod: Boolean = false,
    val quality: String = "original"
)
data class SubtitleTrack(val url: String, val language: String, val title: String, val mime: String)
data class AudioTrack(val index: Int, val language: String, val title: String)
data class TvLyricsResponse(
    val found: Boolean,
    val hasSync: Boolean,
    val syncedText: String,
    val plainText: String,
    val title: String = "",
    val artist: String = ""
)
data class RadarReply(val commands: List<RemoteCommand>, val rooms: List<CinemaRoom>)
data class RemoteCommand(
    val action: String,
    val fromName: String,
    val fromEmail: String = ""
)
data class TvCineMix(
    val id: String,
    val title: String,
    val icon: String,
    val kind: String,
    val count: Int,
    val backdrop: String?,
    val items: List<TvVideo>
)
data class TvCollectionCard(val id: String, val title: String, val kind: String, val count: Int, val flag: String?, val poster: String?, val backdrop: String?)
data class TvCollectionGroup(val id: String, val title: String, val items: List<TvCollectionCard>)
data class TvSynapseMatch(
    val video: TvVideo,
    val affinityPct: Int,
    val reasons: List<String>,
    val overview: String?
)

private fun parseGenres(item: JSONObject): List<String> {
    val values = mutableListOf<String>()
    val array = item.optJSONArray("genres")
    if (array != null) {
        for (index in 0 until array.length()) values += array.optString(index)
    }
    for (key in listOf("tmdb_genres", "genre")) {
        val raw = item.optString(key).trim()
        if (raw.startsWith("[")) {
            runCatching {
                val legacyArray = JSONArray(raw)
                for (index in 0 until legacyArray.length()) values += legacyArray.optString(index)
            }
        } else {
            values += raw.split(Regex("[,;|]"))
        }
    }
    val seen = mutableSetOf<String>()
    return values.map(String::trim).filter { value ->
        value.isNotBlank() && value.lowercase(Locale.ROOT) !in setOf("null", "unknown", "desconocido", "otros") &&
            seen.add(value.lowercase(Locale.ROOT))
    }
}

class KrakenApi(private val context: Context) {
    private val client = OkHttpClient.Builder()
        .connectTimeout(12, TimeUnit.SECONDS).readTimeout(35, TimeUnit.SECONDS)
        .callTimeout(45, TimeUnit.SECONDS).build()
    private val jsonType = "application/json; charset=utf-8".toMediaType()
    private val base get() = SessionStore.server(context)

    private fun request(url: String, bearer: Boolean = true, masterPin: Boolean = false) = Request.Builder().url(url).apply {
        if (bearer) SessionStore.token(context)?.let { header("Authorization", "Bearer $it") }
        if (masterPin) SessionStore.masterPin(context)?.let { header("X-Master-Pin", it) }
    }

    private fun call(req: Request): String {
        client.newCall(req).execute().use { response ->
            val body = response.body?.string().orEmpty()
            if (!response.isSuccessful) {
                val message = runCatching { JSONObject(body).optString("error") }.getOrNull().orEmpty()
                throw IOException(message.ifBlank { "HTTP ${response.code}" })
            }
            return body
        }
    }

    fun login(server: String, identity: String, password: String): JSONObject {
        val normalized = server.trim().trimEnd('/')
        require(normalized.startsWith("https://") || normalized.startsWith("http://")) {
            "La URL del servidor debe iniciar con https:// o http://"
        }
        val suppliedIdentity = identity.trim()
        val email = if ('@' in suppliedIdentity) suppliedIdentity else
            suppliedIdentity.lowercase(Locale.ROOT).replace(' ', '_') + "@kraken.local"
        val payload = JSONObject()
            .put("email", email)
            .put("username", if ('@' in suppliedIdentity) "" else suppliedIdentity)
            .put("password", password)
            .toString().toRequestBody(jsonType)
        return JSONObject(call(Request.Builder().url("$normalized/api/auth/login").post(payload).build()))
    }

    fun initQrLogin(server: String): JSONObject {
        val normalized = server.trim().trimEnd('/')
        require(normalized.startsWith("https://") || normalized.startsWith("http://")) {
            "La URL del servidor debe iniciar con https:// o http://"
        }
        val emptyBody = ByteArray(0).toRequestBody(null)
        return JSONObject(call(Request.Builder().url("$normalized/api/tv/qr/init").post(emptyBody).build()))
    }

    fun pollQrLogin(server: String, code: String, pollToken: String): JSONObject {
        val normalized = server.trim().trimEnd('/')
        val url = "$normalized/api/tv/qr/poll".toHttpUrl().newBuilder()
            .addQueryParameter("code", code)
            .addQueryParameter("poll_token", pollToken)
            .build()
        return JSONObject(call(Request.Builder().url(url.toString()).get().build()))
    }

    fun verify(): Boolean {
        val result = JSONObject(call(request("$base/api/auth/verify").get().build()))
        return result.optBoolean("valid")
    }

    fun libraryPage(offset: Int, limit: Int = 40, kidMode: Boolean = false): TvLibraryPage {
        val url = base.toHttpUrl().newBuilder().addPathSegment("api").addPathSegment("tv").addPathSegment("library")
            .addQueryParameter("offset", offset.toString()).addQueryParameter("limit", limit.toString())
            .apply { if (kidMode) addQueryParameter("kid", "1") }
            .build()
        val data = JSONObject(call(request(url.toString(), masterPin = true).get().build()))
        val files = data.optJSONArray("items")
        val videos = mutableListOf<TvVideo>()
        for (i in 0 until (files?.length() ?: 0)) {
            val f = files!!.optJSONObject(i) ?: continue
            val id = f.optInt("id", -1)
            if (id < 0) continue
            val genres = parseGenres(f)
            val collName = f.text("collection_name")
            val collId = if (f.has("collection_id") && !f.isNull("collection_id")) f.optInt("collection_id") else null
            val dir = f.text("director")
            val cast = f.text("cast")
            val studio = f.text("studio")
            val kw = f.text("keywords")
            val voteAvg = if (f.has("vote_average") && !f.isNull("vote_average")) f.optDouble("vote_average") else null
            val res = f.text("resolution")
            val overview = f.text("overview")
            val backdrop = f.text("backdrop")
            val country = f.text("country")

            videos += TvVideo(id, f.optString("title"), f.optString("path"), f.text("poster"),
                f.optString("category").ifBlank { "Videos" }, f.text("year"),
                f.optBoolean("is_adult"), f.optString("kind", "movie"), f.optInt("episode_count"), genres,
                f.optString("library_category").ifBlank { f.optString("category") },
                progressSeconds = f.optLong("progress_seconds"),
                durationSeconds = f.optLong("duration_seconds"),
                collectionName = collName,
                collectionId = collId,
                director = dir,
                cast = cast,
                studio = studio,
                keywords = kw,
                voteAverage = voteAvg,
                resolution = res,
                overview = overview,
                backdrop = backdrop,
                country = country,
                tmdbId = f.optInt("tmdb_id", 0),
                seasonCount = f.optInt("season_count", 0))
        }
        val next = if (data.isNull("next_offset")) null else data.optInt("next_offset")
        val genresJson = data.optJSONArray("genres")
        val genres = if (genresJson != null) (0 until genresJson.length())
            .map { genresJson.optString(it).trim() }.filter(String::isNotBlank)
        else emptyList()
        val availableGenres = (genres + videos.flatMap { it.genres })
            .distinctBy { it.lowercase(Locale.ROOT) }.sortedWith(String.CASE_INSENSITIVE_ORDER)
        val countriesJson = data.optJSONArray("countries")
        val countries = if (countriesJson != null) (0 until countriesJson.length())
            .map { countriesJson.optString(it).trim().uppercase(Locale.ROOT) }.filter { it.length == 2 }
        else emptyList()
        return TvLibraryPage(videos, data.optInt("total", videos.size), next,
            data.optBoolean("has_adult_vault"), data.optBoolean("adult_unlocked"), availableGenres, countries.distinct().sorted())
    }

    fun featuredBackdropUrl(mediaId: Int): String? {
        val data = JSONObject(call(request("$base/api/tv/backdrop/$mediaId").get().build()))
        return data.optString("url").takeIf { it.startsWith("https://") || it.startsWith("http://") }
    }

    fun similarVideos(mediaId: Int, kidMode: Boolean = false): List<TvVideo> {
        val suffix = if (kidMode) "?kid=1" else ""
        val data = JSONObject(call(request("$base/api/tv/similar/$mediaId$suffix", masterPin = true).get().build()))
        val arr = data.optJSONArray("items") ?: JSONArray()
        val out = mutableListOf<TvVideo>()
        for (i in 0 until arr.length()) {
            val f = arr.optJSONObject(i) ?: continue
            val id = f.optInt("id", -1)
            if (id < 0) continue
            out += TvVideo(
                id = id,
                title = f.optString("title"),
                path = f.optString("path"),
                poster = f.text("poster"),
                category = f.optString("category", "Videos"),
                year = f.text("year"),
                adult = f.optBoolean("is_adult"),
                kind = f.optString("kind", "movie"),
                episodeCount = f.optInt("episode_count", 0),
                genres = parseGenres(f),
                voteAverage = if (f.has("vote_average") && !f.isNull("vote_average")) f.optDouble("vote_average") else null,
                tmdbId = f.optInt("tmdb_id", 0),
                seasonCount = f.optInt("season_count", 0)
            )
        }
        return out
    }

    fun musicLibraryPage(offset: Int, limit: Int = 50, query: String = "", category: String = "", genre: String = "", section: String = "all"): TvMusicPage {
        val url = base.toHttpUrl().newBuilder().addPathSegment("api").addPathSegment("tv")
            .addPathSegment("music").addPathSegment("library")
            .addQueryParameter("offset", offset.toString()).addQueryParameter("limit", limit.toString())
            .apply {
                if (query.isNotBlank()) addQueryParameter("q", query)
                if (category.isNotBlank()) addQueryParameter("category", category)
                if (genre.isNotBlank()) addQueryParameter("genre", genre)
                if (section.isNotBlank() && section != "all") addQueryParameter("section", section)
            }.build()
        val data = JSONObject(call(request(url.toString()).get().build()))
        val items = mutableListOf<MusicTrack>()
        val array = data.optJSONArray("items")
        for (index in 0 until (array?.length() ?: 0)) {
            val item = array!!.optJSONObject(index) ?: continue
            items += MusicTrack(
                id = item.optInt("id", -1), title = item.optString("title"),
                artist = item.optString("artist", "Artista desconocido"), album = item.optString("album", "Sencillos"),
                genre = item.optString("genre"), durationSeconds = item.optLong("duration_seconds"),
                cover = item.optString("cover"), libraryCategory = item.optString("library_category", "Música"),
                mimeType = item.optString("mime_type", "audio/mpeg"),
                path = item.optString("path")
            )
        }
        fun stringList(key: String): List<String> = data.optJSONArray(key)?.let { values ->
            (0 until values.length()).map { values.optString(it).trim() }.filter(String::isNotBlank)
        }.orEmpty()
        val nextOffset = if (data.isNull("next_offset")) null else data.optInt("next_offset")
        val playlists = mutableListOf<MusicPlaylist>()
        val playlistArray = data.optJSONArray("playlists")
        for (index in 0 until (playlistArray?.length() ?: 0)) {
            val item = playlistArray!!.optJSONObject(index) ?: continue
            playlists += MusicPlaylist(item.optString("id"), item.optString("name"), item.optInt("track_count"),
                item.optString("cover").takeIf(String::isNotBlank))
        }
        return TvMusicPage(items, data.optInt("total", items.size), nextOffset, stringList("categories"), stringList("genres"), playlists,
            data.optString("playlist_name").takeIf(String::isNotBlank))
    }

    fun musicPlaylistPage(playlistId: String, offset: Int, limit: Int = 50): TvMusicPage {
        val url = base.toHttpUrl().newBuilder().addPathSegment("api").addPathSegment("tv").addPathSegment("music")
            .addPathSegment("playlists").addPathSegment(playlistId)
            .addQueryParameter("offset", offset.toString()).addQueryParameter("limit", limit.toString()).build()
        val data = JSONObject(call(request(url.toString()).get().build()))
        val items = mutableListOf<MusicTrack>()
        val array = data.optJSONArray("items")
        for (index in 0 until (array?.length() ?: 0)) {
            val item = array!!.optJSONObject(index) ?: continue
            items += MusicTrack(item.optInt("id", -1), item.optString("title"), item.optString("artist"),
                item.optString("album"), item.optString("genre"), item.optLong("duration_seconds"),
                item.optString("cover"), item.optString("library_category", "Música"), item.optString("mime_type", "audio/mpeg"),
                path = item.optString("path"))
        }
        val nextOffset = if (data.isNull("next_offset")) null else data.optInt("next_offset")
        return TvMusicPage(items, data.optInt("total", items.size), nextOffset, emptyList(), emptyList(),
            playlistName = data.optString("playlist_name").takeIf(String::isNotBlank))
    }

    fun musicStreamUrl(mediaId: Int, quality: String = SessionStore.audioQuality(context)): String {
        val token = SessionStore.token(context).orEmpty()
        val encTok = java.net.URLEncoder.encode(token, "UTF-8")
        return if (quality != "original") {
            val encQ = java.net.URLEncoder.encode(quality, "UTF-8")
            "$base/api/audio/stream?id=$mediaId&quality=$encQ&token=$encTok"
        } else {
            "$base/api/tv/music/stream/$mediaId?token=$encTok"
        }
    }

    fun fetchSeriesDetail(seriesPath: String, tmdbId: Int = 0): TvSeriesDetail {
        val url = base.toHttpUrl().newBuilder().addPathSegment("api").addPathSegment("tv").addPathSegment("episodes")
            .addQueryParameter("path", seriesPath)
            .apply { if (tmdbId > 0) addQueryParameter("tmdb_id", tmdbId.toString()) }
            .build()
        val data = JSONObject(call(request(url.toString(), masterPin = true).get().build()))
        val files = data.optJSONArray("items")
        val episodes = mutableListOf<TvEpisode>()
        for (i in 0 until (files?.length() ?: 0)) {
            val f = files!!.optJSONObject(i) ?: continue
            val id = f.optInt("id", -1)
            if (id < 0) continue
            episodes += TvEpisode(
                id = id,
                title = f.optString("title"),
                path = f.optString("path"),
                season = f.optString("season", "Episodios"),
                seasonNumber = if (f.has("season_number") && !f.isNull("season_number")) f.optInt("season_number") else null,
                episodeNumber = if (f.has("episode_number") && !f.isNull("episode_number")) f.optInt("episode_number") else null,
                thumbnail = f.text("thumbnail"),
                poster = f.text("poster"),
                progressSeconds = f.optLong("progress_seconds", 0L),
                durationSeconds = f.optLong("duration_seconds", 0L),
                isFinished = f.optBoolean("is_finished", false),
                lastWatched = f.optLong("last_watched", 0L)
            )
        }

        val seasons = episodes.groupBy { it.season }
            .toSortedMap(compareBy(String.CASE_INSENSITIVE_ORDER) { it })

        var resumeEp: TvEpisode? = null
        val resumeJson = data.optJSONObject("resume_episode")
        if (resumeJson != null) {
            val rId = resumeJson.optInt("id", -1)
            resumeEp = episodes.find { it.id == rId } ?: TvEpisode(
                id = rId,
                title = resumeJson.optString("title"),
                path = resumeJson.optString("path"),
                season = resumeJson.optString("season", "Episodios"),
                thumbnail = resumeJson.text("thumbnail"),
                progressSeconds = resumeJson.optLong("progress_seconds", 0L),
                durationSeconds = resumeJson.optLong("duration_seconds", 0L)
            )
        }
        if (resumeEp == null && episodes.isNotEmpty()) {
            resumeEp = episodes.first()
        }

        val genres = mutableListOf<String>()
        val genresArr = data.optJSONArray("genres")
        if (genresArr != null) {
            for (g in 0 until genresArr.length()) {
                val str = genresArr.optString(g).trim()
                if (str.isNotBlank()) genres.add(str)
            }
        }

        return TvSeriesDetail(
            title = data.optString("series_title").ifBlank { seriesPath.substringAfterLast('/') },
            seriesPath = seriesPath,
            overview = data.text("overview"),
            year = data.text("year"),
            genres = genres,
            poster = data.text("poster"),
            backdropUrl = data.text("backdrop_url"),
            seasons = seasons,
            resumeEpisode = resumeEp
        )
    }

    fun seriesEpisodes(seriesPath: String): List<TvVideo> {
        val detail = runCatching { fetchSeriesDetail(seriesPath) }.getOrNull() ?: return emptyList()
        return detail.seasons.values.flatten().map { ep ->
            TvVideo(
                id = ep.id,
                title = ep.title,
                path = ep.path,
                poster = ep.thumbnail ?: ep.poster ?: detail.poster,
                category = ep.season,
                year = detail.year,
                adult = false,
                kind = "series",
                progressSeconds = ep.progressSeconds,
                durationSeconds = ep.durationSeconds
            )
        }
    }

    fun continueWatching(kidMode: Boolean = false): List<TvVideo> {
        val suffix = if (kidMode) "?kid=1" else ""
        val data = JSONObject(call(request("$base/api/tv/continue-watching$suffix", masterPin = true).get().build()))
        val files = data.optJSONArray("items")
        val items = mutableListOf<TvVideo>()
        for (i in 0 until (files?.length() ?: 0)) {
            val f = files!!.optJSONObject(i) ?: continue
            val id = f.optInt("id", -1)
            if (id < 0) continue
            val genres = f.optJSONArray("genres")?.let { array ->
                (0 until array.length()).map { array.optString(it).trim() }.filter(String::isNotBlank)
            }.orEmpty()
            items += TvVideo(id, resumeTitle(f.optString("title"), f.optString("path")), f.optString("path"), f.text("poster"),
                f.optString("category").ifBlank { "Videos" }, f.text("year"),
                f.optBoolean("is_adult"), f.optString("kind", "movie"), genres = genres,
                libraryCategory = f.optString("category"), progressSeconds = f.optLong("progress_seconds"),
                durationSeconds = f.optLong("duration_seconds"))
        }
        return items
    }

    private fun parseAudioTrackArray(audios: org.json.JSONArray?): List<AudioTrack> {
        val out = mutableListOf<AudioTrack>()
        for (i in 0 until (audios?.length() ?: 0)) {
            val a = audios!!.optJSONObject(i) ?: continue
            val lang = a.optString("language", "").ifBlank { "Pista ${i + 1}" }
            val rawTitle = a.optString("title", "").trim()
            val codec = a.optString("codec", "").uppercase()
            val ch = a.optInt("channels", 0)
            val meta = listOfNotNull(codec.takeIf { it.isNotBlank() }, if (ch > 0) "${ch}ch" else null).joinToString(" ")
            val baseLabel = if (rawTitle.isNotBlank() && !rawTitle.equals(lang, true)) "$lang · $rawTitle" else lang
            val displayTitle = if (meta.isNotBlank()) "$baseLabel ($meta)" else baseLabel
            val idx = if (a.has("index") && !a.isNull("index")) a.optInt("index", i) else i
            out += AudioTrack(idx, lang, displayTitle)
        }
        return out
    }

    fun getMediaTracks(mediaId: Int): List<AudioTrack> {
        if (mediaId <= 0) return emptyList()
        return runCatching {
            val res = JSONObject(call(request("$base/api/tv/media/$mediaId/tracks").get().build()))
            if (!res.optBoolean("ok", false)) emptyList()
            else parseAudioTrackArray(res.optJSONArray("audio_tracks"))
        }.getOrDefault(emptyList())
    }

    fun startPlayback(video: TvVideo, startSeconds: Long = 0, audioTrack: Int? = null, forceTranscode: Boolean = false, forceHls: Boolean = false, quality: String = "original", sharedSid: String = ""): Playback {
        val normQual = quality.trim().lowercase(Locale.ROOT).takeIf { it in setOf("original", "1080p", "720p", "480p", "360p") } ?: "original"
        val sid = UUID.randomUUID().toString()
        val tokenJson = JSONObject(call(request("$base/api/stream/token", masterPin = true)
            .post(JSONObject().put("id", video.id).put("session_id", sid).toString().toRequestBody(jsonType)).build()))
        val streamToken = tokenJson.getString("token")
        val wantHls = forceHls || normQual != "original"
        val url = "$base/api/hls/play".toHttpUrl().newBuilder()
            .addQueryParameter("id", video.id.toString()).addQueryParameter("token", streamToken)
            .addQueryParameter("sid", sid)
            .addQueryParameter("client", if (BuildConfig.IS_TV_FLAVOR) "tv" else "mobile").apply {
                if (startSeconds > 0) addQueryParameter("start", startSeconds.toString())
                if (audioTrack != null) addQueryParameter("audio_track", audioTrack.toString())
                if (normQual != "original") addQueryParameter("quality", normQual)
                if (wantHls) addQueryParameter("force_hls", "1")
                if (sharedSid.isNotBlank()) addQueryParameter("shared_sid", sharedSid)
                if (forceTranscode) {
                    addQueryParameter("force_transcode", "1")
                    addQueryParameter("downscale_1080", "1")
                }
            }.build()
        val result = JSONObject(call(request(url.toString()).get().build()))
        val mediaUrl = resolve(result.getString("url")).let { raw ->
            if (raw.substringBefore('?').endsWith(".m3u8", true)) {
                val parsed = raw.toHttpUrl()
                if (parsed.queryParameter("token") == null) parsed.newBuilder().addQueryParameter("token", streamToken).build().toString() else raw
            } else raw
        }
        val subtitleTracks = mutableListOf<SubtitleTrack>()
        val subs = result.optJSONArray("subtitle_tracks")
        for (i in 0 until (subs?.length() ?: 0)) {
            val s = subs!!.optJSONObject(i) ?: continue
            val subUrl = s.optString("url")
            if (subUrl.isBlank()) continue
            val resolved = resolve(subUrl)
            val mime = if (resolved.substringBefore('?').endsWith(".vtt", true)) "text/vtt" else "application/x-subrip"
            subtitleTracks += SubtitleTrack(resolved, s.optString("language", "und"), s.optString("title", "Subtítulo ${i + 1}"), mime)
        }
        val audioTracks = parseAudioTrackArray(result.optJSONArray("audio_tracks"))
        val selectedAudio = result.optInt("selected_audio_track", 0)
        val isDirect = result.optBoolean("direct_play")
        val isVirtualVod = result.optBoolean("virtual_vod", false)
        val resolvedQuality = result.optString("quality", normQual).ifBlank { normQual }
        val resolvedDuration = result.optDouble("duration", 0.0).toLong().takeIf { it > 0L } ?: video.durationSeconds
        val resolvedStartOffset = if (isDirect || isVirtualVod) 0L else result.optDouble("start_time", startSeconds.toDouble()).toLong().coerceAtLeast(0L)
        // Una sesión compartida es del organizador de la sala: no nos toca detenerla.
        val ownSid = if (result.optBoolean("shared_stream")) "" else result.optString("session_id").ifBlank { sid }
        return Playback(mediaUrl, isDirect, video.title, video.id, streamToken, ownSid, subtitleTracks, audioTracks, resolvedDuration, resolvedStartOffset, selectedAudio, isVirtualVod, resolvedQuality)
    }

    fun startPlaybackByPath(path: String, title: String = "", startSeconds: Long = 0, audioTrack: Int? = null, forceTranscode: Boolean = false, forceHls: Boolean = false, quality: String = "original", sharedSid: String = ""): Playback {
        val normQual = quality.trim().lowercase(Locale.ROOT).takeIf { it in setOf("original", "1080p", "720p", "480p", "360p") } ?: "original"
        val sid = UUID.randomUUID().toString()
        val token = SessionStore.token(context).orEmpty()
        val cleanPath = path.trimStart('/')
        val wantHls = forceHls || normQual != "original"
        val url = "$base/api/hls/play".toHttpUrl().newBuilder()
            .addQueryParameter("file", cleanPath)
            .addQueryParameter("sid", sid)
            .addQueryParameter("client", if (BuildConfig.IS_TV_FLAVOR) "tv" else "mobile").apply {
                if (token.isNotBlank()) addQueryParameter("token", token)
                if (startSeconds > 0) addQueryParameter("start", startSeconds.toString())
                if (audioTrack != null) addQueryParameter("audio_track", audioTrack.toString())
                if (normQual != "original") addQueryParameter("quality", normQual)
                if (wantHls) addQueryParameter("force_hls", "1")
                if (sharedSid.isNotBlank()) addQueryParameter("shared_sid", sharedSid)
                if (forceTranscode) {
                    addQueryParameter("force_transcode", "1")
                    addQueryParameter("downscale_1080", "1")
                }
            }.build()
        val result = JSONObject(call(request(url.toString()).get().build()))
        val mediaUrl = resolve(result.getString("url")).let { raw ->
            if (raw.substringBefore('?').endsWith(".m3u8", true)) {
                val parsed = raw.toHttpUrl()
                if (parsed.queryParameter("token") == null && token.isNotBlank()) {
                    parsed.newBuilder().addQueryParameter("token", token).build().toString()
                } else raw
            } else raw
        }
        val subtitleTracks = mutableListOf<SubtitleTrack>()
        val subs = result.optJSONArray("subtitle_tracks")
        for (i in 0 until (subs?.length() ?: 0)) {
            val s = subs!!.optJSONObject(i) ?: continue
            val subUrl = s.optString("url")
            if (subUrl.isBlank()) continue
            val resolved = resolve(subUrl)
            val mime = if (resolved.substringBefore('?').endsWith(".vtt", true)) "text/vtt" else "application/x-subrip"
            subtitleTracks += SubtitleTrack(resolved, s.optString("language", "und"), s.optString("title", "Subtítulo ${i + 1}"), mime)
        }
        val audioTracks = parseAudioTrackArray(result.optJSONArray("audio_tracks"))
        val selectedAudio = result.optInt("selected_audio_track", 0)
        val isDirect = result.optBoolean("direct_play", false)
        val isVirtualVod = result.optBoolean("virtual_vod", false)
        val resolvedQuality = result.optString("quality", normQual).ifBlank { normQual }
        val finalTitle = title.ifBlank { path.substringAfterLast('/') }
        val resolvedDuration = result.optDouble("duration", 0.0).toLong().coerceAtLeast(0L)
        val resolvedStartOffset = if (isDirect || isVirtualVod) 0L else result.optDouble("start_time", startSeconds.toDouble()).toLong().coerceAtLeast(0L)
        // Una sesión compartida es del organizador de la sala: no nos toca detenerla.
        val ownSid = if (result.optBoolean("shared_stream")) "" else result.optString("session_id").ifBlank { sid }
        return Playback(mediaUrl, isDirect, finalTitle, -1, token, ownSid, subtitleTracks, audioTracks, resolvedDuration, resolvedStartOffset, selectedAudio, isVirtualVod, resolvedQuality)
    }

    fun createShareLink(mediaId: Int, path: String, hours: Int = 24): String {
        val payload = JSONObject().put("expires_in_hours", hours)
        if (mediaId > 0) payload.put("media_id", mediaId)
        if (path.isNotBlank()) payload.put("path", path)
        val data = JSONObject(call(request("$base/api/share/create").post(payload.toString().toRequestBody(jsonType)).build()))
        val shareUrl = data.optString("share_url").trim()
        if (shareUrl.isBlank()) throw IOException(data.optString("error").ifBlank { "No se pudo generar el enlace" })
        return shareUrl
    }

    fun stopPlayback(sid: String) {
        runCatching {
            call(request("$base/api/hls/stop?sid=${java.net.URLEncoder.encode(sid, "UTF-8")}").post(ByteArray(0).toRequestBody(null)).build())
        }
    }

    fun saveProgress(mediaId: Int, progress: Long, duration: Long) {
        runCatching {
            val payload = JSONObject().put("media_id", mediaId).put("progress_seconds", progress).put("duration_seconds", duration).toString().toRequestBody(jsonType)
            call(request("$base/api/progress").post(payload).build())
        }
    }

    fun logout() {
        runCatching { call(request("$base/api/auth/logout").post(ByteArray(0).toRequestBody(null)).build()) }
    }

    fun getLyrics(mediaId: Int, title: String = "", artist: String = "", path: String = ""): TvLyricsResponse {
        return try {
            val url = if (mediaId > 0) {
                "$base/api/tv/music/lyrics/$mediaId"
            } else {
                val b = "$base/api/tv/music/lyrics".toHttpUrl().newBuilder()
                if (title.isNotBlank()) b.addQueryParameter("title", title)
                if (artist.isNotBlank()) b.addQueryParameter("artist", artist)
                if (path.isNotBlank()) b.addQueryParameter("path", path)
                b.build().toString()
            }
            val response = JSONObject(call(request(url).get().build()))
            TvLyricsResponse(
                found = response.optBoolean("found", false),
                hasSync = response.optBoolean("has_sync", false),
                syncedText = response.optString("synced_text", ""),
                plainText = response.optString("plain_text", ""),
                title = response.optString("title", title),
                artist = response.optString("artist", artist)
            )
        } catch (e: Exception) {
            TvLyricsResponse(false, false, "", "")
        }
    }

    fun eventsRequest(sid: String): Request =
        request("$base/api/events".toHttpUrl().newBuilder().addQueryParameter("sid", sid).build().toString())
            .header("Accept", "text/event-stream").get().build()

    fun sendRadarHeartbeat(
        sid: String,
        username: String,
        isPlaying: Boolean,
        song: String = "",
        artist: String = "",
        path: String = "",
        timeSec: Long = 0,
        durationSec: Long = 0,
        volume: Float = 1.0f,
        mediaType: String = "audio"
    ): RadarReply? {
        return try {
            val model = android.os.Build.MODEL ?: "Android"
            val deviceName = if (BuildConfig.IS_TV_FLAVOR) "Kraken TV ($model)" else "Kraken Móvil ($model)"
            val url = "$base/status".toHttpUrl().newBuilder()
                .addQueryParameter("sid", sid)
                .addQueryParameter("user", username)
                .addQueryParameter("device_name", deviceName)
                .addQueryParameter("device_type", if (BuildConfig.IS_TV_FLAVOR) "tv" else "mobile")
                .addQueryParameter("is_playing", if (isPlaying) "true" else "false")
                .addQueryParameter("song", song)
                .addQueryParameter("artist", artist)
                .addQueryParameter("path", path)
                .addQueryParameter("time", timeSec.toString())
                .addQueryParameter("duration", durationSec.toString())
                .addQueryParameter("volume", String.format(java.util.Locale.US, "%.2f", volume))
                .addQueryParameter("media_type", mediaType)
                .build()
            val data = JSONObject(call(request(url.toString()).get().build()))
            val commands = mutableListOf<RemoteCommand>()
            val cmdsArray = data.optJSONArray("remote_commands")
            if (cmdsArray != null) {
                for (i in 0 until cmdsArray.length()) {
                    val cmdObj = cmdsArray.optJSONObject(i) ?: continue
                    val act = cmdObj.optString("action")
                    if (act.isNotBlank()) {
                        commands += RemoteCommand(act, cmdObj.optString("from_name", "Alguien"), cmdObj.optString("from_email", ""))
                    }
                }
            } else {
                val singleAct = data.optString("remote_command")
                if (singleAct.isNotBlank()) {
                    commands += RemoteCommand(singleAct, data.optString("from_name", "Alguien"))
                }
            }
            RadarReply(commands, parseRooms(data.optJSONArray("watch_party_rooms")))
        } catch (e: Exception) {
            null
        }
    }

    private fun parseRooms(arr: org.json.JSONArray?): List<CinemaRoom> =
        (0 until (arr?.length() ?: 0)).mapNotNull { arr!!.optJSONObject(it)?.let(CinemaRoom::parse) }

    /** POST a la API de salas; lanza el mensaje de error del servidor si lo rechaza. */
    private fun roomCall(action: String, body: JSONObject): JSONObject =
        JSONObject(call(request("$base/api/watch-party/$action", masterPin = true)
            .post(body.put("sid", SessionStore.radarSessionId(context)).toString().toRequestBody(jsonType)).build()))

    private fun displayName() = SessionStore.email(context)?.substringBefore('@')?.ifBlank { null } ?: "Kraken TV"

    fun createRoom(mediaId: Int, path: String, title: String, hlsSid: String, quality: String, audioTrack: Int,
                   timeSec: Double, playing: Boolean, hostOnly: Boolean, guestAccess: Boolean, isPrivate: Boolean): CinemaRoom {
        val body = JSONObject().put("host_sid", SessionStore.radarSessionId(context)).put("mode", "room")
            .put("host_name", displayName()).put("path", path).put("title", title).put("hls_sid", hlsSid)
            .put("quality", quality).put("audio_track", audioTrack).put("time", timeSec).put("is_playing", playing)
            .put("host_only_control", hostOnly).put("is_private", isPrivate).put("guest_access", guestAccess)
        if (mediaId > 0) body.put("media_id", mediaId)
        return CinemaRoom.parse(roomCall("create", body).getJSONObject("room")) ?: throw IOException("El servidor no devolvió la sala")
    }

    fun joinRoom(roomId: String = "", code: String = ""): CinemaRoom {
        val body = JSONObject().put("name", displayName())
        if (roomId.isNotBlank()) body.put("room_id", roomId)
        if (code.isNotBlank()) body.put("room_code", code)
        return CinemaRoom.parse(roomCall("join", body).getJSONObject("room")) ?: throw IOException("La sala ya no está activa")
    }

    fun leaveRoom(roomId: String) { runCatching { roomCall("leave", JSONObject().put("room_id", roomId)) } }

    fun roomControl(roomId: String, kind: String, extra: JSONObject = JSONObject()): JSONObject =
        roomCall("control", extra.put("room_id", roomId).put("kind", kind))

    fun resolve(url: String): String {
        val raw = url.trim()
        val targetBase: String
        val relativePart: String

        if (raw.startsWith("http://", true) || raw.startsWith("https://", true)) {
            val schemeEnd = raw.indexOf("://") + 3
            val slashIdx = raw.indexOf('/', schemeEnd)
            if (slashIdx < 0) return raw
            targetBase = raw.substring(0, slashIdx)
            relativePart = raw.substring(slashIdx)
        } else {
            targetBase = base.trimEnd('/')
            relativePart = raw
        }

        val qIdx = relativePart.indexOf('?')
        val pathPart = if (qIdx >= 0) relativePart.substring(0, qIdx) else relativePart
        val queryPart = if (qIdx >= 0) relativePart.substring(qIdx + 1) else null

        val builder = targetBase.toHttpUrl().newBuilder()
        pathPart.trimStart('/').split('/').filter { it.isNotEmpty() }.forEach { seg ->
            val decodedSeg = try {
                java.net.URLDecoder.decode(seg, "UTF-8")
            } catch (_: Exception) {
                seg
            }
            builder.addPathSegment(decodedSeg)
        }
        if (!queryPart.isNullOrBlank()) {
            builder.encodedQuery(queryPart)
        }
        return builder.build().toString()
    }

    fun glideModel(rawUrlOrPath: String): com.bumptech.glide.load.model.GlideUrl {
        val resolved = resolve(rawUrlOrPath)
        val headers = com.bumptech.glide.load.model.LazyHeaders.Builder().apply {
            SessionStore.token(context)?.takeIf { it.isNotBlank() }?.let {
                addHeader("Authorization", "Bearer $it")
            }
            SessionStore.masterPin(context)?.takeIf { it.isNotBlank() }?.let {
                addHeader("X-Master-Pin", it)
            }
        }.build()
        return com.bumptech.glide.load.model.GlideUrl(resolved, headers)
    }

    /** Filas de colecciones (países, directores, sagas, temas y épocas), sin sus títulos. */
    fun fetchCollections(kidMode: Boolean): List<TvCollectionGroup> {
        val url = "${base.trimEnd('/')}/api/tv/collections".toHttpUrl().newBuilder().apply { if (kidMode) addQueryParameter("kid", "1") }.build()
        val groups = JSONObject(call(request(url.toString()).get().build())).optJSONArray("groups") ?: return emptyList()
        return (0 until groups.length()).map { groups.getJSONObject(it) }.map { g ->
            val items = g.optJSONArray("items") ?: JSONArray()
            TvCollectionGroup(g.optString("id"), g.optString("title"), (0 until items.length()).map { collectionCard(items.getJSONObject(it)) })
        }
    }

    private fun collectionCard(o: JSONObject): TvCollectionCard {
        fun text(key: String) = o.optString(key).takeIf { it.isNotBlank() && it != "null" }
        return TvCollectionCard(o.optString("id"), o.optString("title"), o.optString("kind"), o.optInt("count"), text("flag"), text("poster"), text("backdrop"))
    }

    fun fetchCollection(card: TvCollectionCard, kidMode: Boolean): TvCineMix {
        val url = "${base.trimEnd('/')}/api/tv/collections".toHttpUrl().newBuilder().addQueryParameter("id", card.id)
            .apply { if (kidMode) addQueryParameter("kid", "1") }.build()
        val arr = JSONObject(call(request(url.toString()).get().build())).getJSONObject("collection").getJSONArray("items")
        return TvCineMix(card.id, card.title, "", card.kind, card.count, card.backdrop, mixVideos(arr))
    }

    fun fetchCineMixes(genre: String = ""): List<TvCineMix> {
        val urlBuilder = "${base.trimEnd('/')}/api/tv/cine-mixes".toHttpUrl().newBuilder()
        if (genre.isNotBlank()) urlBuilder.addQueryParameter("genre", genre)
        val body = call(request(urlBuilder.build().toString()).get().build())
        val data = JSONObject(body)
        val arr = data.optJSONArray("mixes") ?: JSONArray()
        val mixes = mutableListOf<TvCineMix>()
        for (i in 0 until arr.length()) {
            val m = arr.optJSONObject(i) ?: continue
            val videos = mixVideos(m.optJSONArray("items") ?: JSONArray())
            mixes += TvCineMix(
                id = m.optString("id", ""),
                title = m.optString("title", ""),
                icon = m.optString("icon", "🎬"),
                kind = m.optString("kind", "theme"),
                count = m.optInt("count", videos.size),
                backdrop = m.optString("backdrop").takeIf { b -> b.isNotBlank() && b != "null" },
                items = videos
            )
        }
        return mixes
    }

    private fun mixVideos(items: JSONArray): List<TvVideo> {
        val videos = mutableListOf<TvVideo>()
        for (j in 0 until items.length()) {
            val it = items.optJSONObject(j) ?: continue
            videos += TvVideo(
                id = it.optInt("id", 0),
                title = it.optString("title", ""),
                path = it.optString("path", ""),
                poster = it.optString("poster").takeIf { p -> p.isNotBlank() && p != "null" },
                category = if (it.optBoolean("is_series", false)) "Series" else "Películas",
                year = it.opt("year")?.toString()?.takeIf { y -> y != "null" && y.isNotBlank() },
                adult = false,
                kind = it.optString("kind", if (it.optBoolean("is_series", false)) "series" else "movie"),
                voteAverage = it.optDouble("rating", 0.0).takeIf { v -> !v.isNaN() && v > 0.0 }
            )
        }
        return videos
    }

    fun fetchSynapse(
        vibes: List<String> = emptyList(),
        ingredients: List<String> = emptyList(),
        formats: List<String> = emptyList(),
        affinities: List<String> = emptyList(),
        seed: Int = 0,
        kidMode: Boolean = false
    ): List<TvSynapseMatch> {
        val payload = JSONObject().apply {
            put("vibe", JSONArray(vibes))
            put("ingredients", JSONArray(ingredients))
            put("format", JSONArray(formats))
            put("affinity", JSONArray(affinities))
            put("seed", seed)
            if (kidMode) put("kid", true)
        }
        val reqBody = payload.toString().toRequestBody("application/json; charset=utf-8".toMediaType())
        val suffix = if (kidMode) "?kid=1" else ""
        val body = call(request("${base.trimEnd('/')}/api/tv/synapse$suffix", masterPin = true).post(reqBody).build())
        val data = JSONObject(body)
        val arr = data.optJSONArray("results") ?: JSONArray()
        val results = mutableListOf<TvSynapseMatch>()
        for (i in 0 until arr.length()) {
            val it = arr.optJSONObject(i) ?: continue
            val rArr = it.optJSONArray("reasons") ?: JSONArray()
            val reasons = mutableListOf<String>()
            for (r in 0 until rArr.length()) {
                val txt = rArr.optString(r)
                if (txt.isNotBlank()) reasons += txt
            }
            val video = TvVideo(
                id = it.optInt("id", 0),
                title = it.optString("title", ""),
                path = it.optString("path", ""),
                poster = it.optString("poster").takeIf { p -> p.isNotBlank() && p != "null" },
                category = if (it.optBoolean("is_series", false)) "Series" else "Películas",
                year = it.opt("year")?.toString()?.takeIf { y -> y != "null" && y.isNotBlank() },
                adult = false,
                kind = it.optString("kind", if (it.optBoolean("is_series", false)) "series" else "movie"),
                voteAverage = it.optDouble("rating", 0.0).takeIf { v -> !v.isNaN() && v > 0.0 }
            )
            results += TvSynapseMatch(
                video = video,
                affinityPct = it.optInt("affinity_pct", 88),
                reasons = reasons,
                overview = it.optString("overview").takeIf { o -> o.isNotBlank() && o != "null" }
            )
        }
        return results
    }

    fun watchlistKeys(): Set<String> {
        val data = JSONObject(call(request("${base.trimEnd('/')}/api/tv/watchlist").get().build()))
        val arr = data.optJSONArray("keys") ?: return emptySet()
        val out = mutableSetOf<String>()
        for (i in 0 until arr.length()) {
            val k = arr.optString(i).replace('\\', '/').trim().trimEnd('/')
            if (k.isNotBlank()) out += k
        }
        return out
    }

    fun toggleWatchlist(itemKey: String, mediaPath: String): Boolean {
        val payload = JSONObject()
            .put("item_key", itemKey)
            .put("media_path", mediaPath)
        val reqBody = payload.toString().toRequestBody(jsonType)
        val body = call(request("${base.trimEnd('/')}/api/tv/watchlist/toggle").post(reqBody).build())
        val data = JSONObject(body)
        return data.optBoolean("in_watchlist", false)
    }
}
