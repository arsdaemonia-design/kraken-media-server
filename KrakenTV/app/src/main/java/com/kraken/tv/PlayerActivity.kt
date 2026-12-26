package com.kraken.tv

import android.app.AlertDialog
import android.content.Intent
import android.net.Uri
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.view.KeyEvent
import android.view.View
import android.widget.ImageView
import android.widget.LinearLayout
import android.widget.ProgressBar
import android.widget.ScrollView
import android.widget.SeekBar
import android.widget.TextView
import androidx.appcompat.app.AppCompatActivity
import android.app.Dialog
import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.view.Gravity
import android.view.ViewGroup
import android.widget.FrameLayout
import android.widget.HorizontalScrollView
import androidx.media3.common.C
import androidx.media3.common.Tracks
import androidx.media3.common.TrackSelectionOverride
import androidx.media3.common.MediaItem
import androidx.media3.common.MediaMetadata
import androidx.media3.datasource.DefaultHttpDataSource
import androidx.media3.exoplayer.DefaultLoadControl
import androidx.media3.exoplayer.DefaultRenderersFactory
import androidx.media3.exoplayer.ExoPlayer
import androidx.media3.exoplayer.source.DefaultMediaSourceFactory
import androidx.media3.ui.PlayerView
import com.bumptech.glide.Glide
import com.bumptech.glide.load.model.GlideUrl
import com.bumptech.glide.load.model.LazyHeaders
import java.util.concurrent.Executors
import java.util.concurrent.atomic.AtomicBoolean
import java.util.regex.Pattern

data class LrcLine(val timeMs: Long, val text: String, var view: TextView? = null)

class PlayerActivity : AppCompatActivity(), RadarCommandListener {
    private lateinit var playerView: PlayerView
    private lateinit var audioArtwork: ImageView
    private lateinit var audioTitle: TextView
    private lateinit var audioSubtitle: TextView
    private var audioWaveform: WaveformVisualizerView? = null

    // Audio Controls & Timeline Views
    private lateinit var audioCurrentTime: TextView
    private lateinit var audioDuration: TextView
    private lateinit var audioProgress: SeekBar
    private lateinit var btnPrev: TextView
    private lateinit var btnRewind: TextView
    private lateinit var btnPlayPause: TextView
    private lateinit var btnForward: TextView
    private lateinit var btnNext: TextView
    private lateinit var btnLyrics: TextView
    private var isUserSeeking: Boolean = false
    private var fallbackTriggered: Boolean = false
    private var subtitleFallbackDone: Boolean = false

    // Lyrics & Karaoke Views
    private lateinit var lyricsPanel: View
    private lateinit var lyricsTypeBadge: TextView
    private lateinit var lyricsScroll: ScrollView
    private lateinit var lyricsContainer: LinearLayout
    private lateinit var lyricsEmpty: TextView
    private val parsedLyrics = mutableListOf<LrcLine>()
    private var activeLrcIndex = -1

    private var player: ExoPlayer? = null
    private val worker = Executors.newSingleThreadExecutor()
    private val progressInFlight = AtomicBoolean(false)
    private val handler = Handler(Looper.getMainLooper())
    private var stopped = false
    private var returningFromBackground = false
    private var resumePositionMs = 0L
    private var hlsStartOffsetMs = 0L
    private var knownDurationMs = 0L
    private var activeAudioIndex = 0
    private var activeQuality: String = "original"
    private var pendingRestoreSubtitleIndex: Int? = null

    private fun usesAbsoluteTimeline(): Boolean {
        return intent.getBooleanExtra("direct", false) || intent.getBooleanExtra("virtual_vod", false)
    }

    private fun currentRealVideoPositionMs(p: ExoPlayer): Long {
        val posMs = p.currentPosition.coerceAtLeast(0L)
        return if (usesAbsoluteTimeline()) posMs else (hlsStartOffsetMs + posMs)
    }

    private fun currentRealVideoDurationMs(p: ExoPlayer): Long {
        val playerDur = p.duration.coerceAtLeast(0L)
        val streamTotal = if (usesAbsoluteTimeline()) playerDur else (hlsStartOffsetMs + playerDur)
        return maxOf(knownDurationMs, streamTotal)
    }

    private val tickerRunnable = object : Runnable {
        override fun run() {
            val p = player
            if (!stopped && p != null) {
                val posMs = p.currentPosition.coerceAtLeast(0)
                val durMs = p.duration.coerceAtLeast(0)
                if (intent.getBooleanExtra("audio_mode", false)) {
                    updateAudioTimeline(posMs, durMs)
                    updateKaraokeSync(posMs)
                    TvRadarManager.updatePlaybackState(
                        TvPlaybackState(
                            isPlaying = p.isPlaying,
                            song = intent.getStringExtra("title").orEmpty(),
                            artist = intent.getStringExtra("audio_artist").orEmpty(),
                            path = intent.getStringExtra("audio_path").orEmpty(),
                            currentTimeSec = posMs / 1000,
                            durationSec = durMs / 1000,
                            volume = p.volume,
                            mediaType = "audio"
                        )
                    )
                } else {
                    val realPosMs = currentRealVideoPositionMs(p)
                    val realDurMs = currentRealVideoDurationMs(p)
                    TvRadarManager.updatePlaybackState(
                        TvPlaybackState(
                            isPlaying = p.isPlaying,
                            song = intent.getStringExtra("title").orEmpty(),
                            path = intent.getStringExtra("path").orEmpty(),
                            currentTimeSec = realPosMs / 1000,
                            durationSec = realDurMs / 1000,
                            volume = p.volume,
                            mediaType = "video"
                        )
                    )
                }
            }
            if (!stopped) handler.postDelayed(this, 100)
        }
    }

    private val progressSaver = object : Runnable {
        override fun run() {
            val p = player
            if (!stopped && p != null && (p.currentPosition > 0 || hlsStartOffsetMs > 0)) {
                val id = intent.getIntExtra("media_id", -1)
                val pos = currentRealVideoPositionMs(p) / 1000
                val duration = currentRealVideoDurationMs(p) / 1000
                if (id >= 0 && pos > 0 && progressInFlight.compareAndSet(false, true)) worker.execute {
                    try { KrakenApi(this@PlayerActivity).saveProgress(id, pos, duration) }
                    finally { progressInFlight.set(false) }
                }
            }
            if (!stopped) handler.postDelayed(this, 10_000)
        }
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val resumeSec = intent.getLongExtra("resume_seconds", 0L)
        if (resumeSec > 0L) {
            resumePositionMs = resumeSec * 1000L
        }
        val isDirect = intent.getBooleanExtra("direct", false)
        val isVirtualVod = intent.getBooleanExtra("virtual_vod", false)
        val startOffsetSec = intent.getLongExtra("start_offset_seconds", if (!isDirect && !isVirtualVod && resumeSec > 0L) resumeSec else 0L)
        hlsStartOffsetMs = if (isDirect || isVirtualVod) 0L else (startOffsetSec.coerceAtLeast(0L) * 1000L)
        knownDurationMs = intent.getLongExtra("duration_seconds", 0L).coerceAtLeast(0L) * 1000L
        activeAudioIndex = intent.getIntExtra("selected_audio_track", 0)
        activeQuality = intent.getStringExtra("quality")?.takeIf { it.isNotBlank() } ?: SessionStore.videoQuality(this)
        setContentView(R.layout.activity_player)
        playerView = findViewById(R.id.player_view)
        audioArtwork = findViewById(R.id.audio_artwork)
        audioTitle = findViewById(R.id.audio_title)
        audioSubtitle = findViewById(R.id.audio_subtitle)

        val isAudio = intent.getBooleanExtra("audio_mode", false)
        if (isAudio) {
            findViewById<View>(R.id.audio_info).visibility = View.VISIBLE
            audioArtwork.visibility = View.VISIBLE
            audioTitle.visibility = View.VISIBLE
            audioSubtitle.visibility = View.VISIBLE
            audioWaveform = findViewById(R.id.audio_waveform)

            // Timeline & Controls
            audioCurrentTime = findViewById(R.id.audio_current_time)
            audioDuration = findViewById(R.id.audio_duration)
            audioProgress = findViewById(R.id.audio_progress)
            btnPrev = findViewById(R.id.btn_prev)
            btnRewind = findViewById(R.id.btn_rewind)
            btnPlayPause = findViewById(R.id.btn_play_pause)
            btnForward = findViewById(R.id.btn_forward)
            btnNext = findViewById(R.id.btn_next)
            btnLyrics = findViewById(R.id.btn_lyrics)

            // Lyrics & Karaoke
            lyricsPanel = findViewById(R.id.lyrics_panel)
            lyricsTypeBadge = findViewById(R.id.lyrics_type_badge)
            lyricsScroll = findViewById(R.id.lyrics_scroll)
            lyricsContainer = findViewById(R.id.lyrics_container)
            lyricsEmpty = findViewById(R.id.lyrics_empty)

            setupAudioControls()
            loadCurrentTrackUi()
            loadLyrics(intent.getIntExtra("media_id", -1))
        }

        playerView.controllerShowTimeoutMs = 4_000
        playerView.controllerHideOnTouch = false
        // Usamos nuestro propio selector (solo pistas limpias del servidor) en lugar del botón CC nativo.
        playerView.setShowSubtitleButton(false)
        SubtitlePrefs.applyTo(playerView.subtitleView, this)
        videoTopActions = findViewById(R.id.video_top_actions)
        btnAudio = findViewById(R.id.btn_audio_tracks)
        btnSubs = findViewById(R.id.btn_subtitle_settings)
        btnQuality = findViewById(R.id.btn_video_quality)
        btnShareVideo = findViewById(R.id.btn_share_video)
        val isLocalOfflineFile = intent.getStringExtra("url").orEmpty().startsWith("file:")
        btnQuality.visibility = if (!isAudio && !isLocalOfflineFile) View.VISIBLE else View.GONE
        btnShareVideo.visibility = if (!isAudio && !BuildConfig.IS_TV_FLAVOR && !isLocalOfflineFile) View.VISIBLE else View.GONE
        updateQualityButtonLabel()
        btnAudio.setOnClickListener { showAudioTracks() }
        btnSubs.setOnClickListener { showSubtitleSettingsDialog() }
        btnQuality.setOnClickListener { showVideoQualityDialog() }
        btnShareVideo.setOnClickListener { shareCurrentVideoLink() }
        playerView.setControllerVisibilityListener(PlayerView.ControllerVisibilityListener { vis ->
            videoTopActions.visibility = if (vis == View.VISIBLE && !isAudio) View.VISIBLE else View.GONE
        })
        playerView.useController = !isAudio
        playerView.isFocusable = !isAudio
    }

    private fun setupAudioControls() {
        btnPlayPause.setOnClickListener { togglePlayPause() }
        btnRewind.setOnClickListener { seekRelative(-10_000) }
        btnForward.setOnClickListener { seekRelative(10_000) }
        btnPrev.setOnClickListener { playPreviousTrack() }
        btnNext.setOnClickListener { playNextTrack() }
        btnLyrics.setOnClickListener {
            lyricsPanel.visibility = if (lyricsPanel.visibility == View.VISIBLE) View.GONE else View.VISIBLE
        }
        audioProgress.setOnSeekBarChangeListener(object : SeekBar.OnSeekBarChangeListener {
            override fun onProgressChanged(seekBar: SeekBar?, progress: Int, fromUser: Boolean) {
                if (fromUser) {
                    val dur = player?.duration ?: 0L
                    if (dur > 0) {
                        val targetMs = (progress.toFloat() / 1000f * dur).toLong()
                        audioCurrentTime.text = formatTime(targetMs)
                    }
                }
            }

            override fun onStartTrackingTouch(seekBar: SeekBar?) {
                isUserSeeking = true
            }

            override fun onStopTrackingTouch(seekBar: SeekBar?) {
                val dur = player?.duration ?: 0L
                if (dur > 0 && seekBar != null) {
                    val targetMs = (seekBar.progress.toFloat() / 1000f * dur).toLong()
                    player?.seekTo(targetMs)
                }
                isUserSeeking = false
            }
        })
        btnPlayPause.requestFocus()
    }

    private fun loadCurrentTrackUi() {
        audioTitle.text = intent.getStringExtra("title").orEmpty()
        audioSubtitle.text = listOf(intent.getStringExtra("audio_artist"), intent.getStringExtra("audio_album"))
            .filterNotNull().filter(String::isNotBlank).joinToString(" · ")
        val coverUrl = intent.getStringExtra("audio_cover")
        if (!coverUrl.isNullOrBlank()) {
            val coverHeaders = LazyHeaders.Builder()
                .addHeader("Authorization", "Bearer ${SessionStore.token(this).orEmpty()}")
                .build()
            Glide.with(this).load(GlideUrl(coverUrl, coverHeaders))
                .placeholder(R.drawable.poster_placeholder).error(R.drawable.poster_placeholder)
                .into(audioArtwork)
        } else {
            audioArtwork.setImageResource(R.drawable.poster_placeholder)
        }
        btnPrev.alpha = if (PlayerQueue.hasPrevious()) 1.0f else 0.4f
        btnNext.alpha = if (PlayerQueue.hasNext()) 1.0f else 0.4f
    }

    private fun loadLyrics(mediaId: Int) {
        parsedLyrics.clear()
        activeLrcIndex = -1
        lyricsContainer.removeAllViews()
        lyricsContainer.addView(lyricsEmpty)
        lyricsEmpty.visibility = View.VISIBLE
        lyricsEmpty.text = "Buscando letra en Kraken…"
        lyricsTypeBadge.text = "Cargando…"

        val title = intent.getStringExtra("title").orEmpty()
        val artist = intent.getStringExtra("audio_artist").orEmpty()
        val path = intent.getStringExtra("audio_path").orEmpty()

        worker.execute {
            val resp = KrakenApi(this).getLyrics(mediaId, title, artist, path)
            runOnUiThread {
                if (isFinishing || isDestroyed) return@runOnUiThread
                if (!resp.found) {
                    lyricsEmpty.text = "🎤 Letra no disponible para esta canción"
                    lyricsTypeBadge.text = "Sin letra"
                    return@runOnUiThread
                }

                if (resp.hasSync && resp.syncedText.isNotBlank()) {
                    lyricsTypeBadge.text = "Sincronizada (.LRC)"
                    lyricsContainer.removeAllViews()
                    parseLrcText(resp.syncedText)
                } else if (resp.plainText.isNotBlank()) {
                    lyricsTypeBadge.text = "Texto plano"
                    lyricsContainer.removeAllViews()
                    val tv = TextView(this).apply {
                        text = resp.plainText
                        setTextColor(0xFFD4D4D8.toInt())
                        textSize = 15f
                        setLineSpacing(8f, 1f)
                        setPadding(16, 24, 16, 40)
                    }
                    lyricsContainer.addView(tv)
                } else {
                    lyricsEmpty.text = "🎤 Letra no disponible"
                    lyricsTypeBadge.text = "Sin letra"
                }
            }
        }
    }

    private fun parseLrcText(lrc: String) {
        val pattern = Pattern.compile("\\[(\\d{1,2}):(\\d{2})(?:\\.(\\d{1,3}))?\\](.*)")
        val lines = mutableListOf<LrcLine>()
        for (raw in lrc.lines()) {
            val matcher = pattern.matcher(raw.trim())
            if (matcher.matches()) {
                val min = matcher.group(1)?.toLongOrNull() ?: 0L
                val sec = matcher.group(2)?.toLongOrNull() ?: 0L
                val fracStr = matcher.group(3) ?: "0"
                val frac = if (fracStr.length == 2) fracStr.toLong() * 10 else fracStr.toLong()
                val timeMs = (min * 60 + sec) * 1000 + frac
                val text = matcher.group(4)?.trim().orEmpty()
                if (text.isNotBlank()) {
                    lines += LrcLine(timeMs, text)
                }
            }
        }
        lines.sortBy { it.timeMs }
        parsedLyrics.clear()
        parsedLyrics.addAll(lines)

        for ((index, line) in parsedLyrics.withIndex()) {
            val tv = TextView(this).apply {
                text = line.text
                setTextColor(0xFF71717A.toInt())
                textSize = 15f
                setPadding(12, 10, 12, 10)
                isFocusable = false
            }
            line.view = tv
            lyricsContainer.addView(tv)
        }
    }

    private fun updateKaraokeSync(posMs: Long) {
        if (parsedLyrics.isEmpty()) return
        var newIndex = -1
        for (i in parsedLyrics.indices) {
            val cur = parsedLyrics[i].timeMs
            val next = if (i + 1 < parsedLyrics.size) parsedLyrics[i + 1].timeMs else Long.MAX_VALUE
            if (posMs >= cur && posMs < next) {
                newIndex = i
                break
            }
        }
        if (newIndex != activeLrcIndex) {
            if (activeLrcIndex in parsedLyrics.indices) {
                parsedLyrics[activeLrcIndex].view?.apply {
                    setTextColor(0xFF71717A.toInt())
                    textSize = 15f
                    setTypeface(null, android.graphics.Typeface.NORMAL)
                }
            }
            activeLrcIndex = newIndex
            if (activeLrcIndex in parsedLyrics.indices) {
                val activeView = parsedLyrics[activeLrcIndex].view
                activeView?.apply {
                    setTextColor(0xFF10B981.toInt())
                    textSize = 19f
                    setTypeface(null, android.graphics.Typeface.BOLD)
                }
                activeView?.let { v ->
                    val targetY = (v.top - lyricsScroll.height / 3).coerceAtLeast(0)
                    lyricsScroll.smoothScrollTo(0, targetY)
                }
            }
        }
    }

    private fun updateAudioTimeline(posMs: Long, durMs: Long) {
        if (isUserSeeking) return
        val safeDur = durMs.coerceAtLeast(1)
        val progress = ((posMs.toFloat() / safeDur) * 1000).toInt().coerceIn(0, 1000)
        audioProgress.progress = progress
        audioCurrentTime.text = formatTime(posMs)
        audioDuration.text = formatTime(durMs)
        btnPlayPause.text = if (player?.isPlaying == true) "⏸ Pausar" else "▶ Reanudar"
    }

    private fun formatTime(ms: Long): String {
        val totalSec = (ms / 1000).coerceAtLeast(0)
        val min = totalSec / 60
        val sec = totalSec % 60
        return String.format(java.util.Locale.US, "%02d:%02d", min, sec)
    }

    override fun onStart() {
        super.onStart()
        stopped = false
        TvRadarManager.setListener(this)
        if (returningFromBackground && !intent.getBooleanExtra("audio_mode", false)) {
            returningFromBackground = false
            reconnectAt(resumePositionMs)
        } else initPlayer()
        handler.postDelayed(progressSaver, 10_000)
        handler.post(tickerRunnable)
    }

    override fun onStop() {
        stopped = true
        TvRadarManager.setListener(null)
        handler.removeCallbacks(progressSaver)
        handler.removeCallbacks(tickerRunnable)
        resumePositionMs = player?.let { currentRealVideoPositionMs(it) } ?: resumePositionMs
        returningFromBackground = true
        saveFinalProgress()
        releasePlayer()
        val sid = intent.getStringExtra("sid")
        if (!sid.isNullOrBlank()) worker.execute { KrakenApi(this).stopPlayback(sid) }
        super.onStop()
    }

    private fun reconnectAt(positionMs: Long) {
        val mediaId = intent.getIntExtra("media_id", -1)
        val path = intent.getStringExtra("path").orEmpty()
        val title = intent.getStringExtra("title").orEmpty()
        val oldSid = intent.getStringExtra("sid")
        worker.execute {
            try {
                if (!oldSid.isNullOrBlank()) {
                    KrakenApi(this).stopPlayback(oldSid)
                }
                val startSec = (positionMs / 1000L).coerceAtLeast(0L)
                val keepAudio = activeAudioIndex.takeIf { it >= 0 }
                val playback = if (mediaId > 0) {
                    val video = TvVideo(mediaId, title, path, null, "", null, false)
                    KrakenApi(this).startPlayback(video, startSec, audioTrack = keepAudio, forceHls = (activeQuality != "original" || (keepAudio != null && keepAudio > 0)), quality = activeQuality)
                } else {
                    KrakenApi(this).startPlaybackByPath(path, title, startSec, audioTrack = keepAudio, forceHls = (activeQuality != "original" || (keepAudio != null && keepAudio > 0)), quality = activeQuality)
                }
                runOnUiThread {
                    if (isFinishing || isDestroyed) return@runOnUiThread
                    intent.putExtra("url", playback.url)
                    intent.putExtra("direct", playback.direct)
                    intent.putExtra("virtual_vod", playback.virtualVod)
                    intent.putExtra("quality", playback.quality)
                    activeQuality = playback.quality
                    updateQualityButtonLabel()
                    intent.putExtra("sid", playback.sessionId)
                    intent.putExtra("token", playback.token)
                    intent.putExtra("subtitles", playback.subtitleTracks.joinToString("\n") { listOf(it.url, it.language, it.title, it.mime).joinToString("\t") })
                    if (playback.durationSeconds > 0L) {
                        knownDurationMs = playback.durationSeconds * 1000L
                    }
                    resumePositionMs = positionMs
                    hlsStartOffsetMs = if (playback.direct || playback.virtualVod) 0L else (playback.startOffsetSeconds * 1000L)
                    releasePlayer()
                    initPlayer()
                }
            } catch (e: Exception) {
                runOnUiThread { ToastMessage.show(this, e.message ?: "No se pudo reanudar") }
            }
        }
    }

    private fun initPlayer() {
        val isAudio = intent.getBooleanExtra("audio_mode", false)
        val loadControl = DefaultLoadControl.Builder()
            .setAllocator(androidx.media3.exoplayer.upstream.DefaultAllocator(true, 64 * 1024))
            .setBufferDurationsMs(12_000, 35_000, 1_500, 3_000)
            .setTargetBufferBytes(64 * 1024 * 1024)
            .setPrioritizeTimeOverSizeThresholds(true)
            .build()
        val headers = mutableMapOf<String, String>()
        SessionStore.token(this)?.let { headers["Authorization"] = "Bearer $it" }
        SessionStore.masterPin(this)?.let { headers["X-Master-Pin"] = it }
        val dataSource = DefaultHttpDataSource.Factory()
            .setDefaultRequestProperties(headers)
            .setAllowCrossProtocolRedirects(true)
            .setConnectTimeoutMs(15_000)
            .setReadTimeoutMs(30_000)
        val sourceFactory = DefaultMediaSourceFactory(this).setDataSourceFactory(dataSource)
        val renderers = DefaultRenderersFactory(this).setEnableDecoderFallback(false)
        player = ExoPlayer.Builder(this, renderers).setMediaSourceFactory(sourceFactory).setLoadControl(loadControl)
            .setSeekBackIncrementMs(10_000).setSeekForwardIncrementMs(10_000).build().also { p ->
                playerView.player = p
                playerView.useController = !isAudio
                p.addListener(object : androidx.media3.common.Player.Listener {
                    override fun onIsPlayingChanged(isPlaying: Boolean) {
                        audioWaveform?.setPlaying(isPlaying)
                        if (isAudio) btnPlayPause.text = if (isPlaying) "⏸ Pausar" else "▶ Reanudar"
                    }

                    override fun onTracksChanged(tracks: androidx.media3.common.Tracks) {
                        if (isAudio) return
                        pendingRestoreSubtitleIndex?.let { restoreIdx ->
                            if (currentKrakenSubtitleGroups(p).containsKey(restoreIdx)) {
                                pendingRestoreSubtitleIndex = null
                                selectKrakenSubtitle(p, restoreIdx)
                            }
                        }
                        if (fallbackTriggered) return
                        for (group in tracks.groups) {
                            if (group.type == androidx.media3.common.C.TRACK_TYPE_VIDEO) {
                                for (i in 0 until group.length) {
                                    val fmt = group.getTrackFormat(i)
                                    val isAvcOver1080 = fmt.sampleMimeType == "video/avc" && (fmt.width > 1920 || fmt.height > 1080)
                                    if (isAvcOver1080) {
                                        android.util.Log.w("PlayerActivity", "H.264 > 1080p detectado (${fmt.width}x${fmt.height}), activando transcodificación 1080p para TV")
                                        triggerTranscodeFallback(p, "Optimizando video 4K H.264 para tu TV...")
                                        return
                                    }
                                }
                            }
                        }
                    }

                    override fun onPlayerError(error: androidx.media3.common.PlaybackException) {
                        android.util.Log.e("PlayerActivity", "ExoPlayer playback error: ${error.errorCodeName}", error)

                        // PASO 1: Si la película tenía subtítulos externos (.srt) y falló MergingMediaSource,
                        // reintentamos INMEDIATAMENTE el mismo stream directo pero sin inyectar el subtítulo externo.
                        val hadSubtitles = !intent.getStringExtra("subtitles").isNullOrBlank()
                        if (!isAudio && hadSubtitles && !subtitleFallbackDone) {
                            subtitleFallbackDone = true
                            intent.putExtra("subtitles", "")
                            runOnUiThread {
                                ToastMessage.show(this@PlayerActivity, "Subtítulo externo incompatible, reproduciendo video...")
                                val rawUrl = intent.getStringExtra("url") ?: return@runOnUiThread
                                val title = intent.getStringExtra("title").orEmpty()
                                val pos = p.currentPosition.coerceAtLeast(if (intent.getBooleanExtra("direct", false)) resumePositionMs else 0L)
                                p.setMediaItem(MediaItem.Builder().setUri(Uri.parse(rawUrl)).setMediaId(title).build())
                                p.prepare()
                                if (pos > 0) p.seekTo(pos)
                                p.playWhenReady = true
                            }
                            return
                        }

                        // PASO 2: Si vuelve a fallar (o no tenía subtítulos), pedimos transcodificación HLS compatible (1080p)
                        if (!isAudio && !fallbackTriggered) {
                            triggerTranscodeFallback(p, "Optimizando formato para tu TV...")
                            return
                        }
                        runOnUiThread {
                            ToastMessage.show(this@PlayerActivity, "Error: ${error.errorCodeName}")
                        }
                    }
                })
                val rawUrl = intent.getStringExtra("url") ?: return finish()
                val title = intent.getStringExtra("title").orEmpty()
                val itemBuilder = MediaItem.Builder().setUri(Uri.parse(rawUrl)).setMediaId(title)
                    .setMediaMetadata(MediaMetadata.Builder().setTitle(title)
                        .setArtist(intent.getStringExtra("audio_artist"))
                        .setAlbumTitle(intent.getStringExtra("audio_album")).build())
                val rawMime = intent.getStringExtra("mime_type")
                if (!rawMime.isNullOrBlank() && (rawMime == "audio/mpeg" || rawMime == "audio/flac" || rawMime == "audio/ogg")) {
                    itemBuilder.setMimeType(rawMime)
                }
                val subtitles = parseSubtitles()
                if (subtitles.isNotEmpty()) itemBuilder.setSubtitleConfigurations(subtitleConfigurations(subtitles))
                p.setMediaItem(itemBuilder.build())
                if (!isAudio) {
                    p.trackSelectionParameters = p.trackSelectionParameters.buildUpon()
                        .setTrackTypeDisabled(C.TRACK_TYPE_TEXT, true)
                        .build()
                }
                p.prepare()
                // En Direct Play (.mp4/.webm/.m4v) y Virtual VOD el timeline ya es absoluto;
                // en HLS por evento desde -ss, NO hacer seekTo o saltaríamos al doble del tiempo.
                if (usesAbsoluteTimeline() && resumePositionMs > 0) {
                    p.seekTo(resumePositionMs)
                }
                p.playWhenReady = true
                if (isAudio) btnPlayPause.requestFocus() else playerView.requestFocus()
            }
    }

    private fun triggerTranscodeFallback(p: ExoPlayer, toastText: String) {
        if (fallbackTriggered) return
        val mediaId = intent.getIntExtra("media_id", -1)
        val videoPath = intent.getStringExtra("path") ?: intent.getStringExtra("url")?.substringAfter("/descargas/")?.substringBefore("?")?.let {
            try { java.net.URLDecoder.decode(it, "UTF-8") } catch (_: Exception) { it }
        } ?: ""
        if (mediaId <= 0 && videoPath.isBlank()) return
        fallbackTriggered = true
        runOnUiThread {
            ToastMessage.show(this@PlayerActivity, toastText)
        }
        worker.execute {
            try {
                val currentMs = (player?.let { currentRealVideoPositionMs(it) } ?: 0L).coerceAtLeast(resumePositionMs)
                val currentPos = currentMs / 1000L
                val oldSid = intent.getStringExtra("sid")
                if (!oldSid.isNullOrBlank()) {
                    KrakenApi(this@PlayerActivity).stopPlayback(oldSid)
                }
                val keepAudio = activeAudioIndex.takeIf { it >= 0 }
                val playback = if (mediaId > 0) {
                    val video = TvVideo(
                        id = mediaId,
                        title = intent.getStringExtra("title").orEmpty(),
                        path = videoPath,
                        poster = null,
                        category = "",
                        year = null,
                        adult = false
                    )
                    KrakenApi(this@PlayerActivity).startPlayback(video, currentPos, audioTrack = keepAudio, forceTranscode = true)
                } else {
                    KrakenApi(this@PlayerActivity).startPlaybackByPath(videoPath, intent.getStringExtra("title").orEmpty(), currentPos, audioTrack = keepAudio, forceTranscode = true)
                }
                runOnUiThread {
                    if (isFinishing || isDestroyed) return@runOnUiThread
                    intent.putExtra("url", playback.url)
                    intent.putExtra("direct", playback.direct)
                    intent.putExtra("virtual_vod", playback.virtualVod)
                    intent.putExtra("sid", playback.sessionId)
                    intent.putExtra("token", playback.token)
                    if (playback.durationSeconds > 0L) {
                        knownDurationMs = playback.durationSeconds * 1000L
                    }
                    resumePositionMs = currentMs
                    hlsStartOffsetMs = if (playback.direct || playback.virtualVod) 0L else (playback.startOffsetSeconds * 1000L)
                    // Conservar los subtítulos limpios del servidor al cambiar a transcodificación
                    intent.putExtra("subtitles", playback.subtitleTracks.joinToString("\n") { listOf(it.url, it.language, it.title, it.mime).joinToString("\t") })
                    activeSubtitleIndex = null
                    val fbItem = MediaItem.Builder().setUri(Uri.parse(playback.url))
                    val fbSubs = parseSubtitles()
                    if (fbSubs.isNotEmpty()) fbItem.setSubtitleConfigurations(subtitleConfigurations(fbSubs))
                    p.setMediaItem(fbItem.build())
                    p.prepare()
                    if ((playback.direct || playback.virtualVod) && currentMs > 0L) {
                        p.seekTo(currentMs)
                    }
                    p.playWhenReady = true
                }
            } catch (e: Exception) {
                runOnUiThread {
                    ToastMessage.show(this@PlayerActivity, "Pista no compatible o dañada")
                }
            }
        }
    }

    fun togglePlayPause() {
        val p = player ?: return
        p.playWhenReady = !p.playWhenReady
        if (intent.getBooleanExtra("audio_mode", false)) {
            btnPlayPause.text = if (p.playWhenReady) "⏸ Pausar" else "▶ Reanudar"
        }
    }

    fun setPlaying(play: Boolean) {
        val p = player ?: return
        p.playWhenReady = play
        if (intent.getBooleanExtra("audio_mode", false)) {
            btnPlayPause.text = if (play) "⏸ Pausar" else "▶ Reanudar"
        }
    }

    fun seekRelative(deltaMs: Long) {
        val p = player ?: return
        val newPos = (p.currentPosition + deltaMs).coerceIn(0, p.duration.coerceAtLeast(0))
        p.seekTo(newPos)
        if (intent.getBooleanExtra("audio_mode", false)) {
            updateAudioTimeline(newPos, p.duration.coerceAtLeast(0))
            ToastMessage.show(this, if (deltaMs > 0) "+10s" else "-10s")
        }
    }

    fun playNextTrack() {
        val next = PlayerQueue.next()
        if (next != null) {
            playTrack(next)
        } else {
            ToastMessage.show(this, "Fin de la lista")
        }
    }

    fun playPreviousTrack() {
        val prev = PlayerQueue.previous()
        if (prev != null) {
            playTrack(prev)
        } else {
            val p = player
            if (p != null && p.currentPosition > 3000) {
                p.seekTo(0)
            } else {
                ToastMessage.show(this, "Primera canción")
            }
        }
    }

    private fun playTrack(track: MusicTrack) {
        releasePlayer()
        val streamUrl = if (track.id > 0) {
            KrakenApi(this).musicStreamUrl(track.id)
        } else {
            val token = SessionStore.token(this).orEmpty()
            val base = SessionStore.server(this).trimEnd('/')
            val encodedPath = java.net.URLEncoder.encode(track.path.trimStart('/'), "UTF-8").replace("+", "%20")
            "$base/descargas/$encodedPath?token=$token"
        }
        val coverUrl = if (track.cover.isNotBlank()) {
            KrakenApi(this).resolve(track.cover)
        } else if (track.path.isNotBlank()) {
            val base = SessionStore.server(this).trimEnd('/')
            val token = SessionStore.token(this).orEmpty()
            val cleanPath = track.path.trimStart('/')
            "$base/caratula/${java.net.URLEncoder.encode(cleanPath, "UTF-8").replace("+", "%20")}?token=$token"
        } else {
            ""
        }
        intent.putExtra("url", streamUrl)
        intent.putExtra("title", track.title)
        intent.putExtra("media_id", track.id)
        intent.putExtra("audio_artist", track.artist)
        intent.putExtra("audio_album", track.album)
        intent.putExtra("audio_cover", coverUrl)
        intent.putExtra("audio_path", track.path)
        intent.putExtra("mime_type", track.mimeType)
        intent.putExtra("audio_mode", true)
        resumePositionMs = 0L

        loadCurrentTrackUi()
        loadLyrics(track.id)
        initPlayer()
    }

    // --- RadarCommandListener Implementation ---
    override fun onRemotePlay() { runOnUiThread { setPlaying(true) } }
    override fun onRemotePause() { runOnUiThread { setPlaying(false) } }
    override fun onRemoteAdminStop(reason: String) {
        runOnUiThread {
            ToastMessage.show(this, "🛑 $reason")
            try { player?.stop() } catch (_: Exception) {}
            finish()
        }
    }
    override fun onRemoteNext() { runOnUiThread { playNextTrack() } }
    override fun onRemotePrevious() { runOnUiThread { playPreviousTrack() } }
    override fun onRemoteSeek(seconds: Int) {
        runOnUiThread {
            val p = player ?: return@runOnUiThread
            val targetMs = seconds.coerceAtLeast(0) * 1000L
            val isAudio = intent.getBooleanExtra("audio_mode", false)
            val isDirect = intent.getBooleanExtra("direct", false)
            if (isAudio || isDirect) {
                p.seekTo(targetMs)
            } else {
                val relativeMs = targetMs - hlsStartOffsetMs
                val bufferedDurMs = p.duration.coerceAtLeast(0L)
                if (relativeMs >= 0L && bufferedDurMs > 0L && relativeMs <= bufferedDurMs - 1500L) {
                    p.seekTo(relativeMs)
                } else {
                    reconnectAt(targetMs)
                }
            }
        }
    }
    override fun onRemoteVolumeUp() {
        runOnUiThread {
            val p = player ?: return@runOnUiThread
            p.volume = (p.volume + 0.1f).coerceAtMost(1.0f)
            ToastMessage.show(this, "Vol: ${(p.volume * 100).toInt()}%")
        }
    }
    override fun onRemoteVolumeDown() {
        runOnUiThread {
            val p = player ?: return@runOnUiThread
            p.volume = (p.volume - 0.1f).coerceAtLeast(0.0f)
            ToastMessage.show(this, "Vol: ${(p.volume * 100).toInt()}%")
        }
    }
    override fun onRemoteVolumeSet(volume: Float) {
        runOnUiThread {
            val p = player ?: return@runOnUiThread
            p.volume = volume.coerceIn(0.0f, 1.0f)
            ToastMessage.show(this, "Vol: ${(p.volume * 100).toInt()}%")
        }
    }
    override fun onRemotePlayMedia(path: String, title: String, artist: String, type: String, id: Int) {
        runOnUiThread {
            val isVideo = type == "video" || path.matches(Regex(".*\\.(mp4|mkv|avi|webm|m4v)$", RegexOption.IGNORE_CASE))
            if (isVideo) {
                ToastMessage.show(this, "🍿 Preparando: $title")
                worker.execute {
                    try {
                        val playback = if (id > 0) {
                            val video = TvVideo(id = id, title = title, path = path, poster = null, category = "", year = null, adult = false)
                            KrakenApi(this@PlayerActivity).startPlayback(video, quality = activeQuality, forceHls = activeQuality != "original")
                        } else {
                            KrakenApi(this@PlayerActivity).startPlaybackByPath(path, title, quality = activeQuality, forceHls = activeQuality != "original")
                        }
                        runOnUiThread {
                            val newIntent = Intent(this@PlayerActivity, PlayerActivity::class.java)
                                .putExtra("url", playback.url)
                                .putExtra("direct", playback.direct)
                                .putExtra("virtual_vod", playback.virtualVod)
                                .putExtra("quality", playback.quality)
                                .putExtra("title", playback.title)
                                .putExtra("media_id", playback.mediaId)
                                .putExtra("path", path)
                                .putExtra("sid", playback.sessionId)
                                .putExtra("token", playback.token)
                                .putExtra("duration_seconds", playback.durationSeconds)
                                .putExtra("start_offset_seconds", playback.startOffsetSeconds)
                                .putExtra("audio_mode", false)
                            finish()
                            startActivity(newIntent)
                        }
                    } catch (e: Exception) {
                        runOnUiThread {
                            val token = SessionStore.token(this@PlayerActivity).orEmpty()
                            val base = SessionStore.server(this@PlayerActivity).trimEnd('/')
                            val encodedPath = java.net.URLEncoder.encode(path.trimStart('/'), "UTF-8").replace("+", "%20")
                            val streamUrl = "$base/descargas/$encodedPath?token=$token"
                            val newIntent = Intent(this@PlayerActivity, PlayerActivity::class.java)
                                .putExtra("url", streamUrl)
                                .putExtra("direct", true)
                                .putExtra("title", title.ifBlank { path.substringAfterLast('/') })
                                .putExtra("media_id", id)
                                .putExtra("path", path)
                                .putExtra("audio_mode", false)
                                .putExtra("token", token)
                            finish()
                            startActivity(newIntent)
                        }
                    }
                }
            } else {
                ToastMessage.show(this, "📡 Recibido de Celular: $title")
                val base = SessionStore.server(this).trimEnd('/')
                val token = SessionStore.token(this).orEmpty()
                val cleanPath = path.trimStart('/')
                val coverUrl = "$base/caratula/${java.net.URLEncoder.encode(cleanPath, "UTF-8").replace("+", "%20")}?token=$token"
                val track = MusicTrack(
                    id = id,
                    title = title.ifBlank { path.substringAfterLast('/') },
                    artist = artist,
                    album = "Remoto",
                    genre = "",
                    durationSeconds = 0,
                    cover = coverUrl,
                    libraryCategory = "Música",
                    mimeType = "audio/mpeg",
                    path = path
                )
                val isCurrentlyAudio = intent.getBooleanExtra("audio_mode", false)
                if (!isCurrentlyAudio) {
                    val streamUrl = if (id > 0) KrakenApi(this).musicStreamUrl(id) else "$base/descargas/${java.net.URLEncoder.encode(cleanPath, "UTF-8").replace("+", "%20")}?token=$token"
                    val newIntent = Intent(this, PlayerActivity::class.java)
                        .putExtra("url", streamUrl)
                        .putExtra("title", track.title)
                        .putExtra("media_id", track.id)
                        .putExtra("audio_mode", true)
                        .putExtra("mime_type", track.mimeType)
                        .putExtra("audio_artist", track.artist)
                        .putExtra("audio_album", track.album)
                        .putExtra("audio_cover", coverUrl)
                        .putExtra("audio_path", track.path)
                        .putExtra("token", token)
                    finish()
                    startActivity(newIntent)
                } else {
                    playTrack(track)
                }
            }
        }
    }
    override fun onRemoteMessage(sender: String, message: String) {
        runOnUiThread { ToastMessage.show(this, "💬 $sender: $message") }
    }
    override fun onRemoteEmoji(sender: String, emoji: String) {
        runOnUiThread { ToastMessage.show(this, "$sender reaccionó: $emoji") }
    }

    private lateinit var videoTopActions: View
    private lateinit var btnAudio: TextView
    private lateinit var btnSubs: TextView
    private lateinit var btnQuality: TextView
    private lateinit var btnShareVideo: TextView
    private var activeSubtitleIndex: Int? = null

    private fun updateQualityButtonLabel() {
        if (!::btnQuality.isInitialized) return
        btnQuality.text = if (activeQuality == "original") "📺  Calidad" else "📺  ${activeQuality.uppercase(java.util.Locale.ROOT)}"
    }

    private fun shareCurrentVideoLink() {
        val mediaId = intent.getIntExtra("media_id", -1)
        val path = intent.getStringExtra("path").orEmpty()
        val title = intent.getStringExtra("title").orEmpty().ifBlank { "Video" }
        if (mediaId <= 0 && path.isBlank()) {
            ToastMessage.show(this, "No se pudo identificar el video para compartir")
            return
        }
        ToastMessage.show(this, "Generando enlace Cine Share…")
        worker.execute {
            try {
                val shareUrl = KrakenApi(this).createShareLink(mediaId, path, 24)
                runOnUiThread {
                    val shareIntent = Intent(Intent.ACTION_SEND).apply {
                        type = "text/plain"
                        putExtra(Intent.EXTRA_SUBJECT, title)
                        putExtra(Intent.EXTRA_TEXT, "Mira \"$title\" en Kraken Cine: $shareUrl")
                    }
                    startActivity(Intent.createChooser(shareIntent, "Compartir video"))
                }
            } catch (e: Exception) {
                runOnUiThread { ToastMessage.show(this, e.message ?: "No se pudo crear el enlace") }
            }
        }
    }

    private fun showVideoQualityDialog() {
        val p = player ?: return
        val options = listOf(
            "original" to "Original (máxima calidad)",
            "1080p" to "1080p (6 Mbps)",
            "720p" to "720p (3 Mbps)",
            "480p" to "480p (Ahorro)",
            "360p" to "360p (Red baja)"
        )
        val dlg = Dialog(this, android.R.style.Theme_Black_NoTitleBar_Fullscreen)
        val root = FrameLayout(this).apply {
            setBackgroundColor(Color.argb(235, 5, 7, 11))
            setPadding(dpPx(24), dpPx(24), dpPx(24), dpPx(24))
        }
        val card = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dpPx(24), dpPx(20), dpPx(24), dpPx(20))
            background = GradientDrawable().apply {
                setColor(Color.parseColor("#090D16"))
                cornerRadius = dpPx(16).toFloat()
                setStroke(dpPx(1), Color.parseColor("#1F2937"))
            }
        }
        val dlgWidth = minOf(dpPx(540), (resources.displayMetrics.widthPixels * 0.90f).toInt())
        val scroll = ScrollView(this).apply {
            isVerticalScrollBarEnabled = false
            addView(card)
            layoutParams = FrameLayout.LayoutParams(dlgWidth, ViewGroup.LayoutParams.WRAP_CONTENT, Gravity.CENTER)
        }
        card.addView(TextView(this).apply {
            text = "Calidad de Video"
            textSize = 20f
            setTextColor(Color.WHITE)
            setTypeface(typeface, Typeface.BOLD)
            setPadding(0, 0, 0, dpPx(12))
        })

        options.forEach { (key, label) ->
            val selected = (key == activeQuality)
            val rowBtn = TextView(this).apply {
                text = if (selected) "✓  $label" else "    $label"
                textSize = 15f
                setPadding(dpPx(16), dpPx(12), dpPx(16), dpPx(12))
                isFocusable = true
                isFocusableInTouchMode = true
                isClickable = true
                layoutParams = LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT).apply {
                    bottomMargin = dpPx(8)
                }
                styleSubChip(this, selected, false)
                setOnFocusChangeListener { _, f -> styleSubChip(this, selected, f) }
                setOnClickListener {
                    dlg.dismiss()
                    if (key == activeQuality) return@setOnClickListener
                    SessionStore.saveVideoQuality(this@PlayerActivity, key)
                    activeQuality = key
                    updateQualityButtonLabel()
                    val currentMs = currentRealVideoPositionMs(p).coerceAtLeast(0L)
                    val currentSec = currentMs / 1000L
                    val savedSubIdx = activeSubtitleIndex
                    val keepAud = activeAudioIndex.takeIf { it >= 0 }
                    val wantHls = (key != "original") || (keepAud != null && keepAud > 0)
                    ToastMessage.show(this@PlayerActivity, "Cambiando calidad a $label…")
                    worker.execute {
                        try {
                            val mediaId = intent.getIntExtra("media_id", -1)
                            val relPath = intent.getStringExtra("path").orEmpty()
                            val title = intent.getStringExtra("title").orEmpty()
                            val api = KrakenApi(this@PlayerActivity)
                            api.stopPlayback(intent.getStringExtra("sid").orEmpty())
                            val playback = if (mediaId > 0) {
                                val video = TvVideo(mediaId, title, relPath, null, "", null, false)
                                api.startPlayback(video, currentSec, audioTrack = keepAud, forceHls = wantHls, quality = key)
                            } else if (relPath.isNotBlank()) {
                                api.startPlaybackByPath(relPath, title, currentSec, audioTrack = keepAud, forceHls = wantHls, quality = key)
                            } else {
                                error("No se encontró identificador del video")
                            }
                            runOnUiThread {
                                activeQuality = playback.quality
                                updateQualityButtonLabel()
                                intent.putExtra("url", playback.url)
                                intent.putExtra("direct", playback.direct)
                                intent.putExtra("virtual_vod", playback.virtualVod)
                                intent.putExtra("quality", playback.quality)
                                intent.putExtra("sid", playback.sessionId)
                                intent.putExtra("token", playback.token)
                                intent.putExtra("subtitles", playback.subtitleTracks.joinToString("\n") { listOf(it.url, it.language, it.title, it.mime).joinToString("\t") })
                                if (playback.audioTracks.isNotEmpty()) {
                                    intent.putExtra("audio_tracks", playback.audioTracks.joinToString("\n") { listOf(it.index, it.language, it.title).joinToString("\t") })
                                }
                                if (playback.durationSeconds > 0L) {
                                    knownDurationMs = playback.durationSeconds * 1000L
                                }
                                pendingRestoreSubtitleIndex = savedSubIdx
                                resumePositionMs = currentMs
                                hlsStartOffsetMs = if (playback.direct || playback.virtualVod) 0L else (playback.startOffsetSeconds * 1000L)
                                releasePlayer()
                                initPlayer()
                            }
                        } catch (e: Exception) {
                            runOnUiThread { ToastMessage.show(this@PlayerActivity, e.message ?: "No se pudo cambiar la calidad") }
                        }
                    }
                }
            }
            card.addView(rowBtn)
            if (selected) rowBtn.requestFocus()
        }

        val closeBtn = TextView(this).apply {
            text = "Cerrar"
            textSize = 14f
            gravity = Gravity.CENTER
            setPadding(dpPx(16), dpPx(10), dpPx(16), dpPx(10))
            isFocusable = true
            isClickable = true
            setOnClickListener { dlg.dismiss() }
        }
        styleSubChip(closeBtn, false, false)
        closeBtn.setOnFocusChangeListener { _, f -> styleSubChip(closeBtn, false, f) }
        card.addView(closeBtn)

        root.addView(scroll)
        dlg.setContentView(root)
        dlg.show()
    }

    private fun dpPx(v: Int): Int = (v * resources.displayMetrics.density).toInt()

    private fun subtitleConfigurations(tracks: List<SubtitleTrack>): List<MediaItem.SubtitleConfiguration> =
        tracks.mapIndexed { i, track ->
            MediaItem.SubtitleConfiguration.Builder(Uri.parse(track.url))
                .setId("krk_$i")
                .setMimeType(track.mime).setLanguage(track.language)
                .setLabel(track.title).setSelectionFlags(0).build()
        }

    private fun currentKrakenSubtitleGroups(p: ExoPlayer): Map<Int, Tracks.Group> {
        val out = mutableMapOf<Int, Tracks.Group>()
        for (g in p.currentTracks.groups) {
            if (g.type != C.TRACK_TYPE_TEXT) continue
            for (i in 0 until g.length) {
                val id = g.getTrackFormat(i).id ?: continue
                val m = Regex("krk_(\\d+)").find(id) ?: continue
                out[m.groupValues[1].toInt()] = g
            }
        }
        return out
    }

    private fun selectKrakenSubtitle(p: ExoPlayer, index: Int?) {
        val builder = p.trackSelectionParameters.buildUpon()
        if (index == null) {
            builder.setTrackTypeDisabled(C.TRACK_TYPE_TEXT, true)
        } else {
            val group = currentKrakenSubtitleGroups(p)[index] ?: return
            builder.setTrackTypeDisabled(C.TRACK_TYPE_TEXT, false)
                .setOverrideForType(TrackSelectionOverride(group.mediaTrackGroup, 0))
        }
        p.trackSelectionParameters = builder.build()
        activeSubtitleIndex = index
    }

    private fun styleSubChip(tv: TextView, selected: Boolean, focused: Boolean) {
        tv.background = GradientDrawable().apply {
            cornerRadius = dpPx(8).toFloat()
            when {
                focused -> setColor(Color.WHITE)
                selected -> { setColor(Color.parseColor("#2610B981")); setStroke(dpPx(1), Color.parseColor("#10B981")) }
                else -> { setColor(Color.parseColor("#14FFFFFF")); setStroke(dpPx(1), Color.parseColor("#22FFFFFF")) }
            }
        }
        tv.setTextColor(if (focused) Color.parseColor("#05070B") else Color.WHITE)
    }

    private fun showSubtitleSettingsDialog() {
        val p = player ?: return
        val dlg = Dialog(this, android.R.style.Theme_Black_NoTitleBar_Fullscreen)
        val root = FrameLayout(this).apply {
            setBackgroundColor(Color.argb(235, 5, 7, 11))
            setPadding(dpPx(40), dpPx(24), dpPx(40), dpPx(24))
        }
        val card = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dpPx(28), dpPx(20), dpPx(28), dpPx(20))
            background = GradientDrawable().apply {
                setColor(Color.parseColor("#090D16"))
                cornerRadius = dpPx(16).toFloat()
                setStroke(dpPx(1), Color.parseColor("#1F2937"))
            }
        }
        val scroll = ScrollView(this).apply {
            isVerticalScrollBarEnabled = false
            addView(card)
            layoutParams = FrameLayout.LayoutParams(dpPx(680), ViewGroup.LayoutParams.WRAP_CONTENT, Gravity.CENTER)
        }
        card.addView(TextView(this).apply {
            text = "Subtítulos"
            textSize = 20f
            setTextColor(Color.WHITE)
            setTypeface(typeface, Typeface.BOLD)
        })

        fun optionRow(title: String, options: List<Pair<String, String>>, current: String, vertical: Boolean, onPick: (String) -> Unit) {
            card.addView(TextView(this).apply {
                text = title
                textSize = 12f
                setTextColor(Color.parseColor("#34D399"))
                setTypeface(typeface, Typeface.BOLD)
                setPadding(0, dpPx(14), 0, dpPx(8))
            })
            val container = LinearLayout(this).apply {
                orientation = if (vertical) LinearLayout.VERTICAL else LinearLayout.HORIZONTAL
            }
            val chips = mutableListOf<Pair<String, TextView>>()
            var selectedKey = current
            options.forEach { (key, label) ->
                val tv = TextView(this).apply {
                    text = label
                    textSize = 13.5f
                    setTypeface(typeface, Typeface.BOLD)
                    isFocusable = true
                    isFocusableInTouchMode = true
                    setPadding(dpPx(16), dpPx(9), dpPx(16), dpPx(9))
                    layoutParams = LinearLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT).apply {
                        if (vertical) bottomMargin = dpPx(6) else rightMargin = dpPx(8)
                    }
                }
                styleSubChip(tv, key == selectedKey, false)
                tv.setOnFocusChangeListener { _, f -> styleSubChip(tv, key == selectedKey, f) }
                tv.setOnClickListener {
                    selectedKey = key
                    chips.forEach { (k, c) -> styleSubChip(c, k == selectedKey, c.hasFocus()) }
                    onPick(key)
                }
                chips += key to tv
                container.addView(tv)
            }
            if (vertical) card.addView(container)
            else card.addView(HorizontalScrollView(this).apply {
                isHorizontalScrollBarEnabled = false
                addView(container)
            })
        }

        val tracks = parseSubtitles()
        val groups = currentKrakenSubtitleGroups(p)
        val trackOptions = mutableListOf("off" to "Apagados")
        tracks.forEachIndexed { i, t -> if (groups.containsKey(i)) trackOptions += i.toString() to t.title }
        if (tracks.isEmpty()) {
            card.addView(TextView(this).apply {
                text = "Este video no tiene subtítulos disponibles."
                textSize = 13.5f
                setTextColor(Color.parseColor("#9CA3AF"))
                setPadding(0, dpPx(14), 0, dpPx(4))
            })
        } else {
            optionRow("PISTA", trackOptions, activeSubtitleIndex?.toString() ?: "off", true) { k ->
                selectKrakenSubtitle(p, k.toIntOrNull())
            }
            if (trackOptions.size == 1) {
                card.addView(TextView(this).apply {
                    text = "Los subtítulos aún se están cargando…"
                    textSize = 12.5f
                    setTextColor(Color.parseColor("#9CA3AF"))
                })
            }
        }
        optionRow("TAMAÑO", listOf("small" to "Pequeño", "medium" to "Mediano", "large" to "Grande", "xlarge" to "Extra grande"),
            SubtitlePrefs.size(this), false) { SubtitlePrefs.setSize(this, it); SubtitlePrefs.applyTo(playerView.subtitleView, this) }
        optionRow("ESTILO", listOf("outline" to "Contorno", "background" to "Fondo", "both" to "Contorno + fondo",
            "shadow" to "Sombra", "netflix" to "Netflix", "yellow" to "Amarillo"),
            SubtitlePrefs.style(this), false) { SubtitlePrefs.setStyle(this, it); SubtitlePrefs.applyTo(playerView.subtitleView, this) }
        optionRow("COLOR", listOf("white" to "Blanco", "yellow" to "Amarillo", "cyan" to "Cian", "green" to "Verde"),
            SubtitlePrefs.color(this), false) { SubtitlePrefs.setColor(this, it); SubtitlePrefs.applyTo(playerView.subtitleView, this) }

        val closeBtn = TextView(this).apply {
            text = "Cerrar"
            textSize = 13.5f
            setTypeface(typeface, Typeface.BOLD)
            isFocusable = true
            isFocusableInTouchMode = true
            setPadding(dpPx(22), dpPx(10), dpPx(22), dpPx(10))
            layoutParams = LinearLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT).apply {
                topMargin = dpPx(18)
            }
            setOnClickListener { dlg.dismiss() }
        }
        styleSubChip(closeBtn, false, false)
        closeBtn.setOnFocusChangeListener { _, f -> styleSubChip(closeBtn, false, f) }
        card.addView(closeBtn)

        root.addView(scroll)
        dlg.setContentView(root)
        dlg.show()
        card.requestFocus()
    }

    private fun parseSubtitles(): List<SubtitleTrack> = intent.getStringExtra("subtitles").orEmpty().lines().mapNotNull { line ->
        val values = line.split('\t')
        if (values.size < 4) null else SubtitleTrack(values[0], values[1], values[2], values[3])
    }

    private fun parseAudioTracks(): List<AudioTrack> = intent.getStringExtra("audio_tracks").orEmpty().lines().mapNotNull { line ->
        val values = line.split('\t')
        if (values.size < 3) null else AudioTrack(values[0].toIntOrNull() ?: return@mapNotNull null, values[1], values[2])
    }

    private fun currentAudioTrackGroups(p: ExoPlayer): List<Pair<Tracks.Group, Int>> {
        val out = mutableListOf<Pair<Tracks.Group, Int>>()
        for (g in p.currentTracks.groups) {
            if (g.type != C.TRACK_TYPE_AUDIO) continue
            for (i in 0 until g.length) {
                out.add(g to i)
            }
        }
        return out
    }

    private fun showAudioTracks() {
        val p = player ?: return
        val tracks = parseAudioTracks()
        val nativeGroups = currentAudioTrackGroups(p)
        val isDirect = intent.getBooleanExtra("direct", false)

        if (tracks.size < 2 && nativeGroups.size < 2) {
            ToastMessage.show(this, "Solo hay una pista de audio disponible")
            playerView.showController()
            return
        }

        val labels: List<String> = if (tracks.size >= 2) {
            tracks.mapIndexed { i, t -> "${i + 1}. ${t.title.ifBlank { t.language }}" }
        } else {
            nativeGroups.mapIndexed { i, (g, idx) ->
                val fmt = g.getTrackFormat(idx)
                val lang = fmt.language?.uppercase() ?: "UND"
                val lbl = fmt.label ?: "Pista ${i + 1}"
                "${i + 1}. $lbl · $lang"
            }
        }

        val dlg = Dialog(this, android.R.style.Theme_Black_NoTitleBar_Fullscreen)
        val root = FrameLayout(this).apply {
            setBackgroundColor(Color.argb(235, 5, 7, 11))
            setPadding(dpPx(24), dpPx(24), dpPx(24), dpPx(24))
        }
        val card = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dpPx(24), dpPx(20), dpPx(24), dpPx(20))
            background = GradientDrawable().apply {
                setColor(Color.parseColor("#090D16"))
                cornerRadius = dpPx(16).toFloat()
                setStroke(dpPx(1), Color.parseColor("#1F2937"))
            }
        }
        val dlgWidth = minOf(dpPx(540), (resources.displayMetrics.widthPixels * 0.90f).toInt())
        val scroll = ScrollView(this).apply {
            isVerticalScrollBarEnabled = false
            addView(card)
            layoutParams = FrameLayout.LayoutParams(dlgWidth, ViewGroup.LayoutParams.WRAP_CONTENT, Gravity.CENTER)
        }
        card.addView(TextView(this).apply {
            text = "Pista de Audio"
            textSize = 20f
            setTextColor(Color.WHITE)
            setTypeface(typeface, Typeface.BOLD)
            setPadding(0, 0, 0, dpPx(12))
        })

        labels.forEachIndexed { which, label ->
            val selected = (which == activeAudioIndex)
            val rowBtn = TextView(this).apply {
                text = if (selected) "✓  $label" else "    $label"
                textSize = 15f
                setPadding(dpPx(16), dpPx(12), dpPx(16), dpPx(12))
                isFocusable = true
                isFocusableInTouchMode = true
                isClickable = true
                layoutParams = LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT).apply {
                    bottomMargin = dpPx(8)
                }
                styleSubChip(this, selected, false)
                setOnFocusChangeListener { _, f -> styleSubChip(this, selected, f) }
                setOnClickListener {
                    dlg.dismiss()
                    if (isDirect && which < nativeGroups.size) {
                        val (grp, trkIdx) = nativeGroups[which]
                        val builder = p.trackSelectionParameters.buildUpon()
                            .setTrackTypeDisabled(C.TRACK_TYPE_AUDIO, false)
                            .setOverrideForType(TrackSelectionOverride(grp.mediaTrackGroup, trkIdx))
                        p.trackSelectionParameters = builder.build()
                        activeAudioIndex = which
                        ToastMessage.show(this@PlayerActivity, "Audio: $label")
                        return@setOnClickListener
                    }

                    val targetIdx = if (which < tracks.size) tracks[which].index else which
                    val currentMs = currentRealVideoPositionMs(p).coerceAtLeast(0L)
                    val current = currentMs / 1000L
                    ToastMessage.show(this@PlayerActivity, "Cambiando pista…")
                    worker.execute {
                        try {
                            val mediaId = intent.getIntExtra("media_id", -1)
                            val relPath = intent.getStringExtra("path").orEmpty()
                            val title = intent.getStringExtra("title").orEmpty()
                            val api = KrakenApi(this@PlayerActivity)
                            api.stopPlayback(intent.getStringExtra("sid").orEmpty())
                            val playback = if (mediaId > 0) {
                                val video = TvVideo(mediaId, title, relPath, null, "", null, false)
                                api.startPlayback(video, current, targetIdx, forceHls = true, quality = activeQuality)
                            } else if (relPath.isNotBlank()) {
                                api.startPlaybackByPath(relPath, title, current, targetIdx, forceHls = true, quality = activeQuality)
                            } else {
                                error("No se encontró identificador del video")
                            }
                            runOnUiThread {
                                activeAudioIndex = which
                                intent.putExtra("url", playback.url)
                                intent.putExtra("direct", playback.direct)
                                intent.putExtra("virtual_vod", playback.virtualVod)
                                intent.putExtra("quality", playback.quality)
                                intent.putExtra("sid", playback.sessionId)
                                intent.putExtra("token", playback.token)
                                intent.putExtra("subtitles", playback.subtitleTracks.joinToString("\n") { listOf(it.url, it.language, it.title, it.mime).joinToString("\t") })
                                if (playback.audioTracks.isNotEmpty()) {
                                    intent.putExtra("audio_tracks", playback.audioTracks.joinToString("\n") { listOf(it.index, it.language, it.title).joinToString("\t") })
                                }
                                if (playback.durationSeconds > 0L) {
                                    knownDurationMs = playback.durationSeconds * 1000L
                                }
                                resumePositionMs = currentMs
                                hlsStartOffsetMs = if (playback.direct || playback.virtualVod) 0L else (playback.startOffsetSeconds * 1000L)
                                releasePlayer(); initPlayer()
                            }
                        } catch (e: Exception) {
                            runOnUiThread { ToastMessage.show(this@PlayerActivity, e.message ?: "No se pudo cambiar el audio") }
                        }
                    }
                }
            }
            card.addView(rowBtn)
            if (selected) rowBtn.requestFocus()
        }

        val closeBtn = TextView(this).apply {
            text = "Cerrar"
            textSize = 14f
            gravity = Gravity.CENTER
            setPadding(dpPx(16), dpPx(10), dpPx(16), dpPx(10))
            isFocusable = true
            isClickable = true
            setOnClickListener { dlg.dismiss() }
        }
        styleSubChip(closeBtn, false, false)
        closeBtn.setOnFocusChangeListener { _, f -> styleSubChip(closeBtn, false, f) }
        card.addView(closeBtn)

        root.addView(scroll)
        dlg.setContentView(root)
        dlg.show()
    }

    private fun saveFinalProgress() {
        val p = player ?: return
        val id = intent.getIntExtra("media_id", -1)
        if (id < 0) return
        val pos = currentRealVideoPositionMs(p) / 1000
        val duration = currentRealVideoDurationMs(p) / 1000
        if (pos > 0) {
            worker.execute { KrakenApi(this).saveProgress(id, pos, duration) }
        }
    }

    private fun releasePlayer() {
        playerView.player = null
        player?.release()
        player = null
    }

    override fun dispatchKeyEvent(event: KeyEvent): Boolean {
        val p = player ?: return super.dispatchKeyEvent(event)
        val isAudio = intent.getBooleanExtra("audio_mode", false)
        if (event.action != KeyEvent.ACTION_DOWN) return super.dispatchKeyEvent(event)

        if (isAudio) {
            when (event.keyCode) {
                KeyEvent.KEYCODE_MEDIA_PLAY_PAUSE -> { togglePlayPause(); return true }
                KeyEvent.KEYCODE_MEDIA_PLAY -> { setPlaying(true); return true }
                KeyEvent.KEYCODE_MEDIA_PAUSE -> { setPlaying(false); return true }
                KeyEvent.KEYCODE_MEDIA_REWIND, KeyEvent.KEYCODE_MEDIA_SKIP_BACKWARD -> { seekRelative(-10_000); return true }
                KeyEvent.KEYCODE_MEDIA_FAST_FORWARD, KeyEvent.KEYCODE_MEDIA_SKIP_FORWARD -> { seekRelative(10_000); return true }
                KeyEvent.KEYCODE_MEDIA_PREVIOUS -> { playPreviousTrack(); return true }
                KeyEvent.KEYCODE_MEDIA_NEXT -> { playNextTrack(); return true }
                KeyEvent.KEYCODE_DPAD_CENTER, KeyEvent.KEYCODE_ENTER -> {
                    val focused = currentFocus
                    if (focused == audioProgress) {
                        togglePlayPause()
                        return true
                    }
                    if (focused != null && (focused == btnPrev || focused == btnRewind || focused == btnPlayPause || focused == btnForward || focused == btnNext || focused == btnLyrics)) {
                        focused.performClick()
                    } else {
                        togglePlayPause()
                    }
                    return true
                }
                KeyEvent.KEYCODE_DPAD_UP -> {
                    val focused = currentFocus
                    if (focused != null && (focused == btnPrev || focused == btnRewind || focused == btnPlayPause || focused == btnForward || focused == btnNext || focused == btnLyrics)) {
                        audioProgress.requestFocus()
                        return true
                    }
                }
                KeyEvent.KEYCODE_DPAD_DOWN -> {
                    if (currentFocus == audioProgress) {
                        btnPlayPause.requestFocus()
                        return true
                    }
                }
                KeyEvent.KEYCODE_DPAD_LEFT -> {
                    val focused = currentFocus
                    if (focused == audioProgress) {
                        seekRelative(-10_000)
                        return true
                    } else if (focused == btnPlayPause) {
                        btnRewind.requestFocus()
                        return true
                    }
                }
                KeyEvent.KEYCODE_DPAD_RIGHT -> {
                    val focused = currentFocus
                    if (focused == audioProgress) {
                        seekRelative(10_000)
                        return true
                    } else if (focused == btnPlayPause) {
                        btnForward.requestFocus()
                        return true
                    }
                }
                KeyEvent.KEYCODE_BACK -> {
                    finish()
                    return true
                }
            }
            return super.dispatchKeyEvent(event)
        }

        // Modo Video (Leanback / ExoPlayer Controller)
        val controlsVisible = playerView.isControllerFullyVisible
        if (event.keyCode == KeyEvent.KEYCODE_CAPTIONS || event.keyCode == KeyEvent.KEYCODE_MENU || event.keyCode == KeyEvent.KEYCODE_PROG_YELLOW) {
            showSubtitleSettingsDialog()
            return true
        }
        if (controlsVisible && videoTopActions.visibility == View.VISIBLE) {
            val topBtns = listOf(btnAudio, btnSubs, btnQuality, btnShareVideo).filter { it.visibility == View.VISIBLE }
            val focusedId = currentFocus?.id
            if (event.keyCode == KeyEvent.KEYCODE_DPAD_UP && focusedId == androidx.media3.ui.R.id.exo_progress) {
                topBtns.firstOrNull()?.requestFocus(); return true
            }
            val topIdx = topBtns.indexOfFirst { it == currentFocus }
            if (topIdx >= 0) {
                when (event.keyCode) {
                    KeyEvent.KEYCODE_DPAD_LEFT -> if (topIdx > 0) { topBtns[topIdx - 1].requestFocus(); return true }
                    KeyEvent.KEYCODE_DPAD_RIGHT -> if (topIdx < topBtns.lastIndex) { topBtns[topIdx + 1].requestFocus(); return true }
                    KeyEvent.KEYCODE_DPAD_DOWN -> { playerView.requestFocus(); return true }
                    KeyEvent.KEYCODE_DPAD_CENTER, KeyEvent.KEYCODE_ENTER -> { currentFocus?.performClick(); return true }
                }
            }
        }
        when (event.keyCode) {
            KeyEvent.KEYCODE_MEDIA_AUDIO_TRACK -> { showAudioTracks(); return true }
            KeyEvent.KEYCODE_DPAD_LEFT, KeyEvent.KEYCODE_MEDIA_REWIND -> if (!controlsVisible) { p.seekBack(); playerView.showController(); return true }
            KeyEvent.KEYCODE_DPAD_RIGHT, KeyEvent.KEYCODE_MEDIA_FAST_FORWARD -> if (!controlsVisible) { p.seekForward(); playerView.showController(); return true }
            KeyEvent.KEYCODE_DPAD_CENTER, KeyEvent.KEYCODE_ENTER -> if (!controlsVisible) { p.playWhenReady = !p.playWhenReady; playerView.showController(); return true }
            KeyEvent.KEYCODE_DPAD_UP, KeyEvent.KEYCODE_DPAD_DOWN -> if (!controlsVisible) { playerView.showController(); return true }
            KeyEvent.KEYCODE_BACK -> if (controlsVisible) { playerView.hideController(); return true }
        }
        return super.dispatchKeyEvent(event)
    }

    override fun onUserLeaveHint() {
        super.onUserLeaveHint()
        if (!BuildConfig.IS_TV_FLAVOR &&
            !intent.getBooleanExtra("audio_mode", false) &&
            android.os.Build.VERSION.SDK_INT >= android.os.Build.VERSION_CODES.O &&
            player?.isPlaying == true
        ) {
            runCatching {
                enterPictureInPictureMode(android.app.PictureInPictureParams.Builder().build())
            }
        }
    }

    override fun onDestroy() {
        worker.shutdown()
        super.onDestroy()
    }
}

private object ToastMessage {
    fun show(activity: android.content.Context, message: String) =
        android.widget.Toast.makeText(activity, message, android.widget.Toast.LENGTH_SHORT).show()
}
