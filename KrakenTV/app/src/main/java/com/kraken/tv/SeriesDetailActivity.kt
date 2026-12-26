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
    private lateinit var btnBack: TextView
    private lateinit var seriesBadgeTop: TextView
    private lateinit var seriesTitleView: TextView
    private lateinit var metaInfoView: TextView
    private lateinit var genresContainer: LinearLayout
    private lateinit var seriesOverviewView: TextView
    private lateinit var btnResume: LinearLayout
    private lateinit var btnResumeIcon: TextView
    private lateinit var btnResumeTitle: TextView
    private lateinit var btnResumeSubtitle: TextView
    private lateinit var btnShuffle: LinearLayout
    private lateinit var seasonsRecycler: RecyclerView
    private lateinit var episodesRecycler: RecyclerView
    private lateinit var loadingIndicator: ProgressBar

    private lateinit var seasonAdapter: SeasonPillAdapter
    private lateinit var episodeAdapter: EpisodeRailAdapter

    private val playerLauncher = registerForActivityResult(ActivityResultContracts.StartActivityForResult()) {
        loadSeries(silent = true)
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
        btnBack = findViewById(R.id.btn_back)
        seriesBadgeTop = findViewById(R.id.series_badge_top)
        seriesTitleView = findViewById(R.id.series_title)
        metaInfoView = findViewById(R.id.meta_info)
        genresContainer = findViewById(R.id.genres_container)
        seriesOverviewView = findViewById(R.id.series_overview)
        btnResume = findViewById(R.id.btn_resume)
        btnResumeIcon = findViewById(R.id.btn_resume_icon)
        btnResumeTitle = findViewById(R.id.btn_resume_title)
        btnResumeSubtitle = findViewById(R.id.btn_resume_subtitle)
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

        episodeAdapter = EpisodeRailAdapter(api) { episode ->
            playEpisode(episode)
        }
        episodesRecycler.layoutManager = LinearLayoutManager(this, LinearLayoutManager.HORIZONTAL, false)
        episodesRecycler.adapter = episodeAdapter
    }

    private fun setupListeners() {
        btnBack.setOnClickListener { finish() }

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
                Toast.makeText(this, "🔀 Episodio aleatorio: ${randomEp.title}", Toast.LENGTH_SHORT).show()
                playEpisode(randomEp)
            } else {
                Toast.makeText(this, "No hay episodios disponibles", Toast.LENGTH_SHORT).show()
            }
        }

        // Focus styling
        btnResume.setOnFocusChangeListener { v, hasFocus ->
            v.scaleX = if (hasFocus) 1.04f else 1.0f
            v.scaleY = if (hasFocus) 1.04f else 1.0f
        }
        btnShuffle.setOnFocusChangeListener { v, hasFocus ->
            v.scaleX = if (hasFocus) 1.04f else 1.0f
            v.scaleY = if (hasFocus) 1.04f else 1.0f
        }
        btnBack.setOnFocusChangeListener { v, hasFocus ->
            v.scaleX = if (hasFocus) 1.04f else 1.0f
            v.scaleY = if (hasFocus) 1.04f else 1.0f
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
        val seasonLabel = if (seasonCount == 1) "1 Temporada" else "$seasonCount Temporadas"
        val episodeLabel = if (totalEpisodes == 1) "1 Episodio" else "$totalEpisodes Episodios"
        val metaParts = listOf(year, seasonLabel, episodeLabel).filter { it.isNotBlank() }
        metaInfoView.text = metaParts.joinToString("  ·  ")

        // Genres
        genresContainer.removeAllViews()
        val density = resources.displayMetrics.density
        detail.genres.take(3).forEach { genre ->
            val badge = TextView(this).apply {
                text = genre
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
        if (resume != null && resume.progressSeconds > 0L) {
            val progressPercent = if (resume.durationSeconds > 0) {
                ((resume.progressSeconds * 100) / resume.durationSeconds).coerceIn(1, 99)
            } else 0
            val epNumberStr = resume.episodeNumber?.let { "E$it" } ?: ""
            val seasonStr = resume.season.replace("Temporada", "T").trim()
            val badge = listOf(seasonStr, epNumberStr).filter { it.isNotBlank() }.joinToString(":")

            btnResumeTitle.text = if (badge.isNotBlank()) "Continuar viendo $badge" else "Continuar viendo"
            val timeFormatted = formatTime(resume.progressSeconds)
            btnResumeSubtitle.text = if (progressPercent > 0) "$timeFormatted ($progressPercent%)" else timeFormatted
            btnResumeSubtitle.visibility = View.VISIBLE
        } else {
            val firstEp = detail.seasons.values.firstOrNull()?.firstOrNull()
            btnResumeTitle.text = if (firstEp != null) "Ver primer episodio" else "Ver ahora"
            btnResumeSubtitle.text = firstEp?.title ?: ""
            btnResumeSubtitle.visibility = if (firstEp != null) View.VISIBLE else View.GONE
        }

        // Seasons Setup
        val seasonNames = detail.seasons.keys.toList()
        if (seasonNames.isNotEmpty()) {
            if (!preserveSeason || selectedSeason !in seasonNames) {
                selectedSeason = resume?.season?.takeIf { it in seasonNames } ?: seasonNames.first()
            }
            seasonAdapter.submit(seasonNames, selectedSeason)
            updateEpisodesForSeason(selectedSeason)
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

    private fun updateEpisodesForSeason(season: String) {
        val episodes = seriesDetail?.seasons?.get(season).orEmpty()
        episodeAdapter.submit(episodes)
        episodesRecycler.scrollToPosition(0)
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

        Toast.makeText(this, "🍿 Preparando ${episode.title}…", Toast.LENGTH_SHORT).show()
        executor.execute {
            try {
                val qual = SessionStore.videoQuality(this@SeriesDetailActivity)
                val playback = api.startPlayback(video, startSeconds = episode.progressSeconds, forceHls = qual != "original", quality = qual)
                val intent = Intent(this@SeriesDetailActivity, PlayerActivity::class.java).apply {
                    putExtra("url", playback.url)
                    putExtra("direct", playback.direct)
                    putExtra("virtual_vod", playback.virtualVod)
                    putExtra("quality", playback.quality)
                    putExtra("title", playback.title)
                    putExtra("media_id", playback.mediaId)
                    putExtra("path", episode.path)
                    putExtra("sid", playback.sessionId)
                    putExtra("token", playback.token)
                    putExtra("resume_seconds", episode.progressSeconds)
                    putExtra("duration_seconds", playback.durationSeconds.takeIf { it > 0L } ?: episode.durationSeconds)
                    putExtra("start_offset_seconds", playback.startOffsetSeconds)
                    putExtra("audio_mode", false)
                    putExtra("subtitles", playback.subtitleTracks.joinToString("\n") { listOf(it.url, it.language, it.title, it.mime).joinToString("\t") })
                    putExtra("audio_tracks", playback.audioTracks.joinToString("\n") { listOf(it.index, it.language, it.title).joinToString("\t") })
                    putExtra("selected_audio_track", playback.selectedAudioTrack)
                }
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
        holder.pill.setTextColor(if (isSelected) Color.WHITE else 0xFFA1A1AA.toInt())

        holder.pill.setOnClickListener {
            onSeasonClicked(season)
        }

        holder.pill.setOnFocusChangeListener { view, focused ->
            view.scaleX = if (focused) 1.05f else 1.0f
            view.scaleY = if (focused) 1.05f else 1.0f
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

    fun submit(newEpisodes: List<TvEpisode>) {
        episodes.clear()
        episodes.addAll(newEpisodes)
        notifyDataSetChanged()
    }

    override fun getItemCount(): Int = episodes.size

    override fun onCreateViewHolder(parent: ViewGroup, viewType: Int): EpisodeHolder {
        val view = LayoutInflater.from(parent.context).inflate(R.layout.item_series_episode_card, parent, false)
        return EpisodeHolder(view)
    }

    override fun onBindViewHolder(holder: EpisodeHolder, position: Int) {
        val episode = episodes[position]

        // Title: prepend episode number if available and not in title
        val epNumStr = episode.episodeNumber?.let { "$it. " } ?: "${position + 1}. "
        val displayTitle = if (episode.title.startsWith(epNumStr) || episode.title.matches(Regex("^\\d+\\..*"))) {
            episode.title
        } else {
            "$epNumStr${episode.title}"
        }
        holder.titleView.text = displayTitle
        holder.subtextView.text = episode.season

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
            holder.subtextView.text = "${episode.season} · Continuar en ${formatTime(episode.progressSeconds)}"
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
            v.scaleX = if (focused) 1.04f else 1.0f
            v.scaleY = if (focused) 1.04f else 1.0f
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
