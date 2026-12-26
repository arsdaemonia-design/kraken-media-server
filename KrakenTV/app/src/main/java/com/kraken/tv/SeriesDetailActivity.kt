package com.kraken.tv

import android.content.Context
import android.content.Intent
import android.graphics.Color
import android.graphics.drawable.GradientDrawable
import android.os.Bundle
import android.view.Gravity
import android.view.LayoutInflater
import android.view.View
import android.view.ViewGroup
import android.widget.ImageView
import android.widget.LinearLayout
import android.widget.ProgressBar
import android.widget.TextView
import android.widget.Toast
import androidx.activity.result.contract.ActivityResultContracts
import androidx.fragment.app.FragmentActivity
import androidx.recyclerview.widget.LinearLayoutManager
import androidx.recyclerview.widget.RecyclerView
import com.bumptech.glide.Glide
import com.bumptech.glide.load.DecodeFormat
import com.bumptech.glide.request.RequestOptions
import java.net.URLEncoder
import java.util.Locale
import java.util.concurrent.Executors

/**
 * Modern Fullscreen Netflix/Plex-style Series Detail Screen for Android TV.
 * Displays backdrop, synopsis, metadata, "Continuar viendo" resume button,
 * horizontal seasons selector, and 16:9 episode cards rail with watched progress.
 */
class SeriesDetailActivity : FragmentActivity() {

    companion object {
        fun launch(context: Context, video: TvVideo) {
            val intent = Intent(context, SeriesDetailActivity::class.java).apply {
                putExtra("series_path", video.path)
                putExtra("series_title", video.title)
                putExtra("series_id", video.id)
                putExtra("series_tmdb_id", video.tmdbId)
                putExtra("series_poster", video.poster)
                putExtra("series_year", video.year)
            }
            context.startActivity(intent)
        }
    }

    private val executor = Executors.newFixedThreadPool(2)
    private lateinit var api: KrakenApi

    private var seriesPath: String = ""
    private var seriesTmdbId: Int = 0
    private var seriesTitleFallback: String = ""
    private var seriesPoster: String? = null
    private var seriesYearFallback: String? = null

    private var seriesDetail: TvSeriesDetail? = null
    private var selectedSeason: String = ""

    // Views
    private lateinit var backdropImage: ImageView
    private lateinit var seriesTitleView: TextView
    private lateinit var metaInfoView: TextView
    private lateinit var genresContainer: LinearLayout
    private lateinit var seriesOverviewView: TextView
    private lateinit var btnResume: TextView
    private lateinit var btnAudio: RoundIconButton
    private lateinit var btnShuffle: RoundIconButton
    private lateinit var btnWatchlist: RoundIconButton
    private var audioTracks: List<AudioTrack> = emptyList()
    private var selectedAudio: AudioTrack? = null
    private var audioTracksFor = -1
    private var inWatchlist = false
    private lateinit var seasonsRecycler: RecyclerView
    private lateinit var episodesRecycler: RecyclerView
    private lateinit var loadingIndicator: ProgressBar

    private lateinit var seasonAdapter: SeasonPillAdapter
    private lateinit var episodeAdapter: EpisodeRailAdapter

    private val playerLauncher = registerForActivityResult(ActivityResultContracts.StartActivityForResult()) {
        // onResume ya vuelve a pedir el progreso.
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(R.layout.activity_series_detail)
        api = KrakenApi(this)

        seriesPath = intent.getStringExtra("series_path").orEmpty()
        seriesTmdbId = intent.getIntExtra("series_tmdb_id", 0)
        seriesTitleFallback = intent.getStringExtra("series_title").orEmpty()
        seriesPoster = intent.getStringExtra("series_poster")
        seriesYearFallback = intent.getStringExtra("series_year")

        if (seriesPath.isBlank()) {
            Toast.makeText(this, "Ruta de serie no válida", Toast.LENGTH_SHORT).show()
            finish()
            return
        }

        bindViews()
        setupAdapters()
        setupListeners()

        // Populate fallback UI while loading
        seriesTitleView.text = seriesTitleFallback.ifBlank { seriesPath.substringAfterLast('/') }
        if (!seriesPoster.isNullOrBlank()) {
            val posterUrl = if (seriesPoster!!.startsWith("http")) seriesPoster!! else api.resolve("/caratula/${encodePath(seriesPoster!!)}")
            Glide.with(this).load(posterUrl)
                .apply(RequestOptions().format(DecodeFormat.PREFER_RGB_565))
                .into(backdropImage)
        }

        loadSeries(silent = false)
    }

    override fun onResume() {
        super.onResume()
        if (seriesDetail != null) {
            loadSeries(silent = true)
        }
    }

    private fun bindViews() {
        backdropImage = findViewById(R.id.series_backdrop)
        seriesTitleView = findViewById(R.id.series_title)
        metaInfoView = findViewById(R.id.meta_info)
        genresContainer = findViewById(R.id.genres_container)
        seriesOverviewView = findViewById(R.id.series_overview)
        btnResume = findViewById(R.id.btn_resume)
        btnAudio = findViewById(R.id.btn_audio)
        btnWatchlist = findViewById(R.id.btn_watchlist)
        btnShuffle = findViewById(R.id.btn_shuffle)
        seasonsRecycler = findViewById(R.id.seasons_recycler)
        episodesRecycler = findViewById(R.id.episodes_recycler)
        loadingIndicator = findViewById(R.id.loading_indicator)
    }

    private fun setupAdapters() {
        seasonAdapter = SeasonPillAdapter { season ->
            onSeasonSelected(season)
        }
        seasonsRecycler.layoutManager = LinearLayoutManager(this, LinearLayoutManager.HORIZONTAL, false)
        seasonsRecycler.adapter = seasonAdapter
        seasonsRecycler.itemAnimator = null

        episodeAdapter = EpisodeRailAdapter(api) { episode ->
            playEpisode(episode)
        }
        episodesRecycler.layoutManager = LinearLayoutManager(this, LinearLayoutManager.HORIZONTAL, false)
        episodesRecycler.adapter = episodeAdapter
        episodesRecycler.itemAnimator = null
    }

    private fun setupListeners() {
        btnResume.setOnClickListener {
            val resumeEp = seriesDetail?.resumeEpisode ?: seriesDetail?.seasons?.values?.firstOrNull()?.firstOrNull()
            if (resumeEp != null) {
                playEpisode(resumeEp)
            } else {
                Toast.makeText(this, "No hay episodios disponibles", Toast.LENGTH_SHORT).show()
            }
        }

        btnShuffle.setOnClickListener {
            val allEpisodes = seriesDetail?.seasons?.values?.flatten().orEmpty()
            if (allEpisodes.isNotEmpty()) {
                val randomEp = allEpisodes.random()
                Toast.makeText(this, "Episodio al azar: ${randomEp.title}", Toast.LENGTH_SHORT).show()
                playEpisode(randomEp)
            } else {
                Toast.makeText(this, "No hay episodios disponibles", Toast.LENGTH_SHORT).show()
            }
        }

        btnAudio.setOnClickListener {
            SidePanel(this, "Audio") {
                option("Automático", "El idioma principal de cada episodio", selected = selectedAudio == null) { pickAudio(null); dismiss() }
                audioTracks.forEach { t -> option(trackName(t), selected = selectedAudio?.index == t.index) { pickAudio(t); dismiss() } }
            }.show()
        }
        val key = TvVideo(0, "", seriesPath, null, "", null, false, kind = "series").watchlistKey()
        btnWatchlist.setOnClickListener {
            executor.execute {
                val added = runCatching { api.toggleWatchlist(key, seriesPath) }.getOrNull()
                runOnUiThread {
                    if (added == null) Toast.makeText(this, "No se pudo actualizar Por ver", Toast.LENGTH_SHORT).show()
                    else paintWatchlist(added)
                }
            }
        }
        executor.execute {
            val keys = runCatching { api.watchlistKeys() }.getOrDefault(emptySet())
            runOnUiThread { paintWatchlist(key in keys || seriesPath in keys) }
        }
        TvUi.clampRowFocus(btnResume, btnWatchlist)
        btnResume.setOnFocusChangeListener { v, f -> v.animate().scaleX(if (f) 1.05f else 1f).scaleY(if (f) 1.05f else 1f).setDuration(120).start() }
    }

    private fun trackName(t: AudioTrack) = t.title.ifBlank { t.language.uppercase(Locale.ROOT) }

    private fun pickAudio(track: AudioTrack?) {
        selectedAudio = track
        btnAudio.set(R.drawable.ic_tv_audio, track?.let { trackName(it).substringBefore(" (").take(14) } ?: "Audio")
        btnAudio.accented = track != null
    }

    private fun paintWatchlist(added: Boolean) {
        inWatchlist = added
        btnWatchlist.set(if (added) R.drawable.ic_tv_check else R.drawable.ic_tv_plus, "Por ver")
        btnWatchlist.accented = added
    }

    private fun loadAudioTracks(episode: TvEpisode?) {
        if (episode == null || episode.id <= 0 || audioTracksFor == episode.id) return
        audioTracksFor = episode.id
        executor.execute {
            val found = api.getMediaTracks(episode.id)
            runOnUiThread {
                audioTracks = found
                btnAudio.visibility = if (found.size > 1) View.VISIBLE else View.GONE
            }
        }
    }

    private fun loadSeries(silent: Boolean) {
        if (!silent) loadingIndicator.visibility = View.VISIBLE
        executor.execute {
            try {
                val detail = api.fetchSeriesDetail(seriesPath, seriesTmdbId)
                runOnUiThread {
                    if (isFinishing || isDestroyed) return@runOnUiThread
                    loadingIndicator.visibility = View.GONE
                    applySeriesDetail(detail, preserveSeason = silent)
                }
            } catch (e: Exception) {
                runOnUiThread {
                    if (isFinishing || isDestroyed) return@runOnUiThread
                    loadingIndicator.visibility = View.GONE
                    if (!silent) {
                        Toast.makeText(this@SeriesDetailActivity, "Error al cargar serie: ${e.message}", Toast.LENGTH_LONG).show()
                    }
                }
            }
        }
    }

    private fun applySeriesDetail(detail: TvSeriesDetail, preserveSeason: Boolean) {
        seriesDetail = detail

        // Title
        seriesTitleView.text = detail.title.ifBlank { seriesTitleFallback }

        // Backdrop
        val bgUrl = detail.backdropUrl
            ?: detail.poster?.let { if (it.startsWith("http")) it else api.resolve("/caratula/${encodePath(it)}") }
            ?: seriesPoster?.let { if (it.startsWith("http")) it else api.resolve("/caratula/${encodePath(it)}") }

        if (!bgUrl.isNullOrBlank()) {
            Glide.with(this).load(bgUrl)
                .apply(RequestOptions().format(DecodeFormat.PREFER_RGB_565).dontAnimate())
                .into(backdropImage)
        }

        // Meta info
        val year = detail.year ?: seriesYearFallback ?: ""
        val seasonCount = detail.seasons.size
        val totalEpisodes = detail.seasons.values.sumOf { it.size }
        val seasonLabel = if (seasonCount == 1) "1 temporada" else "$seasonCount temporadas"
        val episodeLabel = if (totalEpisodes == 1) "1 episodio" else "$totalEpisodes episodios"
        val metaParts = listOf(year, seasonLabel, episodeLabel).filter { it.isNotBlank() }
        metaInfoView.text = metaParts.joinToString("  ·  ")

        // Genres
        genresContainer.removeAllViews()
        val density = resources.displayMetrics.density
        detail.genres.take(3).forEach { genre ->
            val badge = TextView(this).apply {
                text = genreLabel(genre)
                textSize = 11f
                setTextColor(0xFFD1D5DB.toInt())
                setPadding((8 * density).toInt(), (3 * density).toInt(), (8 * density).toInt(), (3 * density).toInt())
                background = GradientDrawable().apply {
                    setColor(0x26FFFFFF)
                    cornerRadius = 10f * density
                    setStroke(1, 0x33FFFFFF)
                }
                layoutParams = LinearLayout.LayoutParams(-2, -2).apply {
                    marginEnd = (6 * density).toInt()
                }
            }
            genresContainer.addView(badge)
        }

        // Overview
        if (!detail.overview.isNullOrBlank()) {
            seriesOverviewView.text = detail.overview
            seriesOverviewView.visibility = View.VISIBLE
        } else {
            seriesOverviewView.visibility = View.GONE
        }

        // Resume Button Configuration
        val resume = detail.resumeEpisode
        if (resume != null && resume.resumeSeconds > 0L) {
            val epNumberStr = resume.episodeNumber?.let { "E$it" } ?: ""
            val seasonStr = resume.season.replace("Temporada", "T").trim()
            val badge = listOf(seasonStr, epNumberStr).filter { it.isNotBlank() }.joinToString(":")

            btnResume.text = listOf("Continuar", badge, formatTime(resume.resumeSeconds)).filter { it.isNotBlank() }.joinToString(" · ")
        } else {
            btnResume.text = if (resume != null && resume.id != detail.seasons.values.firstOrNull()?.firstOrNull()?.id) "Ver siguiente episodio" else "Ver primer episodio"
        }
        loadAudioTracks(resume ?: detail.seasons.values.firstOrNull()?.firstOrNull())

        // Seasons Setup
        val seasonNames = detail.seasons.keys.toList()
        if (seasonNames.isNotEmpty()) {
            if (!preserveSeason || selectedSeason !in seasonNames) {
                selectedSeason = resume?.season?.takeIf { it in seasonNames } ?: seasonNames.first()
            }
            seasonAdapter.submit(seasonNames, selectedSeason)
            updateEpisodesForSeason(selectedSeason, keepPlace = preserveSeason)
            if (!preserveSeason) {
                val at = detail.seasons[selectedSeason].orEmpty().indexOfFirst { it.id == resume?.id }
                if (at > 0) episodesRecycler.scrollToPosition(at)
            }
        }

        if (!preserveSeason) {
            btnResume.post { btnResume.requestFocus() }
        }
    }

    private fun onSeasonSelected(season: String) {
        if (selectedSeason == season) return
        selectedSeason = season
        seasonAdapter.setSelected(season)
        updateEpisodesForSeason(season)
    }

    private fun updateEpisodesForSeason(season: String, keepPlace: Boolean = false) {
        val episodes = seriesDetail?.seasons?.get(season).orEmpty()
        episodeAdapter.seriesTitle = seriesTitleView.text.toString()
        episodeAdapter.submit(episodes)
        if (!keepPlace) episodesRecycler.scrollToPosition(0)
    }

    private fun playEpisode(episode: TvEpisode) {
        val video = TvVideo(
            id = episode.id,
            title = episode.title,
            path = episode.path,
            poster = episode.thumbnail ?: episode.poster ?: seriesPoster,
            category = episode.season,
            year = seriesDetail?.year ?: seriesYearFallback,
            adult = false,
            kind = "series",
            progressSeconds = episode.progressSeconds,
            durationSeconds = episode.durationSeconds
        )

        Toast.makeText(this, "Preparando ${episode.title}…", Toast.LENGTH_SHORT).show()
        executor.execute {
            try {
                val qual = SessionStore.videoQuality(this@SeriesDetailActivity)
                val playback = api.startPlayback(video, startSeconds = episode.resumeSeconds, audioTrack = selectedAudio?.index, forceHls = qual != "original" || (selectedAudio?.index ?: 0) > 0, quality = qual)
                val intent = PlayerActivity.videoIntent(this@SeriesDetailActivity, playback, video, episode.resumeSeconds)
                runOnUiThread { playerLauncher.launch(intent) }
            } catch (e: Exception) {
                runOnUiThread {
                    Toast.makeText(this@SeriesDetailActivity, e.message ?: "No se pudo iniciar la reproducción", Toast.LENGTH_LONG).show()
                }
            }
        }
    }

    private fun formatTime(seconds: Long): String {
        val mins = seconds / 60
        val secs = seconds % 60
        return String.format(Locale.US, "%02d:%02d", mins, secs)
    }

    private fun encodePath(path: String): String = path.trim('/').split('/').joinToString("/") {
        URLEncoder.encode(it, "UTF-8").replace("+", "%20")
    }
}

/**
 * Adapter for Horizontal Season selector pills
 */
private class SeasonPillAdapter(
    private val onSeasonClicked: (String) -> Unit
) : RecyclerView.Adapter<SeasonPillAdapter.SeasonHolder>() {

    private val items = mutableListOf<String>()
    private var selectedSeason: String = ""

    fun submit(seasons: List<String>, active: String) {
        if (items == seasons) { if (active != selectedSeason) setSelected(active); return }
        items.clear()
        items.addAll(seasons)
        selectedSeason = active
        notifyDataSetChanged()
    }

    fun setSelected(season: String) {
        val prevIndex = items.indexOf(selectedSeason)
        selectedSeason = season
        val newIndex = items.indexOf(season)
        if (prevIndex >= 0) notifyItemChanged(prevIndex)
        if (newIndex >= 0) notifyItemChanged(newIndex)
    }

    override fun getItemCount(): Int = items.size

    override fun onCreateViewHolder(parent: ViewGroup, viewType: Int): SeasonHolder {
        val view = LayoutInflater.from(parent.context).inflate(R.layout.item_series_season_pill, parent, false)
        return SeasonHolder(view as TextView)
    }

    override fun onBindViewHolder(holder: SeasonHolder, position: Int) {
        val season = items[position]
        val isSelected = season == selectedSeason

        holder.pill.text = season
        holder.pill.isSelected = isSelected

        holder.pill.setOnClickListener {
            onSeasonClicked(season)
        }

        holder.pill.setOnFocusChangeListener { view, focused ->
            if (focused && !view.isSelected) {
                onSeasonClicked(season)
            }
        }
    }

    class SeasonHolder(val pill: TextView) : RecyclerView.ViewHolder(pill)
}

/**
 * Adapter for Horizontal 16:9 Episode cards rail
 */
private class EpisodeRailAdapter(
    private val api: KrakenApi,
    private val onEpisodeClicked: (TvEpisode) -> Unit
) : RecyclerView.Adapter<EpisodeRailAdapter.EpisodeHolder>() {

    private val episodes = mutableListOf<TvEpisode>()
    var seriesTitle: String = ""

    // Con identificadores estables, al volver del reproductor el foco sigue en el mismo episodio.
    init { setHasStableIds(true) }

    override fun getItemId(position: Int) = episodes[position].path.hashCode().toLong()

    fun submit(newEpisodes: List<TvEpisode>) {
        if (episodes == newEpisodes) return
        episodes.clear()
        episodes.addAll(newEpisodes)
        notifyDataSetChanged()
    }

    override fun getItemCount(): Int = episodes.size

    override fun onCreateViewHolder(parent: ViewGroup, viewType: Int): EpisodeHolder {
        val view = LayoutInflater.from(parent.context).inflate(R.layout.item_series_episode_card, parent, false)
        view.clipToOutline = true
        return EpisodeHolder(view)
    }

    override fun onBindViewHolder(holder: EpisodeHolder, position: Int) {
        val episode = episodes[position]

        // Title: prepend episode number if available and not in title
        val epNumStr = episode.episodeNumber?.let { "$it. " } ?: "${position + 1}. "
        val shortTitle = episodeShortTitle(episode.title, seriesTitle)
        val displayTitle = if (shortTitle.matches(Regex("^(\\d+\\.|Episodio\\b).*", RegexOption.IGNORE_CASE))) shortTitle else "$epNumStr$shortTitle"
        holder.titleView.text = displayTitle
        // La temporada ya está marcada en las pestañas de arriba.
        holder.subtextView.visibility = View.GONE

        // Badge: E01, E02...
        val badgeText = episode.episodeNumber?.let { String.format(Locale.US, "E%02d", it) }
            ?: String.format(Locale.US, "E%02d", position + 1)
        holder.badgeView.text = badgeText

        // Duration
        if (episode.durationSeconds > 0) {
            val mins = episode.durationSeconds / 60
            holder.durationView.text = if (mins > 0) "$mins min" else "${episode.durationSeconds}s"
            holder.durationView.visibility = View.VISIBLE
        } else {
            holder.durationView.visibility = View.GONE
        }

        // Progress & Watched Status
        if (episode.isFinished) {
            holder.watchedCheckView.visibility = View.VISIBLE
            holder.progressBar.visibility = View.GONE
        } else if (episode.progressSeconds > 0 && episode.durationSeconds > 0) {
            holder.watchedCheckView.visibility = View.GONE
            val percent = ((episode.progressSeconds * 100) / episode.durationSeconds).toInt().coerceIn(1, 99)
            holder.progressBar.progress = percent
            holder.progressBar.visibility = View.VISIBLE
            holder.subtextView.text = "Continuar en ${formatTime(episode.progressSeconds)}"
            holder.subtextView.visibility = View.VISIBLE
        } else {
            holder.watchedCheckView.visibility = View.GONE
            holder.progressBar.visibility = View.GONE
        }

        // Thumbnail loading
        val thumbPath = episode.thumbnail ?: episode.poster
        val thumbUrl = if (!thumbPath.isNullOrBlank()) {
            if (thumbPath.startsWith("http")) thumbPath else api.resolve(thumbPath)
        } else {
            api.resolve("/caratula/${encodePath(episode.path)}")
        }

        Glide.with(holder.thumbnailView)
            .load(thumbUrl)
            .apply(
                RequestOptions()
                    .override(320, 180)
                    .format(DecodeFormat.PREFER_RGB_565)
                    .centerCrop()
                    .dontAnimate()
                    .placeholder(R.drawable.poster_placeholder)
                    .error(R.drawable.poster_placeholder)
            )
            .into(holder.thumbnailView)

        holder.itemView.setOnClickListener {
            onEpisodeClicked(episode)
        }

        holder.itemView.setOnFocusChangeListener { v, focused ->
            v.animate().scaleX(if (focused) 1.04f else 1f).scaleY(if (focused) 1.04f else 1f).setDuration(130).start()
        }
    }

    override fun onViewRecycled(holder: EpisodeHolder) {
        Glide.with(holder.thumbnailView).clear(holder.thumbnailView)
        super.onViewRecycled(holder)
    }

    private fun formatTime(seconds: Long): String {
        val mins = seconds / 60
        val secs = seconds % 60
        return String.format(Locale.US, "%02d:%02d", mins, secs)
    }

    private fun encodePath(path: String): String = path.trim('/').split('/').joinToString("/") {
        URLEncoder.encode(it, "UTF-8").replace("+", "%20")
    }

    class EpisodeHolder(view: View) : RecyclerView.ViewHolder(view) {
        val thumbnailView: ImageView = view.findViewById(R.id.episode_thumbnail)
        val badgeView: TextView = view.findViewById(R.id.episode_badge)
        val durationView: TextView = view.findViewById(R.id.episode_duration)
        val watchedCheckView: TextView = view.findViewById(R.id.episode_watched_check)
        val progressBar: ProgressBar = view.findViewById(R.id.episode_progress)
        val titleView: TextView = view.findViewById(R.id.episode_title)
        val subtextView: TextView = view.findViewById(R.id.episode_subtext)
    }
}
