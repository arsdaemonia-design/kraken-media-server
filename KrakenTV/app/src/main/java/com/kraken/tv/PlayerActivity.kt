package com.kraken.tv

import android.content.Context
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
import android.graphics.Color
import android.view.ViewGroup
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
import androidx.media3.common.Player
import androidx.media3.ui.DefaultTimeBar
import androidx.media3.ui.PlayerView
import androidx.media3.ui.TimeBar
import org.json.JSONObject
import com.bumptech.glide.Glide
import com.bumptech.glide.load.model.GlideUrl
import com.bumptech.glide.load.model.LazyHeaders
import java.util.concurrent.Executors
import java.util.concurrent.atomic.AtomicBoolean
import java.util.regex.Pattern

data class LrcLine(val timeMs: Long, val text: String, var view: TextView? = null)

private const val LYRIC_IDLE = 0x73FFFFFF
private val LYRIC_ACTIVE = 0xFF34D399.toInt()

class PlayerActivity : AppCompatActivity(), RadarCommandListener {
    companion object {
        fun videoIntent(context: Context, playback: Playback, video: TvVideo, resume: Long): Intent =
            Intent(context, PlayerActivity::class.java)
                .putExtra("url", playback.url)
                .putExtra("direct", playback.direct)
                .putExtra("virtual_vod", playback.virtualVod)
                .putExtra("quality", playback.quality)
                .putExtra("title", playback.title)
                .putExtra("media_id", playback.mediaId)
                .putExtra("path", video.path)
                .putExtra("sid", playback.sessionId)
                .putExtra("token", playback.token)
                .putExtra("resume_seconds", resume)
                .putExtra("duration_seconds", playback.durationSeconds.takeIf { it > 0L } ?: video.durationSeconds)
                .putExtra("start_offset_seconds", playback.startOffsetSeconds)
                .putExtra("audio_mode", false)
                .putExtra("subtitles", playback.subtitleTracks.joinToString("\n") { listOf(it.url, it.language, it.title, it.mime).joinToString("\t") })
                .putExtra("audio_tracks", playback.audioTracks.joinToString("\n") { listOf(it.index, it.language, it.title).joinToString("\t") })
                .putExtra("selected_audio_track", playback.selectedAudioTrack)
    }

    private lateinit var playerView: PlayerView
    private lateinit var audioArtwork: ImageView
    private lateinit var audioTitle: TextView
    private lateinit var audioSubtitle: TextView
    private var audioWaveform: WaveformVisualizerView? = null

    // Audio Controls & Timeline Views
    private lateinit var audioCurrentTime: TextView
    private lateinit var audioDuration: TextView
    private lateinit var audioProgress: SeekBar
    private lateinit var btnPrev: RoundIconButton
    private lateinit var btnRewind: RoundIconButton
    private lateinit var btnPlayPause: RoundIconButton
    private lateinit var btnForward: RoundIconButton
    private lateinit var btnNext: RoundIconButton
    private lateinit var btnLyrics: RoundIconButton
    private lateinit var btnShuffle: RoundIconButton
    private lateinit var btnRepeat: RoundIconButton
    private lateinit var audioUpNext: TextView
    private var lyricsWanted = true
    private var lyricsRequest = 0
    private var audioFailures = 0
    private var isUserSeeking: Boolean = false
    private var fallbackTriggered: Boolean = false
    private var subtitleFallbackDone: Boolean = false

    // Lyrics & Karaoke Views
    private lateinit var lyricsScroll: ScrollView
    private lateinit var lyricsContainer: LinearLayout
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
        return intent.getBooleanExtra("audio_mode", false) ||
            intent.getBooleanExtra("direct", false) || intent.getBooleanExtra("virtual_vod", false)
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
                    updateOsdTimeline(p, realPosMs, realDurMs)
                    updateNextEpisodeCard(p, realPosMs, realDurMs)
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
            findViewById<View>(R.id.audio_ambient).visibility = View.VISIBLE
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
            btnShuffle = findViewById(R.id.btn_shuffle)
            btnRepeat = findViewById(R.id.btn_repeat)
            audioUpNext = findViewById(R.id.audio_up_next)
            audioArtwork.outlineProvider = object : android.view.ViewOutlineProvider() {
                override fun getOutline(view: View, outline: android.graphics.Outline) =
                    outline.setRoundRect(0, 0, view.width, view.height, TvUi.dp(this@PlayerActivity, 14).toFloat())
            }
            audioArtwork.clipToOutline = true

            // Lyrics & Karaoke
            lyricsScroll = findViewById(R.id.lyrics_scroll)
            lyricsContainer = findViewById(R.id.lyrics_container)

            setupAudioControls()
            loadCurrentTrackUi()
            loadLyrics(intent.getIntExtra("media_id", -1))
        }

        SubtitlePrefs.applyTo(playerView.subtitleView, this)
        playerView.isFocusable = !isAudio
        playerView.isFocusableInTouchMode = !isAudio
        if (!isAudio) setupVideoOsd()
    }

    private fun setupAudioControls() {
        btnPlayPause.setOnClickListener { togglePlayPause() }
        btnRewind.setOnClickListener { seekRelative(-10_000) }
        btnForward.setOnClickListener { seekRelative(10_000) }
        btnPrev.setOnClickListener { playPreviousTrack() }
        btnNext.setOnClickListener { playNextTrack() }
        btnLyrics.setOnClickListener {
            if (lyricsContainer.childCount == 0) {
                ToastMessage.show(this, "No hay letra para esta canción")
            } else {
                lyricsWanted = !lyricsWanted
                refreshLyricsVisibility()
            }
        }
        btnShuffle.setOnClickListener { PlayerQueue.toggleShuffle(); refreshQueueUi() }
        btnRepeat.setOnClickListener { PlayerQueue.repeat = !PlayerQueue.repeat; refreshQueueUi() }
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
            val cover = GlideUrl(coverUrl, coverHeaders)
            Glide.with(this).load(cover)
                .placeholder(R.drawable.poster_placeholder).error(R.drawable.poster_placeholder)
                .into(audioArtwork)
            // Muy reducida a propósito: al ampliarla queda desenfocada y sirve de fondo.
            Glide.with(this).load(cover).override(24, 14).centerCrop().into(findViewById(R.id.audio_ambient))
        } else {
            audioArtwork.setImageResource(R.drawable.poster_placeholder)
        }
        refreshQueueUi()
    }

    private fun refreshQueueUi() {
        btnPrev.alpha = if (PlayerQueue.hasPrevious()) 1.0f else 0.4f
        btnNext.alpha = if (PlayerQueue.hasNext()) 1.0f else 0.4f
        btnShuffle.accented = PlayerQueue.shuffled
        btnRepeat.accented = PlayerQueue.repeat
        audioUpNext.text = PlayerQueue.peekNext()?.let { next ->
            "A continuación: " + listOf(next.title, next.artist).filter(String::isNotBlank).joinToString(" · ")
        }.orEmpty()
    }

    private fun refreshLyricsVisibility() {
        val available = lyricsContainer.childCount > 0
        lyricsScroll.visibility = if (available && lyricsWanted) View.VISIBLE else View.GONE
        btnLyrics.alpha = if (available) 1f else 0.4f
        btnLyrics.accented = available && lyricsWanted
    }

    private fun loadLyrics(mediaId: Int) {
        val request = ++lyricsRequest
        parsedLyrics.clear()
        activeLrcIndex = -1
        lyricsContainer.removeAllViews()
        lyricsScroll.scrollTo(0, 0)
        refreshLyricsVisibility()

        val title = intent.getStringExtra("title").orEmpty()
        val artist = intent.getStringExtra("audio_artist").orEmpty()
        val path = intent.getStringExtra("audio_path").orEmpty()

        worker.execute {
            val resp = KrakenApi(this).getLyrics(mediaId, title, artist, path)
            runOnUiThread {
                // Si ya suena otra canción, esta letra llega tarde y no debe pintarse.
                if (isFinishing || isDestroyed || request != lyricsRequest || !resp.found) return@runOnUiThread
                if (resp.hasSync && resp.syncedText.isNotBlank()) parseLrcText(resp.syncedText)
                if (parsedLyrics.isEmpty() && resp.plainText.isNotBlank()) {
                    lyricsContainer.addView(TvUi.text(this, resp.plainText, 18f, 0xFFE2E8F0.toInt(), lines = Int.MAX_VALUE).apply {
                        ellipsize = null
                        setLineSpacing(0f, 1.35f)
                    })
                }
                refreshLyricsVisibility()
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

        for (line in parsedLyrics) {
            val tv = TextView(this).apply {
                text = line.text
                setTextColor(LYRIC_IDLE)
                textSize = 21f
                setTypeface(typeface, android.graphics.Typeface.BOLD)
                val pad = TvUi.dp(this@PlayerActivity, 7)
                setPadding(0, pad, 0, pad)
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
                parsedLyrics[activeLrcIndex].view?.setTextColor(LYRIC_IDLE)
            }
            activeLrcIndex = newIndex
            if (activeLrcIndex in parsedLyrics.indices) {
                val activeView = parsedLyrics[activeLrcIndex].view
                activeView?.let { v ->
                    v.setTextColor(LYRIC_ACTIVE)
                    val targetY = (v.top + v.height / 2 - lyricsScroll.height / 2).coerceAtLeast(0)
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
        setPlayIcon(btnPlayPause, player?.isPlaying == true)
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
            restartStream(resumePositionMs)
        } else initPlayer()
        handler.postDelayed(progressSaver, 10_000)
        handler.post(tickerRunnable)
    }

    override fun onStop() {
        stopped = true
        TvRadarManager.clearListener(this)
        handler.removeCallbacks(progressSaver)
        handler.removeCallbacks(tickerRunnable)
        resumePositionMs = player?.let { currentRealVideoPositionMs(it) } ?: resumePositionMs
        if (intent.getBooleanExtra("audio_mode", false)) joinPaused = player?.playWhenReady == false
        returningFromBackground = true
        saveFinalProgress()
        releasePlayer()
        streamGen++
        stopOwnStream()
        if (isFinishing) leaveRoomQuietly()
        super.onStop()
    }

    /** Detiene la conversión que abrió este reproductor. La de una sala ajena nunca se guarda en `sid`. */
    private fun stopOwnStream() {
        val sid = intent.getStringExtra("sid").orEmpty()
        intent.putExtra("sid", "")
        if (sid.isNotBlank()) worker.execute { KrakenApi(this).stopPlayback(sid) }
    }

    /**
     * Pide de nuevo el stream en `positionMs`: lo usan los cambios de audio, calidad, episodio y sala,
     * los saltos fuera de lo ya convertido y la vuelta desde segundo plano.
     */
    private fun restartStream(
        positionMs: Long,
        audioIndex: Int = activeAudioIndex,
        quality: String = activeQuality,
        forceHls: Boolean = false,
        mediaChanged: Boolean = false,
        onReady: (() -> Unit)? = null
    ) {
        val gen = ++streamGen
        val mediaId = intent.getIntExtra("media_id", -1)
        val path = intent.getStringExtra("path").orEmpty()
        val title = intent.getStringExtra("title").orEmpty()
        val room = currentRoom()
        val asGuest = room != null && !isRoomHost()
        val sharedSid = if (asGuest) room!!.hlsSid else ""
        val wantedQuality = if (asGuest) room!!.quality else quality
        val wantedAudio = if (asGuest) room!!.audioTrack else audioIndex
        val hostSharesHls = room != null && !asGuest && room.hlsSid.isNotBlank() && !mediaChanged
        val hls = forceHls || wantedQuality != "original" || wantedAudio > 0 || hostSharesHls
        val transcode = needsTranscode && wantedQuality == "original" && sharedSid.isBlank()
        val restoreSub = if (mediaChanged) null else activeSubtitleIndex
        stopOwnStream()
        worker.execute {
            try {
                val api = KrakenApi(this)
                val start = (positionMs / 1000L).coerceAtLeast(0L)
                val playback = if (mediaId > 0) {
                    api.startPlayback(TvVideo(mediaId, title, path, null, "", null, false), start, wantedAudio, transcode, hls, wantedQuality, sharedSid)
                } else {
                    api.startPlaybackByPath(path, title, start, wantedAudio, transcode, hls, wantedQuality, sharedSid)
                }
                runOnUiThread {
                    if (gen != streamGen || stopped || isDestroyed) {
                        if (playback.sessionId.isNotBlank() && !worker.isShutdown) worker.execute { KrakenApi(this).stopPlayback(playback.sessionId) }
                        return@runOnUiThread
                    }
                    activeAudioIndex = wantedAudio
                    activeQuality = playback.quality
                    intent.putExtra("url", playback.url)
                    intent.putExtra("direct", playback.direct)
                    intent.putExtra("virtual_vod", playback.virtualVod)
                    intent.putExtra("quality", playback.quality)
                    intent.putExtra("sid", playback.sessionId)
                    intent.putExtra("token", playback.token)
                    intent.putExtra("subtitles", playback.subtitleTracks.joinToString("\n") { listOf(it.url, it.language, it.title, it.mime).joinToString("\t") })
                    if (mediaChanged || playback.audioTracks.isNotEmpty()) {
                        intent.putExtra("audio_tracks", playback.audioTracks.joinToString("\n") { listOf(it.index, it.language, it.title).joinToString("\t") })
                    }
                    if (playback.durationSeconds > 0L) knownDurationMs = playback.durationSeconds * 1000L
                    activeSubtitleIndex = null
                    pendingRestoreSubtitleIndex = restoreSub
                    resumePositionMs = positionMs
                    hlsStartOffsetMs = if (playback.direct || playback.virtualVod) 0L else (playback.startOffsetSeconds * 1000L)
                    releasePlayer()
                    initPlayer()
                    updateOsdInfo()
                    if (room != null && !asGuest) announceStreamToRoom(mediaChanged)
                    onReady?.invoke()
                }
            } catch (e: Exception) {
                runOnUiThread { if (gen == streamGen && !isDestroyed) ToastMessage.show(this, e.message ?: "No se pudo cargar el video") }
            }
        }
    }

    /** Cambia de película o episodio sin salir del reproductor. */
    private fun loadVideo(mediaId: Int, title: String, path: String, startMs: Long) {
        saveFinalProgress()
        player?.pause()
        val keepNativeAudio = intent.getBooleanExtra("direct", false)
        pendingNativeAudio = if (keepNativeAudio && activeAudioIndex > 0) activeAudioIndex else null
        intent.putExtra("media_id", mediaId)
        intent.putExtra("title", title)
        intent.putExtra("path", path)
        knownDurationMs = 0L
        fallbackTriggered = false
        needsTranscode = false
        subtitleFallbackDone = false
        endRetried = false
        nextDismissed = false
        nextCard.visibility = View.GONE
        updateOsdInfo()
        restartStream(startMs, audioIndex = if (keepNativeAudio) 0 else activeAudioIndex, mediaChanged = true)
        loadEpisodeQueue()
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
        val loading = findViewById<TentacleLoadingView>(R.id.player_loading)
        if (!isAudio) loading.show("Preparando el video…", "El servidor está convirtiendo el video. Puede tardar un poco…")
        player = ExoPlayer.Builder(this, renderers).setMediaSourceFactory(sourceFactory).setLoadControl(loadControl)
            .setSeekBackIncrementMs(10_000).setSeekForwardIncrementMs(10_000).build().also { p ->
                playerView.player = p
                p.addListener(object : androidx.media3.common.Player.Listener {
                    override fun onIsPlayingChanged(isPlaying: Boolean) {
                        audioWaveform?.setPlaying(isPlaying)
                        if (isAudio) setPlayIcon(btnPlayPause, isPlaying) else setPlayIcon(osdPlay, p.playWhenReady)
                    }

                    override fun onPlayWhenReadyChanged(playWhenReady: Boolean, reason: Int) {
                        if (isAudio) return
                        setPlayIcon(osdPlay, playWhenReady)
                        scheduleOsdHide()
                        if (reason == Player.PLAY_WHEN_READY_CHANGE_REASON_USER_REQUEST) sendRoomSync(if (playWhenReady) "play" else "pause")
                    }

                    override fun onPositionDiscontinuity(oldPosition: Player.PositionInfo, newPosition: Player.PositionInfo, reason: Int) {
                        if (!isAudio && reason == Player.DISCONTINUITY_REASON_SEEK) sendRoomSync("seek")
                    }

                    override fun onRenderedFirstFrame() = loading.hide()

                    override fun onPlaybackStateChanged(playbackState: Int) {
                        if (playbackState == Player.STATE_READY) audioFailures = 0
                        if (playbackState == Player.STATE_ENDED) onPlaybackEnded(p, isAudio)
                    }

                    override fun onTracksChanged(tracks: androidx.media3.common.Tracks) {
                        if (isAudio) return
                        pendingRestoreSubtitleIndex?.let { restoreIdx ->
                            if (currentKrakenSubtitleGroups(p).containsKey(restoreIdx)) {
                                pendingRestoreSubtitleIndex = null
                                selectKrakenSubtitle(p, restoreIdx)
                            }
                        }
                        pendingNativeAudio?.let { which ->
                            val groups = currentAudioTrackGroups(p)
                            if (intent.getBooleanExtra("direct", false) && which < groups.size) {
                                pendingNativeAudio = null
                                activeAudioIndex = which
                                selectNativeAudio(p, groups[which])
                            }
                        }
                        if (fallbackTriggered || currentRoom()?.let { !isRoomHost() } == true) return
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
                            loading.hide()
                            if (!isAudio) {
                                ToastMessage.show(this@PlayerActivity, "No se pudo reproducir este video")
                            } else if (++audioFailures < 3 && PlayerQueue.hasNext()) {
                                ToastMessage.show(this@PlayerActivity, "No se pudo reproducir \"${intent.getStringExtra("title").orEmpty()}\"; paso a la siguiente")
                                playNextTrack()
                            } else {
                                ToastMessage.show(this@PlayerActivity, "No se pudo reproducir la música. Revisa la conexión con el servidor.")
                            }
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
                syncMuted = true
                // En Direct Play (.mp4/.webm/.m4v) y Virtual VOD el timeline ya es absoluto;
                // en HLS por evento desde -ss, NO hacer seekTo o saltaríamos al doble del tiempo.
                if (usesAbsoluteTimeline() && resumePositionMs > 0) {
                    p.seekTo(resumePositionMs)
                } else if (!isAudio && currentRoom() != null && resumePositionMs > hlsStartOffsetMs + 2_000L) {
                    // El stream de la sala empezó antes de que entráramos: colocarse donde va el organizador.
                    p.seekTo(resumePositionMs - hlsStartOffsetMs)
                }
                p.playWhenReady = !joinPaused
                joinPaused = false
                syncMuted = false
                if (isAudio) btnPlayPause.requestFocus()
                else if (videoOsd.visibility != View.VISIBLE) playerView.requestFocus()
            }
    }

    private fun triggerTranscodeFallback(p: ExoPlayer, toastText: String) {
        if (fallbackTriggered) return
        if (intent.getStringExtra("path").isNullOrBlank()) {
            val fromUrl = intent.getStringExtra("url")?.substringAfter("/descargas/", "")?.substringBefore("?").orEmpty()
            intent.putExtra("path", Uri.decode(fromUrl))
        }
        if (intent.getIntExtra("media_id", -1) <= 0 && intent.getStringExtra("path").isNullOrBlank()) return
        fallbackTriggered = true
        needsTranscode = true
        ToastMessage.show(this, toastText)
        restartStream(currentRealVideoPositionMs(p).coerceAtLeast(resumePositionMs))
    }

    private fun setPlayIcon(button: RoundIconButton, playing: Boolean) {
        if (playing) button.set(R.drawable.ic_tv_pause, "Pausa") else button.set(R.drawable.ic_tv_play, "Reproducir")
    }

    fun togglePlayPause() {
        val p = player ?: return
        setPlaying(!p.playWhenReady)
    }

    fun setPlaying(play: Boolean) {
        val p = player ?: return
        val isAudio = intent.getBooleanExtra("audio_mode", false)
        if (!isAudio && !canControlRoom()) return
        p.playWhenReady = play
        if (isAudio) setPlayIcon(btnPlayPause, play)
    }

    fun seekRelative(deltaMs: Long) {
        val p = player ?: return
        if (!intent.getBooleanExtra("audio_mode", false)) {
            if (canControlRoom()) seekToReal(currentRealVideoPositionMs(p) + deltaMs)
            return
        }
        val newPos = (p.currentPosition + deltaMs).coerceIn(0, p.duration.coerceAtLeast(0))
        p.seekTo(newPos)
        updateAudioTimeline(newPos, p.duration.coerceAtLeast(0))
    }

    /** Salta a un minuto real del video, aunque el stream convertido empiece más adelante. */
    private fun seekToReal(targetMs: Long) {
        val p = player ?: return
        val total = currentRealVideoDurationMs(p)
        val target = targetMs.coerceIn(0L, if (total > 0) (total - 1_000L).coerceAtLeast(0L) else Long.MAX_VALUE)
        if (usesAbsoluteTimeline()) {
            p.seekTo(target)
            return
        }
        val relative = target - hlsStartOffsetMs
        val available = p.duration.coerceAtLeast(0L)
        when {
            relative >= 0L && available > 0L && relative <= available - 1_500L -> p.seekTo(relative)
            // El stream lo mueve el organizador; su aviso de cambio llega aparte.
            currentRoom() != null && !isRoomHost() -> p.seekTo(relative.coerceIn(0L, (available - 1_500L).coerceAtLeast(0L)))
            else -> restartStream(target)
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
            ToastMessage.show(this, reason)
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
            if (intent.getBooleanExtra("audio_mode", false)) p.seekTo(targetMs)
            else if (canControlRoom()) seekToReal(targetMs)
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
                ToastMessage.show(this, "Preparando: $title")
                if (!intent.getBooleanExtra("audio_mode", false)) {
                    if (currentRoom() == null || isRoomHost()) loadVideo(id, title, path, 0L)
                    return@runOnUiThread
                }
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
                ToastMessage.show(this, "Desde tu celular: $title")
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
        runOnUiThread { ToastMessage.show(this, "$sender: $message") }
    }
    override fun onRemoteEmoji(sender: String, emoji: String) {
        runOnUiThread { ToastMessage.show(this, "$sender reaccionó: $emoji") }
    }

    // ---------------------------------------------------------------------
    // Controles del video
    // ---------------------------------------------------------------------
    private lateinit var videoOsd: View
    private lateinit var osdTitle: TextView
    private lateinit var osdSubtitle: TextView
    private lateinit var osdPosition: TextView
    private lateinit var osdEnds: TextView
    private lateinit var osdTimebar: DefaultTimeBar
    private lateinit var osdPlay: RoundIconButton
    private lateinit var osdNext: RoundIconButton
    private lateinit var btnRoom: RoundIconButton
    private lateinit var nextCard: View
    private var activeSubtitleIndex: Int? = null
    private var pendingNativeAudio: Int? = null
    private var needsTranscode = false
    private var scrubbing = false
    private var endRetried = false
    private var nextDismissed = false
    private var streamGen = 0
    private var episodeQueue: List<TvEpisode> = emptyList()
    private var openPanel: SidePanel? = null
    private val hideOsdTask = Runnable { hideOsd() }

    private fun setupVideoOsd() {
        videoOsd = findViewById(R.id.video_osd)
        osdTitle = findViewById(R.id.osd_title)
        osdSubtitle = findViewById(R.id.osd_subtitle)
        osdPosition = findViewById(R.id.osd_position)
        osdEnds = findViewById(R.id.osd_ends)
        osdTimebar = findViewById(R.id.osd_timebar)
        osdPlay = findViewById(R.id.osd_play)
        osdNext = findViewById(R.id.osd_next)
        btnRoom = findViewById(R.id.btn_room)
        nextCard = findViewById(R.id.next_card)

        osdPlay.setOnClickListener { togglePlayPause() }
        findViewById<View>(R.id.osd_rewind).setOnClickListener { seekRelative(-10_000) }
        findViewById<View>(R.id.osd_forward).setOnClickListener { seekRelative(10_000) }
        osdNext.setOnClickListener { playNextEpisode() }
        findViewById<View>(R.id.btn_audio_tracks).setOnClickListener { showAudioTracks() }
        findViewById<View>(R.id.btn_subtitle_settings).setOnClickListener { showSubtitleSettingsDialog() }
        findViewById<View>(R.id.btn_video_quality).setOnClickListener { showVideoQualityDialog() }
        btnRoom.setOnClickListener { showRoomPanel() }
        findViewById<View>(R.id.btn_share_video).setOnClickListener { shareCurrentVideoLink() }
        findViewById<View>(R.id.next_play).setOnClickListener { playNextEpisode() }
        findViewById<View>(R.id.next_cancel).setOnClickListener { dismissNextCard() }
        if (isOfflineFile()) {
            // Un archivo descargado se ve sin servidor: no hay nada que convertir ni que compartir.
            listOf(R.id.btn_video_quality, R.id.btn_room, R.id.btn_share_video).forEach { findViewById<View>(it).visibility = View.GONE }
        }

        osdTimebar.setKeyTimeIncrement(10_000)
        osdTimebar.addListener(object : TimeBar.OnScrubListener {
            override fun onScrubStart(timeBar: TimeBar, position: Long) { scrubbing = true; showOsd() }
            override fun onScrubMove(timeBar: TimeBar, position: Long) { osdPosition.text = formatLong(position); scheduleOsdHide() }
            override fun onScrubStop(timeBar: TimeBar, position: Long, canceled: Boolean) {
                scrubbing = false
                if (!canceled && canControlRoom()) seekToReal(position)
            }
        })
        playerView.setOnClickListener { showOsd() }
        videoOsd.setOnClickListener { hideOsd() }
        updateOsdInfo()
        loadEpisodeQueue()
        joinPaused = intent.getBooleanExtra("room_paused", false)
        if (joinPaused || !intent.getBooleanExtra("open_room", false)) showOsd()
        else handler.postDelayed({ if (!isFinishing && !stopped && currentRoom() == null) { showOsd(); showRoomPanel() } }, 1_200)
    }

    override fun onRoomInvite(invite: RoomInvite) {
        ToastMessage.show(this, "${invite.sender} te invita a una sala. Entra desde Salas, en Inicio.")
    }

    private fun isOfflineFile() = intent.getStringExtra("url").orEmpty().startsWith("file:")

    private fun formatLong(ms: Long): String {
        val total = (ms / 1000).coerceAtLeast(0)
        val h = total / 3600
        return if (h > 0) String.format(java.util.Locale.US, "%d:%02d:%02d", h, (total % 3600) / 60, total % 60) else formatTime(ms)
    }

    private fun updateOsdInfo() {
        if (!::osdTitle.isInitialized) return
        osdTitle.text = intent.getStringExtra("title").orEmpty()
        val id = intent.getIntExtra("media_id", -1)
        val path = intent.getStringExtra("path").orEmpty()
        val episode = episodeQueue.firstOrNull { (id > 0 && it.id == id) || it.path == path }
        val room = currentRoom()
        val parts = listOfNotNull(
            episode?.let { e -> listOfNotNull(e.season, e.episodeNumber?.let { "Episodio $it" }).joinToString(" · ") },
            activeQuality.takeIf { it != "original" },
            room?.let { "Sala ${it.code} · ${it.members.size} ${if (it.members.size == 1) "persona" else "personas"}" },
            room?.takeIf { it.hostOnly && !isRoomHost() }?.let { "Controla ${it.hostName}" }
        )
        osdSubtitle.text = parts.joinToString("  ·  ")
        osdSubtitle.visibility = if (parts.isEmpty()) View.GONE else View.VISIBLE
        btnRoom.accented = room != null
        osdTimebar.isEnabled = room == null || isRoomHost() || !room.hostOnly
        osdNext.visibility = if (nextEpisode() != null && (room == null || isRoomHost())) View.VISIBLE else View.GONE
    }

    private fun updateOsdTimeline(p: ExoPlayer, posMs: Long, durMs: Long) {
        if (videoOsd.visibility != View.VISIBLE || scrubbing) return
        osdPosition.text = if (durMs > 0) "${formatLong(posMs)} / ${formatLong(durMs)}" else formatLong(posMs)
        osdEnds.text = if (durMs > posMs) {
            val end = java.util.Date(System.currentTimeMillis() + durMs - posMs)
            "Termina a las ${android.text.format.DateFormat.getTimeFormat(this).format(end)}"
        } else ""
        osdTimebar.setDuration(durMs)
        osdTimebar.setPosition(posMs)
        osdTimebar.setBufferedPosition(posMs + p.totalBufferedDuration)
    }

    private fun showOsd(focusTimeline: Boolean = false) {
        if (videoOsd.visibility != View.VISIBLE) {
            videoOsd.animate().cancel()
            videoOsd.alpha = 0f
            videoOsd.visibility = View.VISIBLE
            videoOsd.animate().alpha(1f).setDuration(160).start()
            if (focusTimeline && osdTimebar.isEnabled) osdTimebar.requestFocus() else osdPlay.requestFocus()
        }
        scheduleOsdHide()
    }

    private fun scheduleOsdHide() {
        handler.removeCallbacks(hideOsdTask)
        // En pausa los controles se quedan a la vista.
        if (player?.playWhenReady != false) handler.postDelayed(hideOsdTask, 5_000)
    }

    private fun hideOsd() {
        handler.removeCallbacks(hideOsdTask)
        if (videoOsd.visibility != View.VISIBLE) return
        if (scrubbing || openPanel?.isShowing == true) { scheduleOsdHide(); return }
        videoOsd.visibility = View.GONE
        if (nextCard.visibility == View.VISIBLE) findViewById<View>(R.id.next_play).requestFocus() else playerView.requestFocus()
    }

    private fun panel(title: String, build: SidePanel.() -> Unit) {
        openPanel?.dismiss()
        val panel = SidePanel(this, title, build)
        panel.onDismiss = { if (openPanel === panel) openPanel = null; scheduleOsdHide() }
        openPanel = panel
        panel.show()
    }

    private fun dispatchVideoKey(event: KeyEvent): Boolean {
        val visible = videoOsd.visibility == View.VISIBLE
        when (event.keyCode) {
            KeyEvent.KEYCODE_CAPTIONS, KeyEvent.KEYCODE_MENU, KeyEvent.KEYCODE_PROG_YELLOW -> { showSubtitleSettingsDialog(); return true }
            KeyEvent.KEYCODE_MEDIA_AUDIO_TRACK -> { showAudioTracks(); return true }
            KeyEvent.KEYCODE_MEDIA_PLAY_PAUSE -> { togglePlayPause(); showOsd(); return true }
            KeyEvent.KEYCODE_MEDIA_PLAY -> { setPlaying(true); return true }
            KeyEvent.KEYCODE_MEDIA_PAUSE -> { setPlaying(false); showOsd(); return true }
            KeyEvent.KEYCODE_MEDIA_REWIND, KeyEvent.KEYCODE_MEDIA_SKIP_BACKWARD -> { seekRelative(-10_000); showOsd(); return true }
            KeyEvent.KEYCODE_MEDIA_FAST_FORWARD, KeyEvent.KEYCODE_MEDIA_SKIP_FORWARD -> { seekRelative(10_000); showOsd(); return true }
            KeyEvent.KEYCODE_MEDIA_NEXT -> { playNextEpisode(); return true }
            KeyEvent.KEYCODE_BACK -> {
                if (visible) { hideOsd(); return true }
                if (nextCard.visibility == View.VISIBLE) { dismissNextCard(); return true }
                return false
            }
        }
        if (visible) { scheduleOsdHide(); return false }
        if (nextCard.visibility == View.VISIBLE) return false
        when (event.keyCode) {
            KeyEvent.KEYCODE_DPAD_CENTER, KeyEvent.KEYCODE_ENTER -> { togglePlayPause(); showOsd(); return true }
            KeyEvent.KEYCODE_DPAD_UP, KeyEvent.KEYCODE_DPAD_DOWN -> { showOsd(); return true }
            // La barra recibe el foco y el mismo toque ya empieza a moverla.
            KeyEvent.KEYCODE_DPAD_LEFT, KeyEvent.KEYCODE_DPAD_RIGHT -> { showOsd(focusTimeline = true); return !osdTimebar.isFocused }
        }
        return false
    }

    // ---------------------------------------------------------------------
    // Fin de la reproducción y siguiente episodio
    // ---------------------------------------------------------------------
    private fun onPlaybackEnded(p: ExoPlayer, isAudio: Boolean) {
        if (isAudio) {
            if (PlayerQueue.hasNext()) playNextTrack()
            return
        }
        val total = knownDurationMs
        val pos = currentRealVideoPositionMs(p)
        if (total > 0 && pos < total * 85 / 100 && !endRetried) {
            // La conversión se cortó antes de tiempo: retomarla en lugar de darla por vista.
            endRetried = true
            restartStream(pos)
            return
        }
        if (currentRoom() != null && !isRoomHost()) return
        if (nextEpisode() != null && !nextDismissed) playNextEpisode() else finish()
    }

    private fun loadEpisodeQueue() {
        val path = intent.getStringExtra("path").orEmpty().replace('\\', '/').trim('/')
        val seasonDir = Regex("(?i)(temporadas?|seasons?|temp(orada)?|s|t)[ ._-]*\\d{0,2}|ovas?|oads?|onas?|especiales|specials?")
        val looksLikeEpisode = Regex("(?i)s\\d{1,2}[ ._-]*e\\d{1,3}|\\b\\d{1,2}x\\d{2,3}\\b").containsMatchIn(path) ||
            path.split('/').dropLast(1).any { seasonDir.matches(it.trim()) }
        if (!looksLikeEpisode || isOfflineFile()) { episodeQueue = emptyList(); updateOsdInfo(); return }
        if (episodeQueue.any { it.path.trim('/') == path }) { updateOsdInfo(); return }
        val dirs = path.split('/').dropLast(1)
        val seasonAt = dirs.indexOfFirst { seasonDir.matches(it.trim()) }
        val root = (if (seasonAt > 0) dirs.take(seasonAt) else dirs.take(3)).joinToString("/")
        worker.execute {
            val episodes = runCatching { KrakenApi(this).fetchSeriesDetail(root).seasons.values.flatten() }.getOrDefault(emptyList())
            runOnUiThread {
                if (isDestroyed) return@runOnUiThread
                episodeQueue = episodes
                updateOsdInfo()
            }
        }
    }

    private fun nextEpisode(): TvEpisode? {
        val id = intent.getIntExtra("media_id", -1)
        val path = intent.getStringExtra("path").orEmpty().trim('/')
        val index = episodeQueue.indexOfFirst { (id > 0 && it.id == id) || it.path.trim('/') == path }
        return if (index >= 0) episodeQueue.getOrNull(index + 1) else null
    }

    private fun playNextEpisode() {
        val next = nextEpisode() ?: return
        if (!canChangeStream()) return
        ToastMessage.show(this, "Siguiente: ${next.title}")
        loadVideo(next.id, next.title, next.path, if (next.isFinished) 0L else next.progressSeconds * 1000L)
    }

    private fun updateNextEpisodeCard(p: ExoPlayer, posMs: Long, durMs: Long) {
        val remaining = durMs - posMs
        val next = nextEpisode()
        val due = next != null && !nextDismissed && durMs > 300_000 && remaining in 0..25_000 &&
            p.playbackState != Player.STATE_IDLE && (currentRoom() == null || isRoomHost())
        if (!due) { if (nextCard.visibility == View.VISIBLE) nextCard.visibility = View.GONE; return }
        findViewById<TextView>(R.id.next_label).text = "Siguiente episodio en ${remaining / 1000} s"
        if (nextCard.visibility != View.VISIBLE) {
            findViewById<TextView>(R.id.next_title).text = next!!.title
            nextCard.visibility = View.VISIBLE
            videoOsd.visibility = View.GONE
            findViewById<View>(R.id.next_play).requestFocus()
        }
    }

    private fun dismissNextCard() {
        nextDismissed = true
        nextCard.visibility = View.GONE
        playerView.requestFocus()
    }

    // ---------------------------------------------------------------------
    // Compartir y calidad
    // ---------------------------------------------------------------------
    private fun shareCurrentVideoLink() {
        val mediaId = intent.getIntExtra("media_id", -1)
        val path = intent.getStringExtra("path").orEmpty()
        val title = intent.getStringExtra("title").orEmpty().ifBlank { "Video" }
        if (mediaId <= 0 && path.isBlank()) {
            ToastMessage.show(this, "No se pudo identificar el video para compartir")
            return
        }
        ToastMessage.show(this, "Creando enlace…")
        worker.execute {
            try {
                val shareUrl = KrakenApi(this).createShareLink(mediaId, path, 24)
                runOnUiThread { if (!isFinishing) shareLink("Compartir video", "Mira \"$title\" en Kraken: $shareUrl", shareUrl, "Funciona durante 24 horas, sin cuenta.") }
            } catch (e: Exception) {
                runOnUiThread { ToastMessage.show(this, e.message ?: "No se pudo crear el enlace") }
            }
        }
    }

    /** En el teléfono abre el menú de compartir; en la TV enseña un QR para abrirlo con el celular. */
    private fun shareLink(heading: String, message: String, url: String, hint: String) {
        if (!BuildConfig.IS_TV_FLAVOR) {
            val send = Intent(Intent.ACTION_SEND).setType("text/plain").putExtra(Intent.EXTRA_TEXT, message)
            startActivity(Intent.createChooser(send, heading))
            return
        }
        openPanel?.dismiss()
        openPanel = showLinkPanel(this, heading, url, hint)
    }

    private val qualityOptions = listOf(
        "original" to "Original", "1080p" to "1080p · 6 Mbps", "720p" to "720p · 3 Mbps", "480p" to "480p · ahorro", "360p" to "360p · red lenta"
    )

    private fun showVideoQualityDialog() {
        val p = player ?: return
        if (!canChangeStream()) return
        panel("Calidad") {
            if (currentRoom() != null) note("El cambio se aplica a toda la sala.")
            qualityOptions.forEach { (key, label) ->
                option(label, selected = key == activeQuality) {
                    dismiss()
                    if (key == activeQuality) return@option
                    SessionStore.saveVideoQuality(this@PlayerActivity, key)
                    ToastMessage.show(this@PlayerActivity, "Cambiando a $label…")
                    restartStream(currentRealVideoPositionMs(p), quality = key)
                }
            }
        }
    }

    // ---------------------------------------------------------------------
    // Sala de Cine
    // ---------------------------------------------------------------------
    private val roomWorker = Executors.newSingleThreadExecutor()
    private var syncMuted = false
    private var joinPaused = false
    private var newRoomHostOnly = true
    private var newRoomPrivate = false
    private var newRoomGuests = true

    private fun currentRoom(): CinemaRoom? =
        RoomSession.room?.takeIf { it.id == intent.getStringExtra("room_id") }

    private fun isRoomHost() = currentRoom()?.hostSid == SessionStore.radarSessionId(this)

    private fun canControlRoom(): Boolean {
        val room = currentRoom() ?: return true
        if (isRoomHost() || !room.hostOnly) return true
        ToastMessage.show(this, "${room.hostName} controla la reproducción de esta sala")
        return false
    }

    /** Audio, calidad y episodio cambian el único stream de la sala: solo los mueve quien la organiza. */
    private fun canChangeStream(): Boolean {
        val room = currentRoom() ?: return true
        if (isRoomHost()) return true
        ToastMessage.show(this, "Solo ${room.hostName} puede cambiar esto en la sala")
        return false
    }

    private fun roomTask(task: (KrakenApi) -> Unit) {
        if (roomWorker.isShutdown) return
        roomWorker.execute {
            try { task(KrakenApi(this)) } catch (e: Exception) {
                runOnUiThread { if (!isDestroyed) ToastMessage.show(this, e.message ?: "No se pudo contactar con la sala") }
            }
        }
    }

    private fun sendRoomSync(action: String) {
        val room = currentRoom() ?: return
        val p = player ?: return
        if (syncMuted || (!isRoomHost() && room.hostOnly)) return
        val body = JSONObject().put("action", action).put("time", currentRealVideoPositionMs(p) / 1000.0).put("sent_at", System.currentTimeMillis())
        roomTask { it.roomControl(room.id, "sync", body) }
    }

    private fun announceStreamToRoom(mediaChanged: Boolean) {
        val room = currentRoom() ?: return
        val sid = intent.getStringExtra("sid").orEmpty()
        val shared = if (intent.getBooleanExtra("direct", false)) "" else sid
        val body = JSONObject().put("hls_sid", shared).put("quality", activeQuality).put("audio_track", activeAudioIndex)
            .put("time", resumePositionMs / 1000.0).put("is_playing", true)
        if (mediaChanged) body.put("media_id", intent.getIntExtra("media_id", -1)).put("path", intent.getStringExtra("path")).put("title", intent.getStringExtra("title"))
        RoomSession.room = room.copy(hlsSid = shared, quality = activeQuality, audioTrack = activeAudioIndex)
        roomTask { it.roomControl(room.id, if (mediaChanged) "change_media" else "stream_changed", body) }
    }

    private fun createRoom() {
        val p = player ?: return
        val path = intent.getStringExtra("path").orEmpty()
        val needsShared = intent.getBooleanExtra("direct", false) && !path.lowercase().let { it.endsWith(".mp4") || it.endsWith(".m4v") || it.endsWith(".webm") }
        ToastMessage.show(this, "Abriendo sala…")
        if (needsShared) {
            // Un MKV directo solo lo puede leer esta TV; la sala necesita el stream convertido.
            restartStream(currentRealVideoPositionMs(p), forceHls = true) { registerRoom() }
        } else registerRoom()
    }

    private fun registerRoom() {
        val p = player ?: return
        val hls = if (intent.getBooleanExtra("direct", false)) "" else intent.getStringExtra("sid").orEmpty()
        val id = intent.getIntExtra("media_id", -1)
        val path = intent.getStringExtra("path").orEmpty()
        val title = intent.getStringExtra("title").orEmpty()
        val time = currentRealVideoPositionMs(p) / 1000.0
        val playing = p.playWhenReady
        val quality = activeQuality
        val audio = activeAudioIndex
        roomTask { api ->
            val room = api.createRoom(id, path, title, hls, quality, audio, time, playing, newRoomHostOnly, newRoomGuests, newRoomPrivate)
            runOnUiThread {
                if (isFinishing || isDestroyed) { api.let { roomTask { a -> a.leaveRoom(room.id) } }; return@runOnUiThread }
                RoomSession.room = room
                intent.putExtra("room_id", room.id)
                updateOsdInfo()
                showRoomPanel()
            }
        }
    }

    private fun leaveRoomQuietly() {
        val room = currentRoom() ?: return
        RoomSession.room = null
        if (!roomWorker.isShutdown) roomWorker.execute { KrakenApi(this).leaveRoom(room.id) }
    }

    private fun showRoomPanel() {
        val room = currentRoom()
        when {
            room == null -> panel("Sala de Cine") {
                note("Ve este video a la vez con otras personas. Todos comparten la misma reproducción.")
                option("Crear sala", iconRes = R.drawable.ic_tv_rooms) { dismiss(); createRoom() }
                section("Opciones")
                toggle("Solo yo controlo", newRoomHostOnly, "Nadie más puede pausar ni adelantar", "Todos pueden pausar y adelantar") { newRoomHostOnly = it; refresh() }
                toggle("Entrada sin cuenta", newRoomGuests, "Tus amigos entran con el enlace y un apodo", "Solo entran usuarios de Kraken") { newRoomGuests = it; refresh() }
                toggle("Sala privada", newRoomPrivate, "Oculta: solo se entra con el código", "Visible en Salas para los usuarios de Kraken") { newRoomPrivate = it; refresh() }
            }
            isRoomHost() -> panel("Sala ${room.code}") { buildHostPanel(this) }
            else -> panel("Sala ${room.code}") {
                val live = currentRoom() ?: run { dismiss(); return@panel }
                note(if (live.hostOnly) "${live.hostName} controla la reproducción." else "Todos pueden pausar y adelantar.")
                option("Ponerme al día", "Ir al minuto del organizador", iconRes = R.drawable.ic_tv_restart) { dismiss(); resyncAsGuest() }
                option("Reaccionar", iconRes = R.drawable.ic_tv_heart) { showReactions() }
                section("En la sala")
                live.members.forEach { note(memberLabel(it), 14f, Color.WHITE) }
                option("Salir de la sala", danger = true) { dismiss(); finish() }
            }
        }
    }

    private fun memberLabel(m: RoomMember) = m.name + when {
        m.isHost -> " · organiza"
        m.buffering -> " · cargando"
        m.external -> " · sin cuenta"
        else -> ""
    }

    private fun hostSetting(panel: SidePanel, key: String, value: Boolean) {
        val room = currentRoom() ?: return
        val kind = if (key == "locked") "lock_room" else "settings"
        roomTask { api ->
            val updated = CinemaRoom.parse(api.roomControl(room.id, kind, JSONObject().put(key, value)).getJSONObject("room"))
            runOnUiThread { if (updated != null && currentRoom() != null) RoomSession.room = updated; panel.refresh(); updateOsdInfo() }
        }
    }

    private fun buildHostPanel(panel: SidePanel) = with(panel) {
        val room = currentRoom() ?: run { dismiss(); return@with }
        if (room.guestAccess && room.shareUrl.isNotBlank()) {
            if (BuildConfig.IS_TV_FLAVOR) {
                view(qrImageView(this@PlayerActivity, room.shareUrl, 170))
                note(room.shareUrl)
            } else {
                option("Enviar enlace", room.shareUrl, iconRes = R.drawable.ic_tv_share) {
                    shareLink("Invitar a la sala", "Únete a mi sala de Kraken para ver \"${room.title}\": ${room.shareUrl}", room.shareUrl, "")
                }
            }
        } else {
            note("Los usuarios de Kraken entran desde Salas o con el código ${room.code}.", 14f, Color.WHITE)
        }
        option("Poner a todos al día", "Los lleva a tu minuto actual", iconRes = R.drawable.ic_tv_restart) {
            val p = player ?: return@option
            val body = JSONObject().put("time", currentRealVideoPositionMs(p) / 1000.0).put("is_playing", p.playWhenReady)
            roomTask { it.roomControl(room.id, "resync_all", body) }
            dismiss()
        }
        option("Reaccionar", iconRes = R.drawable.ic_tv_heart) { showReactions() }
        section("Asistentes")
        room.members.forEach { m ->
            if (m.isHost) note(memberLabel(m), 14f, Color.WHITE)
            else option(memberLabel(m), "Pulsa para ver opciones", iconRes = R.drawable.ic_tv_user) { showMemberPanel(panel, m) }
        }
        if (room.members.size <= 1) note("Todavía no ha entrado nadie.")
        section("Opciones")
        toggle("Solo yo controlo", room.hostOnly, "Nadie más puede pausar ni adelantar", "Todos pueden pausar y adelantar") { hostSetting(panel, "host_only_control", it) }
        toggle("Entrada sin cuenta", room.guestAccess, "Se entra con el enlace y un apodo", "Solo entran usuarios de Kraken") { hostSetting(panel, "guest_access", it) }
        toggle("Sala privada", room.isPrivate, "Oculta: solo se entra con el código", "Visible en Salas") { hostSetting(panel, "is_private", it) }
        toggle("Puerta cerrada", room.locked, "No puede entrar nadie más", "Se puede entrar") { hostSetting(panel, "locked", it) }
        option("Cerrar sala", "El video sigue solo para ti", danger = true) {
            dismiss()
            leaveRoomQuietly()
            updateOsdInfo()
        }
    }

    private fun showMemberPanel(parent: SidePanel, member: RoomMember) {
        val room = currentRoom() ?: return
        fun act(kind: String) = roomTask { api ->
            val updated = CinemaRoom.parse(api.roomControl(room.id, kind, JSONObject().put("target_sid", member.sid)).getJSONObject("room"))
            runOnUiThread { if (updated != null && currentRoom() != null) RoomSession.room = updated; parent.dismiss(); updateOsdInfo() }
        }
        SidePanel(this, member.name) {
            if (!member.external) option("Darle el control", "Pasa a organizar la sala", iconRes = R.drawable.ic_tv_user) { dismiss(); act("transfer_host") }
            option("Expulsar", danger = true) { dismiss(); act("kick") }
            option("Cancelar") { dismiss() }
        }.show()
    }

    private fun showReactions() {
        val room = currentRoom() ?: return
        // Estos emojis son el mensaje que se envía a la sala, no adornos de la interfaz.
        SidePanel(this, "Reaccionar") {
            listOf("🍿", "🔥", "😂", "😱", "👏", "❤️").forEach { emoji ->
                option(emoji) {
                    dismiss()
                    roomTask { it.roomControl(room.id, "chat", JSONObject().put("text", emoji).put("is_reaction", true)) }
                }
            }
        }.show()
    }

    private fun resyncAsGuest() {
        val room = currentRoom() ?: return
        roomTask { api ->
            val fresh = api.joinRoom(roomId = room.id)
            runOnUiThread {
                if (currentRoom() == null) return@runOnUiThread
                RoomSession.room = fresh
                if (fresh.hlsSid != room.hlsSid) restartStream((fresh.currentTime * 1000).toLong())
                else applyRoomPosition(fresh.currentTime, fresh.isPlaying, force = true)
            }
        }
    }

    /** Mueve el reproductor por orden de la sala, sin volver a anunciarlo. */
    private fun applyRoomPosition(timeSec: Double, playing: Boolean, force: Boolean) {
        val p = player ?: return
        val target = (timeSec * 1000).toLong()
        syncMuted = true
        if (force || Math.abs(currentRealVideoPositionMs(p) - target) >= 2_000L) seekToReal(target)
        player?.playWhenReady = playing
        syncMuted = false
    }

    private fun inRoom(roomId: String) = currentRoom()?.id == roomId

    override fun onRoomsUpdated(rooms: List<CinemaRoom>) {
        val mine = rooms.firstOrNull { inRoom(it.id) } ?: return
        val before = RoomSession.room
        // El stream y el video cambian por aviso propio; aquí solo se refresca quién está y las opciones.
        RoomSession.room = before?.copy(members = mine.members, hostOnly = mine.hostOnly, guestAccess = mine.guestAccess,
            isPrivate = mine.isPrivate, locked = mine.locked, hostSid = mine.hostSid, hostName = mine.hostName)
        if (before?.members != mine.members || before.hostOnly != mine.hostOnly) updateOsdInfo()
    }

    override fun onRoomSync(roomId: String, action: String, timeSec: Double, playing: Boolean) {
        if (!inRoom(roomId)) return
        applyRoomPosition(timeSec, if (action == "seek") player?.playWhenReady != false else playing, force = action == "seek" || action == "resync")
    }

    override fun onRoomStreamChanged(roomId: String, data: JSONObject) {
        if (!inRoom(roomId) || isRoomHost()) return
        RoomSession.room = currentRoom()?.merge(data)
        joinPaused = !data.optBoolean("is_playing", true)
        restartStream((data.optDouble("time", 0.0) * 1000).toLong())
    }

    override fun onRoomMediaChanged(roomId: String, data: JSONObject) {
        val room = currentRoom() ?: return
        if (room.id != roomId || isRoomHost()) return
        val title = data.optString("title", "Video")
        RoomSession.room = room.merge(data).copy(mediaId = data.optInt("media_id", -1), path = data.optString("path"), title = title)
        ToastMessage.show(this, "La sala cambió a: $title")
        loadVideo(data.optInt("media_id", -1), title, data.optString("path"), (data.optDouble("time", 0.0) * 1000).toLong())
    }

    override fun onRoomUpdated(roomId: String, data: JSONObject) {
        if (!inRoom(roomId)) return
        val wasHost = isRoomHost()
        RoomSession.room = currentRoom()?.merge(data)
        when (data.optString("event")) {
            "joined" -> ToastMessage.show(this, "${data.optString("actor_name", "Alguien")} entró a la sala")
            "left" -> ToastMessage.show(this, "${data.optString("actor_name", "Alguien")} salió de la sala")
        }
        if (!wasHost && isRoomHost()) ToastMessage.show(this, "Ahora organizas tú la sala")
        updateOsdInfo()
    }

    override fun onRoomClosed(roomId: String, reason: String, kicked: Boolean) {
        if (!inRoom(roomId)) return
        val shared = intent.getStringExtra("sid").isNullOrBlank() && !intent.getBooleanExtra("direct", false)
        openPanel?.dismiss()
        RoomSession.room = null
        ToastMessage.show(this, reason)
        if (kicked) { finish(); return }
        updateOsdInfo()
        // El stream era del organizador: seguir por cuenta propia desde el mismo minuto.
        if (shared) player?.let { restartStream(currentRealVideoPositionMs(it)) }
    }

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

    private fun showSubtitleSettingsDialog() {
        val p = player ?: return
        val sizes = listOf("small" to "Pequeño", "medium" to "Mediano", "large" to "Grande", "xlarge" to "Extra grande")
        val styles = listOf("outline" to "Contorno", "background" to "Fondo", "both" to "Contorno y fondo",
            "shadow" to "Sombra", "netflix" to "Clásico", "yellow" to "Amarillo")
        val colors = listOf("white" to "Blanco", "yellow" to "Amarillo", "cyan" to "Cian", "green" to "Verde")
        fun nameOf(options: List<Pair<String, String>>, key: String) = options.firstOrNull { it.first == key }?.second ?: key
        val tracks = parseSubtitles()
        panel("Subtítulos") {
            if (tracks.isEmpty()) {
                note("Este video no tiene subtítulos.")
            } else {
                option("Apagados", selected = activeSubtitleIndex == null) { selectKrakenSubtitle(p, null); refresh() }
                val loaded = currentKrakenSubtitleGroups(p)
                tracks.forEachIndexed { i, t ->
                    if (loaded.containsKey(i)) option(t.title, selected = activeSubtitleIndex == i) { selectKrakenSubtitle(p, i); refresh() }
                }
                if (loaded.isEmpty()) note("Los subtítulos todavía se están cargando.")
            }
            section("Apariencia")
            fun look(label: String, options: List<Pair<String, String>>, current: String, save: (String) -> Unit) =
                option(label, nameOf(options, current)) {
                    val main = this
                    SidePanel(this@PlayerActivity, label) {
                        options.forEach { (key, name) ->
                            option(name, selected = key == current) {
                                save(key)
                                SubtitlePrefs.applyTo(playerView.subtitleView, this@PlayerActivity)
                                dismiss()
                                main.refresh()
                            }
                        }
                    }.show()
                }
            look("Tamaño", sizes, SubtitlePrefs.size(this@PlayerActivity)) { SubtitlePrefs.setSize(this@PlayerActivity, it) }
            look("Estilo", styles, SubtitlePrefs.style(this@PlayerActivity)) { SubtitlePrefs.setStyle(this@PlayerActivity, it) }
            look("Color", colors, SubtitlePrefs.color(this@PlayerActivity)) { SubtitlePrefs.setColor(this@PlayerActivity, it) }
        }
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

    private fun selectNativeAudio(p: ExoPlayer, track: Pair<Tracks.Group, Int>) {
        p.trackSelectionParameters = p.trackSelectionParameters.buildUpon()
            .setTrackTypeDisabled(C.TRACK_TYPE_AUDIO, false)
            .setOverrideForType(TrackSelectionOverride(track.first.mediaTrackGroup, track.second))
            .build()
    }

    private fun showAudioTracks() {
        val p = player ?: return
        if (!canChangeStream()) return
        val tracks = parseAudioTracks()
        val native = currentAudioTrackGroups(p)
        val labels: List<Pair<Int, String>> = if (tracks.isNotEmpty()) {
            tracks.map { it.index to it.title.ifBlank { it.language.uppercase() } }
        } else {
            native.mapIndexed { i, (g, idx) ->
                val fmt = g.getTrackFormat(idx)
                i to listOfNotNull(fmt.label, fmt.language?.uppercase()).joinToString(" · ").ifBlank { "Pista ${i + 1}" }
            }
        }
        panel("Audio") {
            if (labels.isEmpty()) note("Las pistas de audio todavía se están cargando.")
            labels.forEachIndexed { position, (index, label) ->
                option(label, selected = index == activeAudioIndex) {
                    dismiss()
                    if (index == activeAudioIndex) return@option
                    if (intent.getBooleanExtra("direct", false) && position < native.size) {
                        activeAudioIndex = index
                        selectNativeAudio(p, native[position])
                    } else {
                        ToastMessage.show(this@PlayerActivity, "Cambiando audio…")
                        restartStream(currentRealVideoPositionMs(p), audioIndex = index, forceHls = true)
                    }
                }
            }
        }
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
                KeyEvent.KEYCODE_DPAD_CENTER, KeyEvent.KEYCODE_ENTER ->
                    if (currentFocus !is RoundIconButton) { togglePlayPause(); return true }
                KeyEvent.KEYCODE_DPAD_UP -> { audioProgress.requestFocus(); return true }
                KeyEvent.KEYCODE_DPAD_DOWN -> {
                    if (currentFocus !is RoundIconButton) btnPlayPause.requestFocus()
                    return true
                }
                KeyEvent.KEYCODE_DPAD_LEFT -> if (currentFocus == audioProgress) { seekRelative(-10_000); return true }
                KeyEvent.KEYCODE_DPAD_RIGHT -> if (currentFocus == audioProgress) { seekRelative(10_000); return true }
                KeyEvent.KEYCODE_BACK -> {
                    finish()
                    return true
                }
            }
            return super.dispatchKeyEvent(event)
        }

        return dispatchVideoKey(event) || super.dispatchKeyEvent(event)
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
        roomWorker.shutdown()
        super.onDestroy()
    }
}

private object ToastMessage {
    fun show(activity: android.content.Context, message: String) =
        android.widget.Toast.makeText(activity, message, android.widget.Toast.LENGTH_SHORT).show()
}
