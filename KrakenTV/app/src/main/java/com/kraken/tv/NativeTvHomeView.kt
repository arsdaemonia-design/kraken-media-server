package com.kraken.tv

import android.app.Dialog
import android.content.res.ColorStateList
import android.graphics.Color
import android.graphics.PorterDuff
import android.graphics.Rect
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.os.Handler
import android.os.Looper
import android.os.Parcelable
import android.text.InputType
import android.text.TextUtils
import android.view.Gravity
import android.view.KeyEvent
import android.view.View
import android.view.ViewGroup
import android.view.Window
import android.view.animation.DecelerateInterpolator
import android.widget.EditText
import android.widget.FrameLayout
import android.widget.HorizontalScrollView
import android.widget.ImageView
import android.widget.LinearLayout
import android.widget.ProgressBar
import android.widget.ScrollView
import android.widget.TextClock
import android.widget.TextView
import android.widget.Toast
import androidx.recyclerview.widget.GridLayoutManager
import androidx.recyclerview.widget.LinearLayoutManager
import androidx.recyclerview.widget.RecyclerView
import com.bumptech.glide.Glide
import com.bumptech.glide.load.DecodeFormat
import com.bumptech.glide.load.resource.bitmap.CenterCrop
import com.bumptech.glide.load.resource.bitmap.FitCenter
import com.bumptech.glide.load.resource.bitmap.RoundedCorners
import com.bumptech.glide.load.resource.drawable.DrawableTransitionOptions
import com.bumptech.glide.request.RequestOptions
import java.net.URLEncoder
import java.text.Normalizer
import java.util.Locale
import java.util.concurrent.Callable
import java.util.concurrent.Executors
import java.util.concurrent.atomic.AtomicInteger

sealed class TvGridCell {
    data class VideoRow(val id: String, val title: String, val items: List<TvVideo>, val landscape: Boolean = false) : TvGridCell()
    data class CineMixesHeader(val mixes: List<TvCineMix>, val activeMixId: String, val genreLabel: String) : TvGridCell()
    data class CollectionRow(val group: TvCollectionGroup) : TvGridCell()
    data class MusicMixesHeader(val mixes: List<MusicMixCard>) : TvGridCell()
    data class VideoCardCell(val video: TvVideo) : TvGridCell()
    data class MusicTrackCell(val track: MusicTrack) : TvGridCell()
    data class PlaylistCardCell(val playlist: MusicPlaylist) : TvGridCell()
    data class Message(val text: String, val actionLabel: String = "", val action: () -> Unit = {}) : TvGridCell()
}

data class MusicMixCard(val id: String, val title: String, val subtitle: String, val iconRes: Int, val gradientStart: Int)

/** Cuadrícula que lleva la fila enfocada arriba y no deja que el foco se escape por los lados. */
private class AlignedGridManager(
    private val activity: MainActivity,
    spans: Int,
    private val trapLeft: Boolean
) : GridLayoutManager(activity, spans) {
    override fun requestChildRectangleOnScreen(parent: RecyclerView, child: View, rect: Rect, immediate: Boolean, focusedChildVisible: Boolean): Boolean {
        val dy = getDecoratedTop(child) - paddingTop
        if (dy == 0) return false
        if (immediate) parent.scrollBy(0, dy) else parent.smoothScrollBy(0, dy)
        return true
    }

    override fun onInterceptFocusSearch(focused: View, direction: Int): View? {
        val item = findContainingItemView(focused) ?: return null
        if (item !== focused) return null
        val pos = getPosition(item)
        val col = spanSizeLookup.getSpanIndex(pos, spanCount)
        return when {
            direction == View.FOCUS_LEFT && col == 0 && trapLeft -> focused
            direction == View.FOCUS_RIGHT && (col == spanCount - 1 || pos == itemCount - 1) -> focused
            else -> null
        }
    }
}

/** Fila horizontal: el elemento enfocado queda a la izquierda y los extremos retienen el foco. */
private class AlignedRowManager(activity: MainActivity) : LinearLayoutManager(activity, HORIZONTAL, false) {
    override fun requestChildRectangleOnScreen(parent: RecyclerView, child: View, rect: Rect, immediate: Boolean, focusedChildVisible: Boolean): Boolean {
        val margin = (child.layoutParams as RecyclerView.LayoutParams).leftMargin
        val dx = getDecoratedLeft(child) - margin - paddingLeft
        if (dx == 0) return false
        if (immediate) parent.scrollBy(dx, 0) else parent.smoothScrollBy(dx, 0)
        return true
    }

    override fun onInterceptFocusSearch(focused: View, direction: Int): View? {
        val item = findContainingItemView(focused) ?: return null
        val pos = getPosition(item)
        return when {
            direction == View.FOCUS_LEFT && pos == 0 -> focused
            direction == View.FOCUS_RIGHT && pos == itemCount - 1 -> focused
            else -> null
        }
    }
}

class NativeTvHomeController(
    private val activity: MainActivity,
    private val container: FrameLayout
) {
    private val api = KrakenApi(activity)
    private val density = activity.resources.displayMetrics.density
    private val mainHandler = Handler(Looper.getMainLooper())

    // Hilos propios: cargar el catálogo no debe retrasar que arranque un video.
    private val io = Executors.newFixedThreadPool(3) { task -> Thread(task, "kraken-home").apply { isDaemon = true } }

    private var currentSection = "home"
    private val videoSections = setOf("home", "movies", "series", "watchlist", "discover")
    private val musicSections = setOf("music", "ost", "playlists")

    // Catálogo de video
    private var allVideos: List<TvVideo> = emptyList()
    private var continueWatchingList: List<TvVideo> = emptyList()
    private var availableVideoGenres: List<String> = emptyList()
    private var availableVideoCountries: List<String> = emptyList()
    private var adultUnlocked: Boolean = false
    private var quickKidMode: Boolean = false
    private var watchlistKeys: MutableSet<String> = mutableSetOf()
    private val catalogGen = AtomicInteger(0)
    private var catalogLoaded = false

    private var selectedVideoGenre: String = ""
    private var selectedVideoCountry: String = ""
    private var selectedVideoKind: String = ""
    private var selectedVideoSort: String = "title"
    private var selectedVideoOnlyCollections: Boolean = false
    private var cineMixes: List<TvCineMix> = emptyList()
    private var selectedCineMix: TvCineMix? = null
    private var collectionGroups: List<TvCollectionGroup> = emptyList()
    /** Fila y tarjeta de Inicio desde la que se abrió la colección, para volver ahí con Atrás. */
    private var collectionOrigin: Pair<String, Int>? = null
    /** Una colección se muestra en el orden del servidor: por nota, o por estreno en las sagas. */
    private val collectionOrder get() = selectedCineMix != null && collectionOrigin != null

    // Música: estas listas solo se tocan desde el hilo principal.
    private val loadedMusicTracks = mutableListOf<MusicTrack>()
    private var musicTotalCount: Int = 0
    private var musicNextOffset: Int? = 0
    private var isMusicPageLoading: Boolean = false
    private val musicRequestGen = AtomicInteger(0)
    private var availableMusicCategories: List<String> = emptyList()
    private var availableMusicGenres: List<String> = emptyList()
    private var availablePlaylists: List<MusicPlaylist> = emptyList()
    private var selectedMusicCategory: String = ""
    private var selectedMusicGenre: String = ""
    private var selectedPlaylistId: String = ""
    private var selectedPlaylistName: String = ""

    // Búsqueda
    private var searchTarget: String = "video"
    private var searchQuery: String = ""
    private val searchRequestGen = AtomicInteger(0)
    private var searchRunnable: Runnable? = null

    // Vistas
    private var ambientBackdropView: ImageView? = null
    private var ambientRunnable: Runnable? = null
    private var lastAmbientKey: String = ""
    private lateinit var topNav: FrameLayout
    private val navItems = linkedMapOf<String, NavItem>()
    private lateinit var infoTitle: TextView
    private lateinit var infoMeta: TextView
    private lateinit var infoOverview: TextView
    private lateinit var infoButtons: LinearLayout
    private lateinit var infoPlay: TextView
    private var infoVideo: TvVideo? = null
    private lateinit var catalogWrapper: LinearLayout
    private lateinit var filterScrollContainer: HorizontalScrollView
    private lateinit var filterBarContainer: LinearLayout
    private lateinit var statusBanner: TextView
    private lateinit var loadingView: TentacleLoadingView
    private lateinit var catalogGrid: RecyclerView
    private lateinit var gridAdapter: CatalogGridAdapter
    private lateinit var gridLayoutManager: GridLayoutManager
    private val rowStates = mutableMapOf<String, Parcelable?>()

    private lateinit var searchRootLayout: LinearLayout
    private lateinit var searchDisplayBox: TextView
    private lateinit var searchModeVideoBtn: TextView
    private lateinit var searchModeMusicBtn: TextView
    private lateinit var searchStatusLabel: TextView
    private lateinit var searchResultsGrid: RecyclerView
    private lateinit var searchResultsAdapter: CatalogGridAdapter
    private var firstKeyboardKey: View? = null

    private var roomsPanel: SidePanel? = null
    private var shownRooms: List<CinemaRoom> = emptyList()

    private val gridSpanCount = 42 // divisible entre 7 pósters y 6 carátulas
    private val searchSpanCount = 5

    private class NavItem(val key: String, val root: LinearLayout, val icon: ImageView, val label: TextView, val dot: View)

    fun mount() {
        container.removeAllViews()
        navItems.clear()
        val fill = ViewGroup.LayoutParams.MATCH_PARENT

        val root = FrameLayout(activity).apply {
            setBackgroundColor(TvUi.INK)
            layoutParams = FrameLayout.LayoutParams(fill, fill)
        }

        // Arte del título enfocado a pantalla completa, con velos para que el texto se lea.
        val ambient = ImageView(activity).apply { scaleType = ImageView.ScaleType.CENTER_CROP }
        ambientBackdropView = ambient
        root.addView(ambient, FrameLayout.LayoutParams(fill, fill))
        root.addView(View(activity).apply {
            background = GradientDrawable(GradientDrawable.Orientation.LEFT_RIGHT,
                intArrayOf(Color.parseColor("#E605070B"), Color.parseColor("#8C05070B"), Color.parseColor("#2605070B")))
        }, FrameLayout.LayoutParams(fill, fill))
        root.addView(View(activity).apply {
            background = GradientDrawable(GradientDrawable.Orientation.TOP_BOTTOM,
                intArrayOf(Color.parseColor("#8005070B"), Color.parseColor("#7305070B"), Color.parseColor("#FA05070B")))
        }, FrameLayout.LayoutParams(fill, fill))

        catalogWrapper = LinearLayout(activity).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(0, dp(62), 0, 0)
        }
        catalogWrapper.addView(buildInfoPanel())

        filterScrollContainer = HorizontalScrollView(activity).apply {
            isHorizontalScrollBarEnabled = false
            clipToPadding = false
            setPadding(dp(40), dp(4), dp(40), dp(8))
        }
        filterBarContainer = LinearLayout(activity).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
        }
        filterScrollContainer.addView(filterBarContainer)
        catalogWrapper.addView(filterScrollContainer)

        statusBanner = TvUi.text(activity, "", 13f, TvDesignTokens.TEXT_MUTED).apply { setPadding(dp(40), dp(4), dp(40), dp(4)) }
        catalogWrapper.addView(statusBanner)

        gridLayoutManager = AlignedGridManager(activity, gridSpanCount, trapLeft = true).apply {
            spanSizeLookup = object : GridLayoutManager.SpanSizeLookup() {
                override fun getSpanSize(position: Int): Int = gridAdapter.spanSize(position)
            }
        }
        catalogGrid = RecyclerView(activity).apply {
            layoutManager = gridLayoutManager
            setItemViewCacheSize(8)
            clipToPadding = false
            setPadding(dp(33), dp(6), dp(33), dp(60))
            itemAnimator = null
            isFocusable = false
            addOnScrollListener(object : RecyclerView.OnScrollListener() {
                override fun onScrolled(recyclerView: RecyclerView, dx: Int, dy: Int) {
                    if (dy > 0 && currentSection in musicSections && !isMusicPageLoading && musicNextOffset != null &&
                        gridLayoutManager.findLastVisibleItemPosition() >= gridLayoutManager.itemCount - 14) loadNextMusicPage()
                }
            })
        }
        gridAdapter = CatalogGridAdapter(isSearchGrid = false)
        catalogGrid.adapter = gridAdapter
        catalogWrapper.addView(catalogGrid, LinearLayout.LayoutParams(fill, 0, 1f))
        root.addView(catalogWrapper, FrameLayout.LayoutParams(fill, fill))
        loadingView = TentacleLoadingView(activity)
        root.addView(loadingView, FrameLayout.LayoutParams(fill, fill))

        topNav = buildTopNav()
        searchRootLayout = buildSearchPanel().apply { visibility = View.GONE }
        root.addView(searchRootLayout, FrameLayout.LayoutParams(fill, fill).apply { topMargin = dp(62) })
        root.addView(topNav, FrameLayout.LayoutParams(fill, dp(62), Gravity.TOP))
        container.addView(root)

        applySectionChrome()
        rebuildFilterBar()
        navItems["home"]?.root?.requestFocus()
        loadInitialVideoCatalog()
        onRoomsUpdated(TvRadarManager.rooms)
    }

    fun handleBackPress(): Boolean {
        val focused = activity.currentFocus
        if (TvUi.isInside(focused, topNav)) {
            if (currentSection == "home") return false
            switchSection("home")
            navItems["home"]?.root?.requestFocus()
            return true
        }
        if (currentSection == "playlists" && selectedPlaylistId.isNotBlank()) {
            openPlaylistList()
            catalogGrid.post { focusFirstCell() }
            return true
        }
        collectionOrigin?.takeIf { selectedCineMix != null }?.let { (groupId, card) ->
            switchSection("home")
            gridAdapter.focusCollection(groupId, card)
            return true
        }
        if (selectedCineMix != null) {
            selectedCineMix = null
            rebuildFilterBar()
            renderVideoGrid()
            catalogGrid.post { focusFirstCell() }
            return true
        }
        if (currentSection != "search") catalogGrid.scrollToPosition(0)
        navItems[currentSection]?.root?.requestFocus()
        return true
    }

    // =========================================================================
    // BARRA SUPERIOR
    // =========================================================================
    private fun buildTopNav(): FrameLayout {
        val bar = FrameLayout(activity).apply { setPadding(dp(40), dp(12), dp(40), 0) }
        val pill = LinearLayout(activity).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
            setPadding(dp(5), dp(4), dp(5), dp(4))
            background = TvUi.rounded(TvUi.GLASS, dp(23).toFloat(), dp(1), Color.parseColor("#1FFFFFFF"))
        }

        fun add(key: String, iconRes: Int, label: String, onSelect: () -> Unit) {
            val icon = ImageView(activity).apply { setImageResource(iconRes) }
            val text = TvUi.text(activity, label, 13f, bold = true).apply {
                setPadding(dp(8), 0, dp(3), 0)
                visibility = View.GONE
            }
            val dot = View(activity).apply {
                background = TvUi.rounded(TvDesignTokens.ACCENT_PRIMARY, dp(4).toFloat())
                visibility = View.GONE
            }
            val item = LinearLayout(activity).apply {
                orientation = LinearLayout.HORIZONTAL
                gravity = Gravity.CENTER_VERTICAL
                isFocusable = true
                isClickable = true
                contentDescription = label
                setPadding(dp(10), 0, dp(10), 0)
                addView(icon, LinearLayout.LayoutParams(dp(19), dp(19)))
                addView(text)
                addView(dot, LinearLayout.LayoutParams(dp(7), dp(7)).apply { leftMargin = dp(4) })
                setOnClickListener { onSelect() }
                setOnFocusChangeListener { _, _ -> styleNavItem(key) }
                setOnKeyListener { _, code, event ->
                    if (code == KeyEvent.KEYCODE_DPAD_DOWN && event.action == KeyEvent.ACTION_DOWN) { focusContent(); true } else false
                }
            }
            navItems[key] = NavItem(key, item, icon, text, dot)
            if (key != "account") pill.addView(item, LinearLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, dp(36)).apply { setMargins(dp(1), 0, dp(1), 0) })
        }

        add("account", R.drawable.ic_tv_user, "Cuenta") { showAccountDialog() }
        add("search", R.drawable.ic_tv_search, "Buscar") { switchSection("search") }
        add("home", R.drawable.ic_tv_home, "Inicio") { switchSection("home") }
        add("movies", R.drawable.ic_tv_movies, "Películas") { switchSection("movies") }
        add("series", R.drawable.ic_tv_series, "Series") { switchSection("series") }
        add("watchlist", R.drawable.ic_tv_bookmark, "Por ver") { switchSection("watchlist") }
        add("discover", R.drawable.ic_tv_compass, "Descubre") { switchSection("discover") }
        add("rooms", R.drawable.ic_tv_rooms, "Salas") { showRoomsPanel() }
        add("music", R.drawable.ic_tv_music, "Música") { switchSection("music") }
        add("ost", R.drawable.ic_tv_headphones, "OST Nerd") { switchSection("ost") }
        add("playlists", R.drawable.ic_tv_playlists, "Playlists") { switchSection("playlists") }
        add("kids", R.drawable.ic_tv_kids, "Niños") { toggleQuickKidMode() }
        add("pin", R.drawable.ic_tv_lock, "Bóveda +18") { showMasterPinDialog() }

        bar.addView(navItems.getValue("account").root, FrameLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, dp(38), Gravity.START or Gravity.CENTER_VERTICAL))
        bar.addView(pill, FrameLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT, Gravity.CENTER))
        bar.addView(TextClock(activity).apply {
            format12Hour = "h:mm"
            format24Hour = "H:mm"
            textSize = 17f
            setTextColor(Color.WHITE)
            setTypeface(typeface, Typeface.BOLD)
        }, FrameLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT, Gravity.END or Gravity.CENTER_VERTICAL))
        TvUi.clampRowFocus(navItems["account"]?.root, navItems["pin"]?.root)
        navItems.keys.forEach { styleNavItem(it) }
        return bar
    }

    private fun styleNavItem(key: String) {
        val item = navItems[key] ?: return
        val focused = item.root.isFocused
        val active = key == currentSection || (key == "kids" && quickKidMode)
        item.label.visibility = if (focused) View.VISIBLE else View.GONE
        item.root.background = when {
            focused -> TvUi.rounded(Color.WHITE, dp(18).toFloat())
            active -> TvUi.rounded(Color.parseColor("#3310B981"), dp(18).toFloat())
            key == "account" -> TvUi.rounded(TvUi.GLASS, dp(19).toFloat(), dp(1), Color.parseColor("#1FFFFFFF"))
            else -> null
        }
        item.icon.setColorFilter(when {
            focused -> TvUi.INK
            active -> TvDesignTokens.ACCENT_EMERALD
            else -> TvDesignTokens.TEXT_SECONDARY
        }, PorterDuff.Mode.SRC_IN)
        item.label.setTextColor(TvUi.INK)
    }

    private fun focusContent() {
        when {
            currentSection == "search" -> firstKeyboardKey?.requestFocus()
            currentSection == "home" && infoVideo != null -> infoPlay.requestFocus()
            filterScrollContainer.visibility == View.VISIBLE && filterBarContainer.childCount > 0 -> filterBarContainer.getChildAt(0).requestFocus()
            else -> focusFirstCell()
        }
    }

    private fun focusFirstCell() {
        catalogGrid.findViewHolderForAdapterPosition(gridLayoutManager.findFirstVisibleItemPosition())?.itemView?.requestFocus()
    }

    // =========================================================================
    // PANEL DE INFORMACIÓN DEL TÍTULO ENFOCADO
    // =========================================================================
    private fun buildInfoPanel(): LinearLayout {
        val panel = LinearLayout(activity).apply {
            orientation = LinearLayout.VERTICAL
            clipChildren = false
            clipToPadding = false
            setPadding(dp(40), dp(6), dp(40), dp(8))
        }
        infoTitle = TvUi.text(activity, "", 28f, bold = true)
        infoMeta = TvUi.text(activity, "", 13.5f, TvDesignTokens.TEXT_SECONDARY).apply { setPadding(0, dp(2), 0, dp(4)) }
        infoOverview = TvUi.text(activity, "", 13.5f, TvDesignTokens.TEXT_SECONDARY, lines = 2).apply {
            minLines = 2
            setLineSpacing(dp(2).toFloat(), 1f)
        }
        infoButtons = LinearLayout(activity).apply {
            clipChildren = false
            setPadding(0, dp(10), 0, dp(2))
        }
        infoPlay = pillButton("Reproducir", R.drawable.ic_tv_play, primary = true) { infoVideo?.let { playOrOpen(it) } }
        infoButtons.addView(infoPlay)
        infoButtons.addView(pillButton("Más info", R.drawable.ic_tv_info) { infoVideo?.let { openDetail(it) } })
        infoButtons.addView(pillButton("Aleatorio", R.drawable.ic_tv_shuffle) { allVideos.randomOrNull()?.let { openDetail(it) } })
        infoButtons.addView(pillButton("Sinapsis", R.drawable.ic_tv_sparkles) { showKrakenSynapseWizard() })
        TvUi.clampRowFocus(infoButtons)
        panel.addView(infoTitle, LinearLayout.LayoutParams(dp(700), ViewGroup.LayoutParams.WRAP_CONTENT))
        panel.addView(infoMeta, LinearLayout.LayoutParams(dp(700), ViewGroup.LayoutParams.WRAP_CONTENT))
        panel.addView(infoOverview, LinearLayout.LayoutParams(dp(600), ViewGroup.LayoutParams.WRAP_CONTENT))
        panel.addView(infoButtons)
        return panel
    }

    private fun pillButton(label: String, iconRes: Int, primary: Boolean = false, onClick: () -> Unit): TextView =
        TvUi.text(activity, label, 13.5f, bold = true).apply {
            gravity = Gravity.CENTER_VERTICAL
            isFocusable = true
            isClickable = true
            setPadding(dp(15), dp(8), dp(18), dp(8))
            compoundDrawablePadding = dp(7)
            val icon = activity.getDrawable(iconRes)?.mutate()?.apply { setBounds(0, 0, dp(17), dp(17)) }
            setCompoundDrawables(icon, null, null, null)
            fun style(focused: Boolean) {
                val ink = focused || primary
                setTextColor(if (ink) TvUi.INK else Color.WHITE)
                compoundDrawableTintList = ColorStateList.valueOf(if (ink) TvUi.INK else Color.WHITE)
                background = when {
                    focused -> TvUi.rounded(Color.WHITE, dp(20).toFloat())
                    primary -> TvUi.rounded(TvDesignTokens.ACCENT_EMERALD, dp(20).toFloat())
                    else -> TvUi.rounded(Color.parseColor("#33FFFFFF"), dp(20).toFloat(), dp(1), Color.parseColor("#1FFFFFFF"))
                }
            }
            style(false)
            setOnFocusChangeListener { _, focused -> style(focused) }
            setOnClickListener { onClick() }
            layoutParams = LinearLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT).apply { rightMargin = dp(10) }
        }

    private fun metaLine(video: TvVideo): String {
        val mins = video.durationSeconds / 60
        return listOfNotNull(
            video.voteAverage?.takeIf { it > 0.0 }?.let { String.format(Locale.US, "★ %.1f", it) },
            video.year?.takeIf { it.isNotBlank() },
            if (video.kind == "series") when {
                video.seasonCount > 1 -> "${video.seasonCount} temporadas"
                video.episodeCount > 0 -> if (video.episodeCount == 1) "1 episodio" else "${video.episodeCount} episodios"
                else -> "Serie"
            } else if (mins >= 60) "${mins / 60} h ${mins % 60} min" else if (mins > 0) "$mins min" else null,
            video.resolution?.takeIf { it.isNotBlank() }?.uppercase(Locale.ROOT),
            video.genres.take(3).joinToString(", ") { genreLabel(it) }.takeIf { it.isNotBlank() }
        ).joinToString("   ·   ")
    }

    private fun showInfo(video: TvVideo) {
        infoVideo = video
        infoTitle.text = video.title
        if (currentSection == "home") infoButtons.visibility = View.VISIBLE
        infoMeta.text = metaLine(video)
        infoOverview.text = video.overview?.takeIf { it.isNotBlank() } ?: ""
        infoPlay.text = if (video.kind == "series") "Ver episodios" else if (video.resumeSeconds > 0) "Reanudar" else "Reproducir"
        updateAmbientBackdrop(video)
    }

    /** Portada de Inicio con la colección enfocada; los botones son del título anterior y se ocultan. */
    private fun showCollectionInfo(card: TvCollectionCard) {
        if (currentSection != "home") return
        showInfoText(card.title, if (card.count == 1) "1 título" else "${card.count} títulos")
        infoOverview.text = ""
        infoButtons.visibility = View.INVISIBLE
        updateAmbientBackdrop(TvVideo(id = 0, title = card.title, path = card.id, poster = card.poster, category = "", year = null, adult = false, backdrop = card.backdrop))
    }

    private fun showInfoText(title: String, meta: String) {
        infoTitle.text = title
        infoMeta.text = meta
    }

    private fun applySectionChrome() {
        val home = currentSection == "home"
        infoTitle.textSize = if (home) 28f else 21f
        infoOverview.visibility = if (home) View.VISIBLE else View.GONE
        infoButtons.visibility = if (!home) View.GONE else if (infoVideo == null) View.INVISIBLE else View.VISIBLE
        ambientBackdropView?.alpha = if (home) 0.85f else 0.4f
        navItems.keys.forEach { styleNavItem(it) }
    }

    private fun openDetail(video: TvVideo) {
        if (video.kind == "series") SeriesDetailActivity.launch(activity, video) else showMovieDetailDialog(video)
    }

    private fun playOrOpen(video: TvVideo) {
        if (video.kind == "series") SeriesDetailActivity.launch(activity, video) else activity.play(video, video.resumeSeconds)
    }

    private fun updateAmbientBackdrop(video: TvVideo) {
        val target = ambientBackdropView ?: return
        ambientRunnable?.let { mainHandler.removeCallbacks(it) }
        val task = Runnable {
            val key = "${video.path}|${video.backdrop.orEmpty()}"
            if (key == lastAmbientKey || activity.isDestroyed) return@Runnable
            lastAmbientKey = key
            loadBackdrop(video, target)
        }
        ambientRunnable = task
        mainHandler.postDelayed(task, 220L)
    }

    private fun updateAmbientCover(coverPath: String) {
        val target = ambientBackdropView ?: return
        ambientRunnable?.let { mainHandler.removeCallbacks(it) }
        val task = Runnable {
            if (coverPath == lastAmbientKey || activity.isDestroyed) return@Runnable
            lastAmbientKey = coverPath
            // Reducida a propósito: al ampliarla queda desenfocada.
            Glide.with(target).load(api.glideModel(coverPath)).override(40, 24).centerCrop()
                .transition(DrawableTransitionOptions.withCrossFade(350)).into(target)
        }
        ambientRunnable = task
        mainHandler.postDelayed(task, 220L)
    }

    private fun posterPath(video: TvVideo) = "/api/tv/poster/${encodePath(video.poster ?: video.path)}?hd=1"

    private fun loadBackdrop(video: TvVideo, target: ImageView, width: Int = 1280) {
        val bd = video.backdrop?.trim().orEmpty()
        val request = when {
            bd.startsWith("http://") || bd.startsWith("https://") -> Glide.with(target).load(bd)
            bd.startsWith("/") -> Glide.with(target).load("https://image.tmdb.org/t/p/w$width$bd")
            else -> Glide.with(target).load(api.glideModel(posterPath(video)))
        }
        request.apply(RequestOptions().centerCrop().format(DecodeFormat.PREFER_RGB_565))
            .transition(DrawableTransitionOptions.withCrossFade(350)).into(target)
    }

    // =========================================================================
    // SALAS DE CINE
    // =========================================================================
    fun onRoomsUpdated(rooms: List<CinemaRoom>) {
        val me = SessionStore.radarSessionId(activity)
        val visible = rooms.filter { it.hostSid != me }
        val changed = visible.map { it.id to it.members.size } != shownRooms.map { it.id to it.members.size }
        shownRooms = visible
        navItems["rooms"]?.dot?.visibility = if (visible.isEmpty()) View.GONE else View.VISIBLE
        if (changed && roomsPanel?.isShowing == true) roomsPanel?.refresh()
    }

    private fun showRoomsPanel() {
        roomsPanel = SidePanel(activity, "Salas de Cine") {
            option("Entrar con un código", "Para salas privadas", iconRes = R.drawable.ic_tv_plus) {
                dismiss()
                CodePadDialog(activity) { activity.joinRoom(code = it) }.show()
            }
            section("Abiertas ahora")
            if (shownRooms.isEmpty()) note("No hay ninguna sala abierta.")
            shownRooms.forEach { room ->
                val people = if (room.members.size == 1) "1 persona" else "${room.members.size} personas"
                option(room.title, "${room.hostName} · $people" + if (room.locked) " · puerta cerrada" else "", iconRes = R.drawable.ic_tv_rooms) {
                    dismiss()
                    activity.joinRoom(roomId = room.id)
                }
            }
            note("Para abrir la tuya, entra en una película y pulsa Crear sala, o usa el botón Sala del reproductor.")
        }.show()
    }

    fun refreshContinueWatching() {
        val kid = quickKidMode
        io.execute {
            val cw = runCatching { api.continueWatching(kidMode = kid) }.getOrNull() ?: return@execute
            activity.runOnUiThread {
                continueWatchingList = cw
                // Solo cambia su fila: el resto conserva la posición y el foco.
                if (currentSection == "home" && catalogLoaded) gridAdapter.updateRow(continueRow(), 0)
            }
        }
    }

    private fun continueRow() = TvGridCell.VideoRow("continue", "Seguir viendo", continueWatchingList, landscape = true)
    private fun watchlistRow() = TvGridCell.VideoRow("watchlist", "Por ver", allVideos.filter { isInWatchlist(it) }.take(20))

    private fun watchlistKeyFor(video: TvVideo): String = video.watchlistKey()

    private fun isInWatchlist(video: TvVideo): Boolean {
        val norm = video.path.replace('\\', '/').trim().trimEnd('/')
        return watchlistKeys.contains(watchlistKeyFor(video)) || watchlistKeys.contains(norm)
    }

    private fun toggleWatchlist(video: TvVideo, onDone: (Boolean) -> Unit) {
        val key = watchlistKeyFor(video)
        io.execute {
            val added = runCatching { api.toggleWatchlist(key, video.path) }.getOrNull()
            activity.runOnUiThread {
                if (added == null) {
                    Toast.makeText(activity, "No se pudo actualizar Por ver", Toast.LENGTH_SHORT).show()
                    return@runOnUiThread
                }
                if (added) watchlistKeys.add(key) else watchlistKeys.remove(key)
                onDone(added)
                if (currentSection == "watchlist") renderVideoGrid()
                else if (currentSection == "home") gridAdapter.updateRow(watchlistRow(), if (continueWatchingList.isEmpty()) 0 else 1)
            }
        }
    }

    private fun toggleQuickKidMode() {
        quickKidMode = !quickKidMode
        styleNavItem("kids")
        Toast.makeText(activity, if (quickKidMode) "Modo Niños activado" else "Modo Niños desactivado", Toast.LENGTH_SHORT).show()
        // Lo que ya estaba a la vista puede no ser apto: se vacía antes de pedir el catálogo nuevo.
        allVideos = emptyList()
        continueWatchingList = emptyList()
        cineMixes = emptyList()
        collectionGroups = emptyList()
        catalogLoaded = false
        infoVideo = null
        switchSection("home")
    }

    private fun normText(input: String?): String {
        if (input.isNullOrBlank()) return ""
        return Normalizer.normalize(input, Normalizer.Form.NFD).replace(DIACRITICS, "").lowercase(Locale.ROOT).trim()
    }

    // =========================================================================
    // CAMBIO DE SECCIÓN
    // =========================================================================
    private fun switchSection(section: String) {
        currentSection = section
        // Todo lo que siga en camino para la sección anterior queda descartado.
        musicRequestGen.incrementAndGet()
        searchRequestGen.incrementAndGet()
        isMusicPageLoading = false
        searchRunnable?.let { mainHandler.removeCallbacks(it) }

        selectedVideoGenre = ""
        selectedVideoCountry = ""
        selectedVideoOnlyCollections = false
        selectedCineMix = null
        collectionOrigin = null
        selectedMusicCategory = ""
        selectedMusicGenre = ""
        selectedPlaylistId = ""
        selectedPlaylistName = ""
        selectedVideoKind = when (section) { "movies" -> "movie"; "series" -> "series"; else -> "" }
        selectedVideoSort = when (section) { "discover" -> "shuffle"; "watchlist" -> "recent"; else -> "title" }

        // Inicio vuelve a su propia portada, no al último título visto en otra sección.
        if (section == "home") infoVideo = null

        val searching = section == "search"
        searchRootLayout.visibility = if (searching) View.VISIBLE else View.GONE
        catalogWrapper.visibility = if (searching) View.GONE else View.VISIBLE
        applySectionChrome()
        if (searching) {
            loadingView.hide()
            updateSearchQuery("")
            updateSearchModeButtons()
            firstKeyboardKey?.requestFocus()
            return
        }
        statusBanner.visibility = View.GONE
        if (section !in videoSections) loadingView.hide()
        gridAdapter.submitAll(emptyList())
        rebuildFilterBar()
        when (section) {
            in videoSections -> if (catalogLoaded) renderVideoGrid() else loadInitialVideoCatalog()
            "playlists" -> if (availablePlaylists.isEmpty()) resetAndLoadMusicFirstPage() else renderPlaylistsGrid()
            else -> resetAndLoadMusicFirstPage()
        }
    }

    // =========================================================================
    // FILTROS
    // =========================================================================
    private fun rebuildFilterBar() {
        val focusedIndex = (0 until filterBarContainer.childCount).firstOrNull { filterBarContainer.getChildAt(it).isFocused }
        filterBarContainer.removeAllViews()

        fun chip(label: String, active: Boolean, iconRes: Int = 0, onClick: () -> Unit) {
            val view = TvUi.text(activity, label, 12.5f, bold = true).apply {
                gravity = Gravity.CENTER_VERTICAL
                isFocusable = true
                isClickable = true
                setPadding(dp(13), dp(7), dp(14), dp(7))
                if (iconRes != 0) {
                    compoundDrawablePadding = dp(6)
                    setCompoundDrawables(activity.getDrawable(iconRes)?.mutate()?.apply { setBounds(0, 0, dp(14), dp(14)) }, null, null, null)
                }
                fun style(focused: Boolean) {
                    val color = if (focused) TvUi.INK else if (active) TvDesignTokens.ACCENT_EMERALD else TvDesignTokens.TEXT_SECONDARY
                    setTextColor(color)
                    compoundDrawableTintList = ColorStateList.valueOf(color)
                    background = when {
                        focused -> TvUi.rounded(Color.WHITE, dp(17).toFloat())
                        active -> TvUi.rounded(Color.parseColor("#3310B981"), dp(17).toFloat(), dp(1), Color.parseColor("#8010B981"))
                        else -> TvUi.rounded(Color.parseColor("#1FFFFFFF"), dp(17).toFloat())
                    }
                }
                style(false)
                setOnFocusChangeListener { _, focused -> style(focused) }
                setOnClickListener { onClick() }
            }
            filterBarContainer.addView(view, LinearLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT).apply { rightMargin = dp(8) })
        }
        fun applyVideo() { rebuildFilterBar(); renderVideoGrid() }
        fun applyMusic() { rebuildFilterBar(); resetAndLoadMusicFirstPage() }

        when (currentSection) {
            "movies", "series", "discover" -> {
                selectedCineMix?.let { mix -> chip("Quitar ${mix.title}", true, R.drawable.ic_tv_close) { selectedCineMix = null; applyVideo() } }
                if (!collectionOrder) chip("Orden: " + when (selectedVideoSort) {
                    "title" -> "A-Z"; "year" -> "año"; "rating" -> "nota"; "shuffle" -> "aleatorio"; "marathon" -> "maratón"; else -> "recientes"
                }, selectedVideoOnlyCollections, R.drawable.ic_tv_sort) { showSortPickerDialog() }
                if (availableVideoCountries.isNotEmpty()) {
                    chip(if (selectedVideoCountry.isBlank()) "País" else "País: $selectedVideoCountry", selectedVideoCountry.isNotBlank(), R.drawable.ic_tv_globe) { showCountryPickerDialog() }
                }
                chip("Todos", selectedVideoGenre.isBlank()) { selectedVideoGenre = ""; selectedCineMix = null; refreshCineMixesAsync(); applyVideo() }
                availableVideoGenres.forEach { genre ->
                    val on = selectedVideoGenre.equals(genre, ignoreCase = true)
                    chip(genreLabel(genre), on) { selectedVideoGenre = if (on) "" else genre; selectedCineMix = null; refreshCineMixesAsync(); applyVideo() }
                }
            }
            "music", "ost" -> {
                chip(if (selectedMusicGenre.isBlank()) "Género" else "Género: $selectedMusicGenre", selectedMusicGenre.isNotBlank(), R.drawable.ic_tv_sort) { showMusicGenrePicker() }
                chip("Todas", selectedMusicCategory.isBlank()) { selectedMusicCategory = ""; applyMusic() }
                availableMusicCategories.forEach { cat ->
                    val on = selectedMusicCategory.equals(cat, ignoreCase = true)
                    chip(genreLabel(cat), on) { selectedMusicCategory = if (on) "" else cat; applyMusic() }
                }
            }
        }
        filterScrollContainer.visibility = if (filterBarContainer.childCount == 0) View.GONE else View.VISIBLE
        if (filterBarContainer.childCount > 0) TvUi.clampRowFocus(filterBarContainer)
        // Al pulsar un filtro la barra se reconstruye: devolver el foco al mismo sitio.
        if (focusedIndex != null && filterBarContainer.childCount > 0) {
            filterBarContainer.getChildAt(focusedIndex.coerceAtMost(filterBarContainer.childCount - 1)).requestFocus()
        }
    }

    private fun showListPicker(title: String, options: List<Pair<String, String>>, activeKey: String, onPick: (String) -> Unit) {
        SidePanel(activity, title) {
            options.forEach { (key, label) -> option(label, selected = key == activeKey) { dismiss(); onPick(key) } }
        }.show()
    }

    private fun showSortPickerDialog() {
        val opts = listOf(
            "recent" to "Recientes",
            "rating" to "Mejor nota",
            "year" to "Año",
            "title" to "A-Z",
            "collections" to if (selectedVideoOnlyCollections) "Quitar solo sagas" else "Solo sagas y colecciones",
            "shuffle" to "Aleatorio",
            "marathon" to "Maratón de series"
        )
        showListPicker("Ordenar", opts, if (selectedVideoOnlyCollections) "collections" else selectedVideoSort) { key ->
            if (key == "collections") selectedVideoOnlyCollections = !selectedVideoOnlyCollections else selectedVideoSort = key
            rebuildFilterBar()
            renderVideoGrid()
        }
    }

    private fun showCountryPickerDialog() {
        val opts = mutableListOf("" to "Todos los países")
        availableVideoCountries.forEach { code ->
            val count = allVideos.count { v -> (v.country ?: "").split(",").any { it.trim().equals(code, true) } }
            if (count > 0) opts += code to "${countryName(code)} ($count)"
        }
        showListPicker("País", opts, selectedVideoCountry) { code ->
            selectedVideoCountry = code
            rebuildFilterBar()
            renderVideoGrid()
        }
    }

    private fun countryName(code: String): String =
        if (code.length != 2) code
        else Locale("", code.uppercase(Locale.ROOT)).getDisplayCountry(Locale("es")).ifBlank { code }

    private fun showMusicGenrePicker() {
        showListPicker("Género musical", listOf("" to "Todos") + availableMusicGenres.map { it to it }, selectedMusicGenre) { genre ->
            selectedMusicGenre = genre
            rebuildFilterBar()
            resetAndLoadMusicFirstPage()
        }
    }

    // =========================================================================
    // VIDEO
    // =========================================================================
    private fun showStatus(text: String) {
        statusBanner.text = text
        statusBanner.visibility = View.VISIBLE
    }

    private fun loadInitialVideoCatalog() {
        val gen = catalogGen.incrementAndGet()
        val kid = quickKidMode
        if (currentSection in videoSections) {
            if (catalogLoaded) showStatus("Actualizando tu biblioteca…")
            else loadingView.show("Cargando tu biblioteca…", "El servidor está despertando. Puede tardar unos segundos…")
        }
        // Lo demás se pide a la vez que el catálogo, no después.
        val cwTask = io.submit(Callable { runCatching { api.continueWatching(kidMode = kid) }.getOrDefault(emptyList()) })
        val wlTask = io.submit(Callable { runCatching { api.watchlistKeys() }.getOrDefault(emptySet()) })
        io.execute {
            try {
                val all = mutableListOf<TvVideo>()
                var offset = 0
                var next: Int?
                var genres = emptyList<String>()
                var countries = emptyList<String>()
                var unlocked = false
                do {
                    val page = api.libraryPage(offset, limit = 1000, kidMode = kid)
                    if (gen != catalogGen.get()) return@execute
                    all.addAll(page.items)
                    if (genres.isEmpty()) genres = page.genres
                    if (countries.isEmpty()) countries = page.countries
                    unlocked = page.adultUnlocked
                    next = page.nextOffset
                    if (next != null && next <= offset) break
                    offset = next ?: offset
                } while (next != null)
                val cw = cwTask.get()
                val wl = wlTask.get()
                activity.runOnUiThread {
                    if (gen != catalogGen.get()) return@runOnUiThread
                    val first = !catalogLoaded
                    allVideos = all
                    continueWatchingList = cw
                    watchlistKeys = wl.toMutableSet()
                    cineMixes = emptyList()
                    availableVideoGenres = genres
                    availableVideoCountries = countries
                    adultUnlocked = unlocked
                    catalogLoaded = true
                    loadingView.hide()
                    if (currentSection in videoSections) {
                        statusBanner.visibility = View.GONE
                        rebuildFilterBar()
                        renderVideoGrid()
                        if (first && currentSection == "home" && navItems["home"]?.root?.isFocused == true && infoVideo != null) infoPlay.requestFocus()
                    } else if (currentSection == "search" && searchTarget == "video") {
                        triggerLiveSearch(immediate = true)
                    }
                    // Las mezclas son lo más lento de calcular: entran en su fila cuando llegan.
                    refreshCineMixesAsync()
                    refreshCollectionsAsync()
                }
            } catch (e: Exception) {
                activity.runOnUiThread {
                    if (gen == catalogGen.get()) loadingView.hide()
                    if (gen == catalogGen.get() && currentSection in videoSections) {
                        statusBanner.visibility = View.GONE
                        gridAdapter.submitAll(listOf(TvGridCell.Message("No se pudo cargar la biblioteca: ${e.message}", "Reintentar") { loadInitialVideoCatalog() }))
                    }
                }
            }
        }
    }

    private fun refreshCineMixesAsync() {
        // Las mezclas salen de toda la biblioteca, sin el filtro infantil.
        if (quickKidMode) { cineMixes = emptyList(); return }
        val genre = selectedVideoGenre
        io.execute {
            val mixes = runCatching { api.fetchCineMixes(genre) }.getOrDefault(emptyList())
            activity.runOnUiThread {
                if (selectedVideoGenre != genre) return@runOnUiThread
                cineMixes = mixes
                // Las mezclas llegan tarde: se insertan arriba sin mover la cuadrícula.
                if (currentSection in setOf("movies", "series", "discover")) gridAdapter.updateMixes(mixesCell())
                else if (currentSection == "home" && catalogLoaded) gridAdapter.updateHomeMixes(mixesCell())
            }
        }
    }

    private fun refreshCollectionsAsync() {
        val kid = quickKidMode
        io.execute {
            // Un servidor anterior a la .22 no las tiene: Inicio queda como estaba.
            val groups = runCatching { api.fetchCollections(kid) }.getOrDefault(emptyList())
            activity.runOnUiThread {
                if (quickKidMode != kid || groups == collectionGroups) return@runOnUiThread
                collectionGroups = groups
                if (currentSection == "home" && catalogLoaded) gridAdapter.updateHomeCollections(groups.map { TvGridCell.CollectionRow(it) })
            }
        }
    }

    private fun openCollection(group: TvCollectionGroup, index: Int) {
        val card = group.items[index]
        val kid = quickKidMode
        showStatus("Abriendo ${card.title}…")
        io.execute {
            val mix = runCatching { api.fetchCollection(card, kid) }
            activity.runOnUiThread {
                if (currentSection != "home" || quickKidMode != kid) return@runOnUiThread
                statusBanner.visibility = View.GONE
                mix.onSuccess {
                    openCineMix(it, group.id to index)
                }.onFailure { Toast.makeText(activity, "No se pudo abrir ${card.title}", Toast.LENGTH_SHORT).show() }
            }
        }
    }

    private fun mixesCell(): TvGridCell.CineMixesHeader? =
        if (cineMixes.isNotEmpty() && selectedCineMix == null && (currentSection == "discover" || currentSection == "home" || selectedVideoGenre.isNotBlank()))
            TvGridCell.CineMixesHeader(cineMixes, "", selectedVideoGenre) else null

    private fun renderHomeRows() {
        val movies = allVideos.filter { it.kind != "series" }
        val series = allVideos.filter { it.kind == "series" }
        val cells = mutableListOf<TvGridCell>()
        fun row(id: String, title: String, items: List<TvVideo>) { if (items.isNotEmpty()) cells += TvGridCell.VideoRow(id, title, items.take(20)) }
        if (continueWatchingList.isNotEmpty()) cells += continueRow()
        watchlistRow().takeIf { it.items.isNotEmpty() }?.let { cells += it }
        row("movies", "Películas recientes", movies.sortedByDescending { it.id })
        row("series", "Series recientes", series.sortedByDescending { it.id })
        mixesCell()?.let { cells += it }
        collectionGroups.forEach { cells += TvGridCell.CollectionRow(it) }
        row("top", "Mejor calificadas", allVideos.filter { (it.voteAverage ?: 0.0) > 0 }.sortedByDescending { it.voteAverage })
        allVideos.flatMap { it.genres }.groupingBy { it }.eachCount().entries.sortedByDescending { it.value }.take(6).forEach { (genre, _) ->
            row("genre:$genre", genreLabel(genre), allVideos.filter { genre in it.genres }.sortedByDescending { it.voteAverage ?: 0.0 })
        }
        if (cells.isEmpty()) {
            showInfoText("Tu biblioteca está vacía", "Añade películas o series a tu servidor y aparecerán aquí.")
            infoOverview.text = ""
        } else if (infoVideo == null) {
            (continueWatchingList.firstOrNull() ?: movies.maxByOrNull { it.id } ?: series.firstOrNull())?.let { showInfo(it) }
        } else showInfo(infoVideo!!)
        gridAdapter.submitAll(cells)
        catalogGrid.scrollToPosition(0)
    }

    private fun renderVideoGrid() {
        if (currentSection !in videoSections) return
        if (currentSection == "home") { renderHomeRows(); return }
        var filtered = allVideos
        if (currentSection == "watchlist") filtered = filtered.filter { isInWatchlist(it) }
        val mix = selectedCineMix
        if (mix != null) {
            val paths = mix.items.map { it.path.lowercase(Locale.ROOT) }.toSet()
            val titles = mix.items.map { normText(it.title) }.toSet()
            filtered = filtered.filter { it.path.lowercase(Locale.ROOT) in paths || normText(it.title) in titles }
        }
        if (selectedVideoKind.isNotBlank()) filtered = filtered.filter { it.kind.equals(selectedVideoKind, ignoreCase = true) }
        if (selectedVideoGenre.isNotBlank()) {
            val wanted = normText(selectedVideoGenre)
            filtered = filtered.filter { v -> v.genres.any { normText(it) == wanted } }
        }
        if (selectedVideoCountry.isNotBlank()) {
            filtered = filtered.filter { v -> (v.country ?: "").split(",").any { it.trim().equals(selectedVideoCountry, ignoreCase = true) } }
        }
        filtered = if (mix != null && collectionOrder) {
            val order = mix.items.withIndex().associate { (i, v) -> v.path.lowercase(Locale.ROOT) to i }
            filtered.sortedBy { order[it.path.lowercase(Locale.ROOT)] ?: Int.MAX_VALUE }
        } else if (selectedVideoOnlyCollections) {
            filtered.filter { !it.collectionName.isNullOrBlank() }.sortedWith(compareBy({ it.collectionName }, { it.year ?: "0000" }))
        } else when (selectedVideoSort) {
            "shuffle" -> filtered.shuffled()
            "marathon" -> filtered.sortedWith(compareByDescending<TvVideo> { it.kind == "series" }.thenByDescending { it.episodeCount })
            "year" -> filtered.sortedByDescending { it.year ?: "0000" }
            "rating" -> filtered.sortedByDescending { it.voteAverage ?: 0.0 }
            "title" -> filtered.sortedBy { normText(it.title) }
            else -> filtered.sortedByDescending { it.id }
        }
        val name = when {
            currentSection == "watchlist" -> "Por ver"
            mix != null -> mix.title
            selectedVideoOnlyCollections -> "Sagas y colecciones"
            selectedVideoGenre.isNotBlank() -> selectedVideoGenre
            selectedVideoCountry.isNotBlank() -> "Cine de $selectedVideoCountry"
            currentSection == "movies" -> "Películas"
            currentSection == "series" -> "Series"
            else -> "Descubre"
        }
        showInfoText(name, if (filtered.size == 1) "1 título" else "${filtered.size} títulos")
        if (mix != null) filtered.firstOrNull { !it.backdrop.isNullOrBlank() }?.let { updateAmbientBackdrop(it) }
        val cells = mutableListOf<TvGridCell>()
        mixesCell()?.let { cells += it }
        if (filtered.isEmpty()) {
            cells += if (currentSection == "watchlist") TvGridCell.Message("Aún no guardaste nada. Usa Por ver en la ficha de un título.")
            else TvGridCell.Message("Ningún título coincide con estos filtros.", "Quitar filtros") { switchSection(currentSection) }
        }
        filtered.forEach { cells += TvGridCell.VideoCardCell(it) }
        gridAdapter.submitAll(cells)
        catalogGrid.scrollToPosition(0)
    }

    private fun openCineMix(mix: TvCineMix, origin: Pair<String, Int>? = null) {
        val genre = selectedVideoGenre
        if (currentSection == "home") switchSection("discover")
        selectedVideoGenre = genre
        selectedCineMix = mix
        collectionOrigin = origin
        rebuildFilterBar()
        renderVideoGrid()
        catalogGrid.post { focusFirstCell() }
    }

    // =========================================================================
    // MÚSICA
    // =========================================================================
    private fun fetchMusicPage(offset: Int, limit: Int, playlistId: String, category: String, genre: String, section: String): TvMusicPage =
        if (playlistId.isNotBlank()) api.musicPlaylistPage(playlistId, offset = offset, limit = limit)
        else api.musicLibraryPage(offset = offset, limit = limit, query = "", category = category, genre = genre, section = section)

    private fun musicServerSection() = if (currentSection == "ost") "nerd" else "music"

    private fun resetAndLoadMusicFirstPage() {
        val gen = musicRequestGen.incrementAndGet()
        val playlist = selectedPlaylistId
        val category = selectedMusicCategory
        val genre = selectedMusicGenre
        val section = musicServerSection()
        loadedMusicTracks.clear()
        musicTotalCount = 0
        musicNextOffset = null
        isMusicPageLoading = true
        gridAdapter.submitAll(emptyList())
        showInfoText(musicTitle(), "")
        showStatus("Cargando música…")
        io.execute {
            try {
                val page = fetchMusicPage(0, 42, playlist, category, genre, section)
                activity.runOnUiThread {
                    if (gen != musicRequestGen.get()) return@runOnUiThread
                    if (page.categories.isNotEmpty()) availableMusicCategories = page.categories
                    if (page.genres.isNotEmpty()) availableMusicGenres = page.genres
                    if (page.playlists.isNotEmpty()) availablePlaylists = page.playlists
                    loadedMusicTracks.addAll(page.items)
                    musicTotalCount = page.total
                    musicNextOffset = page.nextOffset
                    isMusicPageLoading = false
                    statusBanner.visibility = View.GONE
                    rebuildFilterBar()
                    if (currentSection == "playlists" && playlist.isBlank()) renderPlaylistsGrid() else renderMusicGridFirstPage()
                }
            } catch (e: Exception) {
                activity.runOnUiThread {
                    if (gen != musicRequestGen.get()) return@runOnUiThread
                    isMusicPageLoading = false
                    statusBanner.visibility = View.GONE
                    gridAdapter.submitAll(listOf(TvGridCell.Message("No se pudo cargar la música: ${e.message}", "Reintentar") { resetAndLoadMusicFirstPage() }))
                }
            }
        }
    }

    private fun loadNextMusicPage() {
        val offset = musicNextOffset ?: return
        if (isMusicPageLoading || (currentSection == "playlists" && selectedPlaylistId.isBlank())) return
        isMusicPageLoading = true
        val gen = musicRequestGen.get()
        val playlist = selectedPlaylistId
        val category = selectedMusicCategory
        val genre = selectedMusicGenre
        val section = musicServerSection()
        io.execute {
            val page = runCatching { fetchMusicPage(offset, 42, playlist, category, genre, section) }.getOrNull()
            activity.runOnUiThread {
                if (gen != musicRequestGen.get()) return@runOnUiThread
                isMusicPageLoading = false
                if (page == null) return@runOnUiThread
                musicTotalCount = page.total
                musicNextOffset = page.nextOffset
                loadedMusicTracks.addAll(page.items)
                gridAdapter.appendCells(page.items.map { TvGridCell.MusicTrackCell(it) })
            }
        }
    }

    private fun musicTitle() = when {
        selectedPlaylistName.isNotBlank() -> selectedPlaylistName
        selectedMusicCategory.isNotBlank() -> selectedMusicCategory
        selectedMusicGenre.isNotBlank() -> selectedMusicGenre
        currentSection == "ost" -> "OST Nerd"
        currentSection == "playlists" -> "Playlists"
        else -> "Música"
    }

    private fun renderMusicGridFirstPage() {
        val total = String.format(Locale.US, "%,d", musicTotalCount)
        showInfoText(musicTitle(), "$total canciones")
        val cells = mutableListOf<TvGridCell>()
        if (loadedMusicTracks.isEmpty()) {
            cells += TvGridCell.Message("No hay canciones aquí.")
        } else {
            val mixes = mutableListOf(
                MusicMixCard("all", "Reproducir todo", "En este orden", R.drawable.ic_tv_play, Color.parseColor("#065F46")),
                MusicMixCard("shuffle", "Para ti hoy", "Mezcla al azar de esta lista", R.drawable.ic_tv_shuffle, Color.parseColor("#4C1D95"))
            )
            if (selectedPlaylistId.isBlank()) mixes += MusicMixCard("radio", "Radio Kraken", "De tus $total canciones", R.drawable.ic_tv_radio, Color.parseColor("#0C4A6E"))
            cells += TvGridCell.MusicMixesHeader(mixes)
            loadedMusicTracks.forEach { cells += TvGridCell.MusicTrackCell(it) }
        }
        gridAdapter.submitAll(cells)
        catalogGrid.scrollToPosition(0)
    }

    private fun playMusicMix(id: String) {
        val tracks = loadedMusicTracks.toList()
        if (tracks.isEmpty()) return
        if (id != "radio") {
            val queue = if (id == "all") tracks else tracks.shuffled()
            activity.playAudio(queue.first(), queue)
            return
        }
        // Radio: tramos al azar de toda la biblioteca, no solo de lo ya cargado.
        val total = musicTotalCount
        val category = selectedMusicCategory
        val genre = selectedMusicGenre
        val section = musicServerSection()
        val gen = musicRequestGen.get()
        Toast.makeText(activity, "Preparando la radio…", Toast.LENGTH_SHORT).show()
        io.execute {
            val queue = (1..4).flatMap {
                runCatching { fetchMusicPage((0..(total - 25).coerceAtLeast(0)).random(), 25, "", category, genre, section).items }.getOrDefault(emptyList())
            }.distinctBy { it.id }.shuffled().ifEmpty { tracks.shuffled() }
            activity.runOnUiThread { if (gen == musicRequestGen.get()) activity.playAudio(queue.first(), queue) }
        }
    }

    private fun openPlaylistList() {
        musicRequestGen.incrementAndGet()
        isMusicPageLoading = false
        selectedPlaylistId = ""
        selectedPlaylistName = ""
        statusBanner.visibility = View.GONE
        renderPlaylistsGrid()
    }

    private fun renderPlaylistsGrid() {
        showInfoText("Playlists", if (availablePlaylists.size == 1) "1 lista" else "${availablePlaylists.size} listas")
        gridAdapter.submitAll(availablePlaylists.map { TvGridCell.PlaylistCardCell(it) }.ifEmpty { listOf(TvGridCell.Message("Todavía no tienes playlists.")) })
        catalogGrid.scrollToPosition(0)
    }

    private class SynapseStep(val question: String, val hint: String, val options: List<Pair<String, String>>, val picked: MutableSet<String>)

    private fun showKrakenSynapseWizard() {
        val fill = ViewGroup.LayoutParams.MATCH_PARENT
        val wrap = ViewGroup.LayoutParams.WRAP_CONTENT
        val steps = listOf(
            SynapseStep("¿Qué te apetece ver?", "Elige una o varias opciones", listOf(
                "dark" to "Oscura y tensa", "adrenaline" to "Acción y adrenalina", "mind" to "Ciencia ficción",
                "laugh" to "Ligera y divertida", "emotion" to "Drama y emoción", "doc" to "Real o documental"), mutableSetOf()),
            SynapseStep("¿Algún tema en especial?", "Puedes dejarlo en blanco", listOf(
                "theme:vampires" to "Vampiros", "theme:cult" to "Cine de culto", "theme:mindfuck" to "Que rompa la cabeza",
                "theme:cyberpunk" to "Cyberpunk", "theme:zombies" to "Zombis", "theme:serial_killers" to "Asesinos en serie",
                "theme:occult" to "Ocultismo", "theme:space" to "Espacio", "theme:heist" to "Atracos y robos",
                "theme:martial_arts" to "Artes marciales"), mutableSetOf()),
            SynapseStep("¿Cuánto tiempo tienes?", "Formato y duración", listOf(
                "movie" to "Película", "series" to "Serie", "short" to "Corta, menos de 95 min", "epic" to "Larga, más de 2 horas"), mutableSetOf()),
            SynapseStep("Un último detalle", "Afina la recomendación", listOf(
                "unwatched" to "Que no haya visto", "top_rated" to "Bien valorada (7.5+)", "retro" to "Anterior a 2005",
                "recent" to "De 2020 en adelante", "audio_es" to "Audio en español"), mutableSetOf("unwatched"))
        )
        var step = 0
        var seed = (System.currentTimeMillis() % 1000).toInt()
        var request = 0

        val dialog = Dialog(activity, android.R.style.Theme_Black_NoTitleBar_Fullscreen)
        val root = FrameLayout(activity).apply { setBackgroundColor(TvUi.INK) }
        val backdrop = ImageView(activity).apply { scaleType = ImageView.ScaleType.CENTER_CROP; alpha = 0.85f }
        root.addView(backdrop, FrameLayout.LayoutParams(fill, fill))
        root.addView(View(activity).apply {
            background = GradientDrawable(GradientDrawable.Orientation.LEFT_RIGHT,
                intArrayOf(Color.parseColor("#F205070B"), Color.parseColor("#B305070B"), Color.parseColor("#3305070B")))
        }, FrameLayout.LayoutParams(fill, fill))
        root.addView(View(activity).apply {
            background = GradientDrawable(GradientDrawable.Orientation.TOP_BOTTOM,
                intArrayOf(Color.TRANSPARENT, Color.parseColor("#4D05070B"), Color.parseColor("#F205070B")))
        }, FrameLayout.LayoutParams(fill, fill))
        val col = LinearLayout(activity).apply {
            orientation = LinearLayout.VERTICAL
            gravity = Gravity.CENTER_VERTICAL
            clipChildren = false
            clipToPadding = false
            setPadding(dp(56), dp(32), dp(56), dp(32))
        }
        root.addView(col, FrameLayout.LayoutParams(fill, fill))

        fun line(value: String?, size: Float, color: Int, bold: Boolean = false, lines: Int = 1, top: Int = 0, width: Int = 640) {
            if (value.isNullOrBlank()) return
            col.addView(TvUi.text(activity, value, size, color, bold, lines), LinearLayout.LayoutParams(dp(width), wrap).apply { topMargin = dp(top) })
        }
        fun buttons(top: Int, vararg views: View) = col.addView(LinearLayout(activity).apply {
            clipChildren = false
            views.forEach { addView(it) }
        }, LinearLayout.LayoutParams(fill, wrap).apply { topMargin = dp(top) })

        lateinit var showStep: () -> Unit

        fun showResult(top: TvSynapseMatch?, retry: () -> Unit) {
            col.removeAllViews()
            val restart = pillButton("Empezar de nuevo", R.drawable.ic_tv_restart) { step = 0; showStep() }
            if (top == null) {
                line("Sin resultados", 30f, Color.WHITE, bold = true)
                line("No hay títulos en tu biblioteca con esa combinación. Prueba con menos opciones.", 15f, TvDesignTokens.TEXT_SECONDARY, lines = 2, top = 6)
                buttons(20, restart)
                restart.requestFocus()
                return
            }
            loadBackdrop(top.video, backdrop)
            line("${top.affinityPct}% de afinidad", 14f, TvDesignTokens.ACCENT_EMERALD, bold = true)
            line(top.video.title, 36f, Color.WHITE, bold = true, lines = 2, top = 2)
            line(metaLine(top.video), 14f, TvDesignTokens.TEXT_SECONDARY, top = 4)
            line(top.overview?.takeIf { it.isNotBlank() } ?: "Sin sinopsis.", 14.5f, Color.parseColor("#E2E8F0"), lines = 4, top = 10, width = 600)
            line(top.reasons.joinToString("   ·   ") { r -> steps.firstNotNullOfOrNull { st -> st.options.firstOrNull { it.first == r }?.second } ?: r }, 12.5f, TvDesignTokens.TEXT_MUTED, lines = 2, top = 8)
            val isSeries = top.video.kind == "series"
            val play = pillButton(if (isSeries) "Ver episodios" else "Reproducir", R.drawable.ic_tv_play, primary = true) {
                dialog.dismiss()
                if (isSeries) SeriesDetailActivity.launch(activity, top.video) else activity.play(top.video)
            }
            buttons(20, play, pillButton("Otra opción", R.drawable.ic_tv_shuffle) { retry() }, restart)
            play.requestFocus()
        }

        fun search() {
            val current = ++request
            col.removeAllViews()
            line("Buscando en tu biblioteca…", 26f, Color.WHITE, bold = true)
            io.execute {
                val found = runCatching {
                    api.fetchSynapse(
                        vibes = steps[0].picked.toList(), ingredients = steps[1].picked.toList(),
                        formats = steps[2].picked.toList(), affinities = steps[3].picked.toList(),
                        seed = seed, kidMode = quickKidMode
                    )
                }.getOrDefault(emptyList())
                activity.runOnUiThread {
                    if (dialog.isShowing && current == request) showResult(found.firstOrNull()) { seed += 17; search() }
                }
            }
        }

        showStep = {
            request++
            val now = steps[step]
            col.removeAllViews()
            backdrop.setImageDrawable(null)
            line("Sinapsis  ·  ${step + 1} de ${steps.size}", 13f, TvDesignTokens.ACCENT_EMERALD, bold = true)
            line(now.question, 32f, Color.WHITE, bold = true, top = 4)
            line(now.hint, 14.5f, TvDesignTokens.TEXT_SECONDARY, top = 4)
            var first: View? = null
            now.options.chunked(3).forEachIndexed { index, chunk ->
                buttons(if (index == 0) 20 else 10, *chunk.map { (id, label) ->
                    TvUi.text(activity, label, 14.5f, bold = true).apply {
                        isFocusable = true
                        isClickable = true
                        setPadding(dp(18), dp(10), dp(18), dp(10))
                        fun paint() {
                            val on = id in now.picked
                            background = when {
                                isFocused -> TvUi.rounded(Color.WHITE, dp(22).toFloat(), if (on) dp(3) else 0, TvDesignTokens.ACCENT_PRIMARY)
                                on -> TvUi.rounded(Color.parseColor("#4D10B981"), dp(22).toFloat(), dp(1), TvDesignTokens.ACCENT_EMERALD)
                                else -> TvUi.rounded(Color.parseColor("#1FFFFFFF"), dp(22).toFloat(), dp(1), Color.parseColor("#1FFFFFFF"))
                            }
                            setTextColor(if (isFocused) TvUi.INK else Color.WHITE)
                            contentDescription = if (on) "$label, elegido" else label
                        }
                        paint()
                        setOnFocusChangeListener { _, _ -> paint() }
                        setOnClickListener { if (!now.picked.remove(id)) now.picked.add(id); paint() }
                        layoutParams = LinearLayout.LayoutParams(wrap, wrap).apply { rightMargin = dp(10) }
                        if (first == null) first = this
                    }
                }.toTypedArray())
            }
            val last = step == steps.lastIndex
            val next = pillButton(if (last) "Ver recomendación" else "Siguiente", if (last) R.drawable.ic_tv_sparkles else R.drawable.ic_tv_next, primary = true) {
                if (last) search() else { step++; showStep() }
            }
            if (last) buttons(26, next) else buttons(26, next, pillButton("Recomendar ya", R.drawable.ic_tv_sparkles) { search() })
            first?.requestFocus()
        }

        dialog.setOnKeyListener { _, code, event ->
            if (code == KeyEvent.KEYCODE_BACK && event.action == KeyEvent.ACTION_UP && step > 0) {
                step--
                showStep()
                true
            } else false
        }
        dialog.setContentView(root)
        dialog.show()
        showStep()
    }

    // =========================================================================
    // PANEL DE BÚSQUEDA EN VIVO ESTILO NETFLIX (NAVEGACIÓN D-PAD 100% FIJA)
    // =========================================================================
    private fun buildSearchPanel(): LinearLayout {
        val root = LinearLayout(activity).apply {
            orientation = LinearLayout.HORIZONTAL
            layoutParams = FrameLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.MATCH_PARENT
            )
            setPadding(dp(40), dp(10), dp(33), 0)
        }

        // Columna Izquierda: Teclado simétrico 6x6 estilo Netflix con rutas de foco explícitas
        val leftKeyboardCol = LinearLayout(activity).apply {
            orientation = LinearLayout.VERTICAL
            layoutParams = LinearLayout.LayoutParams(dp(296), ViewGroup.LayoutParams.WRAP_CONTENT).apply {
                rightMargin = dp(18)
            }
            setPadding(dp(14), dp(12), dp(14), dp(12))
            background = GradientDrawable().apply {
                setColor(TvUi.GLASS)
                cornerRadius = dp(18).toFloat()
                setStroke(dp(1), Color.parseColor("#1FFFFFFF"))
            }
        }

        // 1. Selector de modo de búsqueda: Video vs Música
        val modeRow = LinearLayout(activity).apply {
            orientation = LinearLayout.HORIZONTAL
            layoutParams = LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.WRAP_CONTENT
            ).apply {
                bottomMargin = dp(8)
            }
        }

        fun createModeToggle(label: String, target: String): TextView {
            return TextView(activity).apply {
                id = View.generateViewId()
                text = label
                textSize = 12.5f
                gravity = Gravity.CENTER
                setTextColor(Color.WHITE)
                setTypeface(typeface, Typeface.BOLD)
                isFocusable = true
                isFocusableInTouchMode = true
                setPadding(dp(10), dp(8), dp(10), dp(8))
                layoutParams = LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f).apply {
                    if (target == "video") rightMargin = dp(6)
                }
                setOnFocusChangeListener { _, _ -> updateSearchModeButtons() }
                setOnClickListener {
                    searchTarget = target
                    updateSearchModeButtons()
                    triggerLiveSearch(immediate = true)
                }
            }
        }

        searchModeVideoBtn = createModeToggle("Video", "video")
        searchModeMusicBtn = createModeToggle("Música", "music")
        searchModeVideoBtn.nextFocusRightId = searchModeMusicBtn.id
        searchModeMusicBtn.nextFocusLeftId = searchModeVideoBtn.id

        modeRow.addView(searchModeVideoBtn)
        modeRow.addView(searchModeMusicBtn)
        leftKeyboardCol.addView(modeRow)

        // 2. Visor de búsqueda en vivo NO enfocable (evita que EditText secuestre las flechas del control remoto)
        searchDisplayBox = TextView(activity).apply {
            text = "Escribe un título…"
            textSize = 14f
            setTextColor(Color.parseColor("#9CA3AF"))
            setTypeface(typeface, Typeface.BOLD)
            setSingleLine(true)
            ellipsize = TextUtils.TruncateAt.START
            isFocusable = false
            isFocusableInTouchMode = false
            setPadding(dp(12), dp(10), dp(12), dp(10))
            background = GradientDrawable().apply {
                setColor(Color.parseColor("#66000000"))
                cornerRadius = dp(20).toFloat()
                setStroke(dp(1), Color.parseColor("#6610B981"))
            }
            layoutParams = LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.WRAP_CONTENT
            ).apply {
                bottomMargin = dp(8)
            }
        }
        leftKeyboardCol.addView(searchDisplayBox)

        // 3. Fila de 4 teclas especiales de control (Espacio, Borrar, Limpiar, Ñ)
        val actionKeysRow = LinearLayout(activity).apply {
            orientation = LinearLayout.HORIZONTAL
            layoutParams = LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.WRAP_CONTENT
            ).apply {
                bottomMargin = dp(6)
            }
        }

        fun makeActionKey(label: String, weight: Float, onClick: () -> Unit): TextView {
            return TextView(activity).apply {
                id = View.generateViewId()
                text = label
                textSize = 11.5f
                gravity = Gravity.CENTER
                setTextColor(Color.WHITE)
                setTypeface(typeface, Typeface.BOLD)
                isFocusable = true
                isFocusableInTouchMode = true
                setPadding(dp(4), dp(8), dp(4), dp(8))
                background = keyDrawable(focused = false)
                layoutParams = LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, weight).apply {
                    rightMargin = dp(4)
                }
                setOnFocusChangeListener { v, focused ->
                    v.scaleX = if (focused) 1.05f else 1.0f
                    v.scaleY = if (focused) 1.05f else 1.0f
                    v.background = keyDrawable(focused)
                    (v as TextView).setTextColor(if (focused) TvUi.INK else Color.WHITE)
                }
                setOnClickListener { onClick() }
            }
        }

        val btnSpace = makeActionKey("Espacio", 1.25f) { updateSearchQuery(searchQuery + " ") }
        val btnBackspace = makeActionKey("Borrar", 1.1f) {
            if (searchQuery.isNotEmpty()) updateSearchQuery(searchQuery.dropLast(1))
        }
        val btnClear = makeActionKey("Limpiar", 1.1f) { updateSearchQuery("") }
        val btnEnye = makeActionKey("Ñ", 0.65f) { updateSearchQuery(searchQuery + "ñ") }

        val actionButtons = listOf(btnSpace, btnBackspace, btnClear, btnEnye)
        actionButtons.forEach { actionKeysRow.addView(it) }
        leftKeyboardCol.addView(actionKeysRow)

        // 4. Matriz simétrica exacta de 6x6 (36 teclas: A-Z y 0-9, sin huecos vacíos)
        val matrixChars = listOf(
            listOf("A", "B", "C", "D", "E", "F"),
            listOf("G", "H", "I", "J", "K", "L"),
            listOf("M", "N", "O", "P", "Q", "R"),
            listOf("S", "T", "U", "V", "W", "X"),
            listOf("Y", "Z", "0", "1", "2", "3"),
            listOf("4", "5", "6", "7", "8", "9")
        )

        val keyViewsMatrix = Array(6) { Array<TextView?>(6) { null } }
        val keysGridContainer = LinearLayout(activity).apply {
            orientation = LinearLayout.VERTICAL
        }

        for (r in 0 until 6) {
            val rowLayout = LinearLayout(activity).apply {
                orientation = LinearLayout.HORIZONTAL
                layoutParams = LinearLayout.LayoutParams(
                    ViewGroup.LayoutParams.MATCH_PARENT,
                    ViewGroup.LayoutParams.WRAP_CONTENT
                ).apply {
                    bottomMargin = dp(4)
                }
            }
            for (c in 0 until 6) {
                val ch = matrixChars[r][c]
                val keyBtn = TextView(activity).apply {
                    id = View.generateViewId()
                    text = ch
                    textSize = 14f
                    gravity = Gravity.CENTER
                    setTextColor(Color.WHITE)
                    setTypeface(typeface, Typeface.BOLD)
                    isFocusable = true
                    isFocusableInTouchMode = true
                    setPadding(0, dp(8), 0, dp(8))
                    background = keyDrawable(focused = false)
                    layoutParams = LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f).apply {
                        if (c < 5) rightMargin = dp(4)
                    }
                    setOnFocusChangeListener { v, focused ->
                        v.scaleX = if (focused) 1.08f else 1.0f
                        v.scaleY = if (focused) 1.08f else 1.0f
                        v.background = keyDrawable(focused)
                        (v as TextView).setTextColor(if (focused) TvUi.INK else Color.WHITE)
                    (v as TextView).setTextColor(if (focused) TvUi.INK else Color.WHITE)
                    }
                    setOnClickListener {
                        updateSearchQuery(searchQuery + ch.lowercase(Locale.ROOT))
                    }
                }
                keyViewsMatrix[r][c] = keyBtn
                rowLayout.addView(keyBtn)
            }
            keysGridContainer.addView(rowLayout)
        }
        leftKeyboardCol.addView(keysGridContainer)
        firstKeyboardKey = keyViewsMatrix[0][0]

        // Enlazar navegación D-Pad explícita entre las 36 teclas, fila de acciones y botones de modo
        // para que el foco JAMÁS se pierda ni salte fuera del teclado por accidente.
        for (i in actionButtons.indices) {
            val btn = actionButtons[i]
            btn.nextFocusUpId = if (i < 2) searchModeVideoBtn.id else searchModeMusicBtn.id
            btn.nextFocusDownId = keyViewsMatrix[0][(i * 2).coerceAtMost(5)]!!.id
            if (i > 0) btn.nextFocusLeftId = actionButtons[i - 1].id
            if (i < actionButtons.lastIndex) btn.nextFocusRightId = actionButtons[i + 1].id
        }
        searchModeVideoBtn.nextFocusDownId = btnSpace.id
        searchModeMusicBtn.nextFocusDownId = btnClear.id
        val navSearch = navItems.getValue("search").root.apply { id = View.generateViewId() }
        searchModeVideoBtn.nextFocusUpId = navSearch.id
        searchModeMusicBtn.nextFocusUpId = navSearch.id

        for (r in 0 until 6) {
            for (c in 0 until 6) {
                val cell = keyViewsMatrix[r][c]!!
                // Up
                cell.nextFocusUpId = if (r == 0) {
                    when (c) {
                        0, 1 -> btnSpace.id
                        2, 3 -> btnBackspace.id
                        4 -> btnClear.id
                        else -> btnEnye.id
                    }
                } else {
                    keyViewsMatrix[r - 1][c]!!.id
                }
                // Down (en la última fila se queda fijo abajo para no perder el foco)
                cell.nextFocusDownId = if (r < 5) keyViewsMatrix[r + 1][c]!!.id else cell.id
                // Left
                if (c > 0) {
                    cell.nextFocusLeftId = keyViewsMatrix[r][c - 1]!!.id
                }
                // Right
                if (c < 5) {
                    cell.nextFocusRightId = keyViewsMatrix[r][c + 1]!!.id
                }
            }
        }

        // Columna Derecha: Resultados actualizándose en tiempo real en cuadrícula vertical
        val rightResultsCol = LinearLayout(activity).apply {
            orientation = LinearLayout.VERTICAL
            layoutParams = LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.MATCH_PARENT, 1f)
        }

        searchStatusLabel = TextView(activity).apply {
            text = ""
            textSize = 15.5f
            setTextColor(Color.WHITE)
            setTypeface(typeface, Typeface.BOLD)
            setPadding(dp(8), dp(2), dp(8), dp(10))
        }
        rightResultsCol.addView(searchStatusLabel)

        val searchGridManager = AlignedGridManager(activity, searchSpanCount, trapLeft = false)
        searchResultsGrid = RecyclerView(activity).apply {
            layoutManager = searchGridManager
            clipToPadding = false
            setPadding(dp(4), dp(4), dp(8), dp(48))
            itemAnimator = null
            isFocusable = false
        }
        searchResultsAdapter = CatalogGridAdapter(isSearchGrid = true)
        searchResultsGrid.adapter = searchResultsAdapter
        rightResultsCol.addView(searchResultsGrid, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, 0, 1f))

        root.addView(leftKeyboardCol)
        root.addView(rightResultsCol)
        return root
    }

    private fun updateSearchQuery(newValue: String) {
        searchQuery = newValue
        searchDisplayBox.text = if (newValue.isEmpty()) "Escribe un título…" else "$newValue▏"
        searchDisplayBox.setTextColor(if (newValue.isEmpty()) TvDesignTokens.TEXT_MUTED else TvDesignTokens.ACCENT_EMERALD)
        triggerLiveSearch(immediate = newValue.isEmpty())
    }

    private fun updateSearchModeButtons() {
        listOf(searchModeVideoBtn to "video", searchModeMusicBtn to "music").forEach { (btn, target) ->
            btn.background = pillDrawable(TvDesignTokens.ACCENT_PRIMARY, active = searchTarget == target, focused = btn.isFocused)
            btn.setTextColor(if (btn.isFocused) TvUi.INK else Color.WHITE)
        }
    }

    private fun triggerLiveSearch(immediate: Boolean) {
        searchRunnable?.let { mainHandler.removeCallbacks(it) }
        // Desde este momento ninguna respuesta anterior puede pintarse.
        val gen = searchRequestGen.incrementAndGet()
        val task = Runnable { if (gen == searchRequestGen.get() && currentSection == "search") executeLiveSearch(gen) }
        searchRunnable = task
        mainHandler.postDelayed(task, if (immediate) 0L else 220L)
    }

    private fun executeLiveSearch(gen: Int) {
        val q = searchQuery.trim()
        val clean = normText(q)
        searchResultsGrid.scrollToPosition(0)
        if (searchTarget == "video") {
            val tokens = clean.split(SPACES).filter { it.isNotEmpty() }
            val matches = if (tokens.isEmpty()) allVideos.sortedByDescending { it.id }.take(40) else allVideos.filter { v ->
                val haystack = normText("${v.title} ${v.genres.joinToString(" ")} ${v.year.orEmpty()} ${v.category} ${v.path} ${v.director.orEmpty()} ${v.cast.orEmpty()} ${v.studio.orEmpty()} ${v.collectionName.orEmpty()} ${v.keywords.orEmpty()} ${v.resolution.orEmpty()}")
                tokens.all { haystack.contains(it) }
            }.sortedByDescending { normText(it.title).contains(clean) }
            searchStatusLabel.text = when {
                !catalogLoaded -> "Cargando tu biblioteca…"
                tokens.isEmpty() -> "Añadidos hace poco"
                matches.isEmpty() -> "Sin resultados para “$q”"
                matches.size == 1 -> "1 resultado para “$q”"
                else -> "${matches.size} resultados para “$q”"
            }
            searchResultsAdapter.submitAll(matches.map { TvGridCell.VideoCardCell(it) })
            return
        }
        // Los resultados anteriores se quitan ya: no deben quedar bajo una búsqueda distinta.
        searchResultsAdapter.submitAll(emptyList())
        searchStatusLabel.text = if (q.isBlank()) "Cargando canciones…" else "Buscando “$q”…"
        io.execute {
            if (gen != searchRequestGen.get()) return@execute
            val result = runCatching {
                var page = api.musicLibraryPage(offset = 0, limit = 60, query = q)
                if (page.items.isEmpty() && clean.isNotBlank() && clean != q) page = api.musicLibraryPage(offset = 0, limit = 60, query = clean)
                page
            }
            activity.runOnUiThread {
                if (gen != searchRequestGen.get() || currentSection != "search") return@runOnUiThread
                val page = result.getOrNull()
                if (page == null) {
                    searchStatusLabel.text = "No se pudo buscar: ${result.exceptionOrNull()?.message}"
                    return@runOnUiThread
                }
                val total = String.format(Locale.US, "%,d", page.total)
                searchStatusLabel.text = when {
                    q.isBlank() -> "$total canciones"
                    page.items.isEmpty() -> "Sin resultados para “$q”"
                    page.total > page.items.size -> "$total canciones para “$q” · se muestran ${page.items.size}"
                    else -> "$total canciones para “$q”"
                }
                searchResultsAdapter.submitAll(page.items.map { TvGridCell.MusicTrackCell(it) })
            }
        }
    }

    // =========================================================================
    // DIÁLOGOS DE BÓVEDA +18 Y CUENTA
    // =========================================================================
    private fun showMasterPinDialog() {
        val input = EditText(activity).apply {
            hint = "PIN de 4 a 8 números"
            textSize = 18f
            gravity = Gravity.CENTER
            setTextColor(Color.WHITE)
            setHintTextColor(TvDesignTokens.TEXT_MUTED)
            inputType = InputType.TYPE_CLASS_NUMBER or InputType.TYPE_NUMBER_VARIATION_PASSWORD
            setPadding(dp(16), dp(12), dp(16), dp(12))
            background = TvUi.rounded(Color.parseColor("#66000000"), dp(24).toFloat(), dp(1), Color.parseColor("#6610B981"))
        }
        SidePanel(activity, "Contenido +18") {
            note("Escribe el PIN de contenido +18 para mostrarlo en esta TV.", 14f, TvDesignTokens.TEXT_SECONDARY)
            view(input)
            note("")
            option("Desbloquear", iconRes = R.drawable.ic_tv_lock) {
                val pin = input.text.toString().trim()
                if (pin.isEmpty()) return@option
                SessionStore.saveMasterPin(activity, pin)
                dismiss()
                loadInitialVideoCatalog()
            }
            option("Bloquear de nuevo", "Oculta el contenido +18") {
                SessionStore.saveMasterPin(activity, null)
                dismiss()
                loadInitialVideoCatalog()
            }
        }.show()
        input.post { input.requestFocus() }
    }

    private fun showAccountDialog() {
        val videoOptions = listOf("original" to "Original", "1080p" to "1080p · 6 Mbps", "720p" to "720p · 3 Mbps", "480p" to "480p · ahorro", "360p" to "360p · red lenta")
        val audioOptions = listOf("original" to "Original", "normal" to "Normal · 160 kbps", "saver" to "Ahorro · 96 kbps", "ultra" to "Ahorro extremo · 64 kbps")
        fun nameOf(options: List<Pair<String, String>>, key: String) = options.firstOrNull { it.first == key }?.second ?: key
        SidePanel(activity, "Tu cuenta") {
            note("${SessionStore.email(activity).orEmpty().ifBlank { "Sesión vinculada" }}\n${SessionStore.server(activity)}", 14f, TvDesignTokens.TEXT_SECONDARY)
            section("Reproducción")
            option("Calidad de video", nameOf(videoOptions, SessionStore.videoQuality(activity)), iconRes = R.drawable.ic_tv_quality) {
                showListPicker("Calidad de video", videoOptions, SessionStore.videoQuality(activity)) { SessionStore.saveVideoQuality(activity, it); refresh() }
            }
            option("Calidad de música", nameOf(audioOptions, SessionStore.audioQuality(activity)), iconRes = R.drawable.ic_tv_headphones) {
                showListPicker("Calidad de música", audioOptions, SessionStore.audioQuality(activity)) { SessionStore.saveAudioQuality(activity, it); refresh() }
            }
            section("Sesión")
            option("Cerrar sesión", "Para entrar con otra cuenta", iconRes = R.drawable.ic_tv_user, danger = true) {
                dismiss()
                io.execute {
                    // Avisa al servidor para que el acceso de esta TV deje de valer, y conserva su dirección.
                    runCatching { api.logout() }
                    val server = SessionStore.server(activity)
                    SessionStore.clear(activity)
                    if (server.isNotBlank()) SessionStore.saveServer(activity, server)
                    activity.runOnUiThread { activity.recreate() }
                }
            }
        }.show()
    }

    // =========================================================================
    // FICHA DE PELÍCULA
    // =========================================================================
    private fun showMovieDetailDialog(video: TvVideo) {
        val dlg = Dialog(activity, android.R.style.Theme_Black_NoTitleBar_Fullscreen)
        val fill = ViewGroup.LayoutParams.MATCH_PARENT
        val wrap = ViewGroup.LayoutParams.WRAP_CONTENT
        val root = FrameLayout(activity).apply { setBackgroundColor(TvUi.INK) }
        val backdrop = ImageView(activity).apply { scaleType = ImageView.ScaleType.CENTER_CROP; alpha = 0.9f }
        root.addView(backdrop, FrameLayout.LayoutParams(fill, fill))
        loadBackdrop(video, backdrop)
        root.addView(View(activity).apply {
            background = GradientDrawable(GradientDrawable.Orientation.LEFT_RIGHT,
                intArrayOf(Color.parseColor("#F205070B"), Color.parseColor("#A605070B"), Color.parseColor("#2605070B")))
        }, FrameLayout.LayoutParams(fill, fill))
        root.addView(View(activity).apply {
            background = GradientDrawable(GradientDrawable.Orientation.TOP_BOTTOM,
                intArrayOf(Color.parseColor("#3305070B"), Color.parseColor("#4D05070B"), Color.parseColor("#FA05070B")))
        }, FrameLayout.LayoutParams(fill, fill))

        val col = LinearLayout(activity).apply {
            orientation = LinearLayout.VERTICAL
            clipChildren = false
            clipToPadding = false
            setPadding(dp(48), dp(70), dp(48), dp(28))
        }
        fun line(value: String?, size: Float, color: Int, bold: Boolean = false, lines: Int = 1, width: Int = 640, top: Int = 0) {
            if (value.isNullOrBlank()) return
            col.addView(TvUi.text(activity, value, size, color, bold, lines), LinearLayout.LayoutParams(dp(width), wrap).apply { topMargin = dp(top) })
        }
        line(video.collectionName, 12.5f, TvDesignTokens.ACCENT_EMERALD, bold = true)
        line(video.title, 34f, Color.WHITE, bold = true, lines = 2)
        line(metaLine(video), 14f, TvDesignTokens.TEXT_SECONDARY, top = 4)
        line(video.overview?.takeIf { it.isNotBlank() } ?: "Sin sinopsis.", 14.5f, Color.parseColor("#E2E8F0"), lines = 4, width = 600, top = 10)
        line(listOfNotNull(
            video.director?.takeIf { it.isNotBlank() }?.let { "Dirección: $it" },
            video.cast?.takeIf { it.isNotBlank() }?.let { "Reparto: $it" }
        ).joinToString("   ·   "), 12.5f, TvDesignTokens.TEXT_MUTED, lines = 2, width = 600, top = 8)

        val actions = LinearLayout(activity).apply {
            gravity = Gravity.TOP
            clipChildren = false
            clipToPadding = false
            setPadding(0, dp(16), 0, dp(6))
        }
        var audioTrack: Int? = null
        var tracks: List<AudioTrack> = emptyList()
        val play = pillButton(if (video.resumeSeconds > 0) "Reanudar" else "Reproducir", R.drawable.ic_tv_play, primary = true) {
            dlg.dismiss()
            activity.play(video, video.resumeSeconds, audioTrack = audioTrack)
        }.apply { setPadding(dp(20), dp(12), dp(24), dp(12)); textSize = 15f }
        actions.addView(play, LinearLayout.LayoutParams(wrap, wrap).apply { topMargin = dp(4); rightMargin = dp(12) })
        fun round(icon: Int, label: String, onClick: (RoundIconButton) -> Unit) = RoundIconButton(activity).apply {
            set(icon, label)
            setOnClickListener { onClick(this) }
            actions.addView(this)
        }
        if (video.resumeSeconds > 0) round(R.drawable.ic_tv_restart, "Desde el inicio") { dlg.dismiss(); activity.play(video, 0L, audioTrack = audioTrack) }
        val audioBtn = round(R.drawable.ic_tv_audio, "Audio") { btn ->
            SidePanel(activity, "Audio") {
                option("Automático", "El idioma principal del archivo", selected = audioTrack == null) { audioTrack = null; btn.set(R.drawable.ic_tv_audio, "Audio"); dismiss() }
                tracks.forEach { t ->
                    val name = t.title.ifBlank { t.language.uppercase(Locale.ROOT) }
                    option(name, selected = audioTrack == t.index) { audioTrack = t.index; btn.set(R.drawable.ic_tv_audio, name.substringBefore(" (").take(14)); dismiss() }
                }
            }.show()
        }
        audioBtn.visibility = View.GONE
        round(if (isInWatchlist(video)) R.drawable.ic_tv_check else R.drawable.ic_tv_plus, "Por ver") { btn ->
            toggleWatchlist(video) { added -> btn.set(if (added) R.drawable.ic_tv_check else R.drawable.ic_tv_plus, "Por ver"); btn.accented = added }
        }.accented = isInWatchlist(video)
        round(R.drawable.ic_tv_rooms, "Crear sala") { dlg.dismiss(); activity.play(video, video.resumeSeconds, audioTrack = audioTrack, openRoom = true) }
        round(R.drawable.ic_tv_share, "Compartir") {
            io.execute {
                val url = runCatching { api.createShareLink(video.id, video.path, 24) }
                activity.runOnUiThread {
                    if (activity.isDestroyed) return@runOnUiThread
                    url.onSuccess { showLinkPanel(activity, "Compartir video", it, "Funciona durante 24 horas, sin cuenta.") }
                        .onFailure { Toast.makeText(activity, it.message ?: "No se pudo crear el enlace", Toast.LENGTH_LONG).show() }
                }
            }
        }
        TvUi.clampRowFocus(actions)
        col.addView(actions)

        val similarTitle = TvUi.text(activity, "Títulos similares", 16f, bold = true).apply { setPadding(0, dp(14), 0, dp(8)); visibility = View.GONE }
        val similarAdapter = VideoRowAdapter(onFocus = {}) { sim -> dlg.dismiss(); openDetail(sim) }
        val similarRow = RecyclerView(activity).apply {
            layoutManager = AlignedRowManager(this@NativeTvHomeController.activity)
            adapter = similarAdapter
            itemAnimator = null
            isFocusable = false
            clipToPadding = false
            clipChildren = false
            visibility = View.GONE
        }
        col.addView(similarTitle)
        col.addView(similarRow, LinearLayout.LayoutParams(fill, wrap))
        val scroll = ScrollView(activity).apply { isVerticalScrollBarEnabled = false; addView(col) }
        root.addView(scroll, FrameLayout.LayoutParams(fill, fill))
        dlg.setContentView(root)
        dlg.show()
        play.requestFocus()

        val kid = quickKidMode
        io.execute {
            val found = if (video.id > 0) runCatching { api.getMediaTracks(video.id) }.getOrDefault(emptyList()) else emptyList()
            activity.runOnUiThread {
                tracks = found
                if (found.size > 1) audioBtn.visibility = View.VISIBLE
            }
        }
        io.execute {
            val sims = runCatching { api.similarVideos(video.id, kidMode = kid) }.getOrDefault(emptyList()).take(14)
            activity.runOnUiThread {
                if (!dlg.isShowing || sims.isEmpty()) return@runOnUiThread
                similarTitle.visibility = View.VISIBLE
                similarRow.visibility = View.VISIBLE
                similarAdapter.submit(sims, landscape = false)
            }
        }
    }

    // =========================================================================
    // TARJETAS Y FILAS
    // =========================================================================
    private inner class CatalogGridAdapter(private val isSearchGrid: Boolean) : RecyclerView.Adapter<RecyclerView.ViewHolder>() {
        private val cells = mutableListOf<TvGridCell>()

        fun submitAll(newCells: List<TvGridCell>) {
            cells.clear()
            cells.addAll(newCells)
            if (!isSearchGrid) rowStates.clear()
            notifyDataSetChanged()
        }

        fun appendCells(more: List<TvGridCell>) {
            if (more.isEmpty()) return
            val start = cells.size
            cells.addAll(more)
            notifyItemRangeInserted(start, more.size)
        }

        fun updateRow(row: TvGridCell.VideoRow, index: Int) {
            val at = cells.indexOfFirst { it is TvGridCell.VideoRow && it.id == row.id }
            when {
                at < 0 -> if (row.items.isNotEmpty()) {
                    val pos = index.coerceAtMost(cells.size)
                    cells.add(pos, row)
                    notifyItemInserted(pos)
                }
                row.items.isEmpty() -> { cells.removeAt(at); notifyItemRemoved(at) }
                cells[at] != row -> {
                    cells[at] = row
                    val holder = catalogGrid.findViewHolderForAdapterPosition(at) as? VideoRowHolder
                    if (holder != null) holder.adapter.submit(row.items, row.landscape) else notifyItemChanged(at)
                }
            }
        }

        /** En Inicio las mezclas van justo antes de "Mejor calificadas", donde las pone renderHomeRows. */
        fun updateHomeMixes(cell: TvGridCell.CineMixesHeader?) {
            val at = cells.indexOfFirst { it is TvGridCell.CineMixesHeader }
            when {
                cell == null -> if (at >= 0) { cells.removeAt(at); notifyItemRemoved(at) }
                at >= 0 -> { cells[at] = cell; notifyItemChanged(at) }
                else -> {
                    val top = cells.indexOfFirst { it is TvGridCell.VideoRow && (it.id == "top" || it.id.startsWith("genre:")) }
                    val pos = if (top >= 0) top else cells.size
                    cells.add(pos, cell)
                    notifyItemInserted(pos)
                }
            }
        }

        /** Van detrás de las mezclas, o delante de "Mejor calificadas" si aún no han llegado. */
        fun updateHomeCollections(rows: List<TvGridCell>) {
            val old = cells.indexOfFirst { it is TvGridCell.CollectionRow }
            if (old >= 0) {
                val count = cells.count { it is TvGridCell.CollectionRow }
                repeat(count) { cells.removeAt(old) }
                notifyItemRangeRemoved(old, count)
            }
            if (rows.isEmpty()) return
            val top = cells.indexOfFirst { it is TvGridCell.VideoRow && (it.id == "top" || it.id.startsWith("genre:")) }
            val pos = if (top >= 0) top else cells.size
            cells.addAll(pos, rows)
            notifyItemRangeInserted(pos, rows.size)
        }

        fun focusCollection(groupId: String, card: Int) {
            val at = cells.indexOfFirst { it is TvGridCell.CollectionRow && it.group.id == groupId }
            if (at < 0) { catalogGrid.post { focusFirstCell() }; return }
            gridLayoutManager.scrollToPositionWithOffset(at, 0)
            catalogGrid.post {
                val holder = catalogGrid.findViewHolderForAdapterPosition(at) as? CineMixesHolder
                (holder?.cards?.getChildAt(card) ?: holder?.itemView)?.requestFocus() ?: focusFirstCell()
            }
        }

        fun updateMixes(cell: TvGridCell.CineMixesHeader?) {
            val has = cells.firstOrNull() is TvGridCell.CineMixesHeader
            when {
                cell != null && has -> { cells[0] = cell; notifyItemChanged(0) }
                cell != null -> {
                    val atTop = !catalogGrid.canScrollVertically(-1)
                    cells.add(0, cell)
                    notifyItemInserted(0)
                    if (atTop && !TvUi.isInside(activity.currentFocus, catalogGrid)) catalogGrid.scrollToPosition(0)
                }
                has -> { cells.removeAt(0); notifyItemRemoved(0) }
            }
        }

        fun spanSize(position: Int): Int = when (cells.getOrNull(position)) {
            is TvGridCell.VideoCardCell -> gridSpanCount / 7
            is TvGridCell.MusicTrackCell, is TvGridCell.PlaylistCardCell -> gridSpanCount / 6
            else -> gridSpanCount
        }

        fun queueFor(track: MusicTrack): List<MusicTrack> {
            val tracks = cells.mapNotNull { (it as? TvGridCell.MusicTrackCell)?.track }
            val at = tracks.indexOfFirst { it.id == track.id }.coerceAtLeast(0)
            return tracks.subList((at - 10).coerceAtLeast(0), (at + 90).coerceAtMost(tracks.size)).toList()
        }

        override fun getItemCount(): Int = cells.size

        override fun getItemViewType(position: Int): Int = when (cells[position]) {
            is TvGridCell.VideoRow -> 0
            is TvGridCell.CineMixesHeader -> 1
            is TvGridCell.MusicMixesHeader -> 2
            is TvGridCell.VideoCardCell -> 3
            is TvGridCell.MusicTrackCell, is TvGridCell.PlaylistCardCell -> 4
            is TvGridCell.Message -> 5
            is TvGridCell.CollectionRow -> 6
        }

        override fun onCreateViewHolder(parent: ViewGroup, viewType: Int): RecyclerView.ViewHolder = when (viewType) {
            0 -> createVideoRowHolder()
            1, 6 -> createCineMixesHolder()
            2 -> MusicMixesHolder(LinearLayout(activity).apply { clipChildren = false; clipToPadding = false; setPadding(dp(7), dp(4), dp(7), dp(12)); layoutParams = fullWidth() })
            3 -> createCard(2f / 3f, 0)
            4 -> createCard(1f, 0)
            else -> MessageHolder(LinearLayout(activity).apply { orientation = LinearLayout.VERTICAL; setPadding(dp(7), dp(24), dp(7), dp(24)); layoutParams = fullWidth() })
        }

        override fun onBindViewHolder(holder: RecyclerView.ViewHolder, position: Int) {
            when (val cell = cells[position]) {
                is TvGridCell.VideoRow -> bindVideoRow(holder as VideoRowHolder, cell)
                is TvGridCell.CineMixesHeader -> bindCineMixes(holder as CineMixesHolder, cell)
                is TvGridCell.CollectionRow -> bindCollectionRow(holder as CineMixesHolder, cell.group)
                is TvGridCell.MusicMixesHeader -> bindMusicMixes(holder as MusicMixesHolder, cell)
                is TvGridCell.VideoCardCell -> bindVideoCard(holder as CardHolder, cell.video, landscape = false) { openDetail(cell.video) }
                is TvGridCell.MusicTrackCell -> bindMusicTrack(holder as CardHolder, cell.track) { activity.playAudio(cell.track, queueFor(cell.track)) }
                is TvGridCell.PlaylistCardCell -> bindPlaylistCard(holder as CardHolder, cell.playlist)
                is TvGridCell.Message -> bindMessage(holder as MessageHolder, cell)
            }
        }

        override fun onViewRecycled(holder: RecyclerView.ViewHolder) {
            when (holder) {
                is CardHolder -> Glide.with(holder.image).clear(holder.image)
                is VideoRowHolder -> rowStates[holder.rowId] = holder.list.layoutManager?.onSaveInstanceState()
            }
            super.onViewRecycled(holder)
        }
    }

    private fun fullWidth() = RecyclerView.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT)

    private class VideoRowHolder(view: View, val title: TextView, val list: RecyclerView, val adapter: VideoRowAdapter) : RecyclerView.ViewHolder(view) { var rowId = "" }
    private class CineMixesHolder(view: View, val title: TextView, val cards: LinearLayout) : RecyclerView.ViewHolder(view)
    private class MusicMixesHolder(val cards: LinearLayout) : RecyclerView.ViewHolder(cards)
    private class MessageHolder(val box: LinearLayout) : RecyclerView.ViewHolder(box)
    private class CardHolder(
        view: View, val frame: FrameLayout, val image: ImageView, val badge: TextView,
        val progress: ProgressStrip, val title: TextView, val meta: TextView
    ) : RecyclerView.ViewHolder(view)

    private inner class VideoRowAdapter(private val onFocus: ((TvVideo) -> Unit)? = null, private val onClick: (TvVideo) -> Unit) : RecyclerView.Adapter<CardHolder>() {
        private var items: List<TvVideo> = emptyList()
        private var landscape = false

        // Con identificadores estables, al refrescar la fila el foco sigue en el mismo título.
        init { setHasStableIds(true) }

        fun submit(newItems: List<TvVideo>, landscape: Boolean) {
            if (items == newItems && this.landscape == landscape) return
            items = newItems
            this.landscape = landscape
            notifyDataSetChanged()
        }

        override fun getItemCount() = items.size
        override fun getItemId(position: Int) = items[position].path.hashCode().toLong()
        override fun getItemViewType(position: Int) = if (landscape) 1 else 0
        override fun onCreateViewHolder(parent: ViewGroup, viewType: Int) = if (viewType == 1) createCard(16f / 9f, 214) else createCard(2f / 3f, 108)
        override fun onBindViewHolder(holder: CardHolder, position: Int) {
            val video = items[position]
            bindVideoCard(holder, video, landscape, onFocus) { onClick(video) }
        }
        override fun onViewRecycled(holder: CardHolder) { Glide.with(holder.image).clear(holder.image) }
    }

    private fun createVideoRowHolder(): VideoRowHolder {
        val box = LinearLayout(activity).apply {
            orientation = LinearLayout.VERTICAL
            clipChildren = false
            layoutParams = fullWidth()
        }
        val title = TvUi.text(activity, "", 16f, bold = true).apply { setPadding(dp(7), dp(2), dp(7), dp(2)) }
        lateinit var holder: VideoRowHolder
        val rowAdapter = VideoRowAdapter { video -> if (holder.rowId == "continue") playOrOpen(video) else openDetail(video) }
        val list = RecyclerView(activity).apply {
            layoutManager = AlignedRowManager(this@NativeTvHomeController.activity)
            adapter = rowAdapter
            itemAnimator = null
            isFocusable = false
            clipToPadding = false
            clipChildren = false
        }
        box.addView(title)
        box.addView(list)
        holder = VideoRowHolder(box, title, list, rowAdapter)
        return holder
    }

    private fun bindVideoRow(holder: VideoRowHolder, row: TvGridCell.VideoRow) {
        val sameRow = holder.rowId == row.id
        holder.rowId = row.id
        holder.title.text = row.title
        holder.adapter.submit(row.items, row.landscape)
        if (!sameRow) {
            val saved = rowStates[row.id]
            if (saved != null) holder.list.layoutManager?.onRestoreInstanceState(saved) else holder.list.scrollToPosition(0)
        }
    }

    /** widthDp = 0 ocupa la columna de la cuadrícula. */
    private fun createCard(ratio: Float, widthDp: Int): CardHolder {
        val fill = ViewGroup.LayoutParams.MATCH_PARENT
        val root = LinearLayout(activity).apply {
            orientation = LinearLayout.VERTICAL
            isFocusable = true
            isClickable = true
            clipChildren = false
            layoutParams = RecyclerView.LayoutParams(if (widthDp > 0) dp(widthDp) else fill, ViewGroup.LayoutParams.WRAP_CONTENT).apply { setMargins(dp(7), dp(6), dp(7), dp(8)) }
        }
        val frame = AspectFrameLayout(activity, ratio).apply {
            background = TvUi.rounded(TvDesignTokens.BG_CARD, dp(9).toFloat())
            clipToOutline = true
        }
        val image = ImageView(activity).apply { scaleType = if (ratio == 2f / 3f) ImageView.ScaleType.FIT_CENTER else ImageView.ScaleType.CENTER_CROP }
        val badge = TvUi.text(activity, "", 9.5f, bold = true).apply {
            setPadding(dp(6), dp(2), dp(6), dp(2))
            background = TvUi.rounded(Color.parseColor("#CC05070B"), dp(7).toFloat())
        }
        val progress = ProgressStrip(activity)
        frame.addView(image, FrameLayout.LayoutParams(fill, fill))
        frame.addView(badge, FrameLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT, Gravity.TOP or Gravity.END).apply { setMargins(dp(5), dp(5), dp(5), dp(5)) })
        frame.addView(progress, FrameLayout.LayoutParams(fill, dp(4), Gravity.BOTTOM).apply { setMargins(dp(7), 0, dp(7), dp(7)) })
        val title = TvUi.text(activity, "", 12f, bold = true).apply { setPadding(dp(2), dp(6), dp(2), 0) }
        val meta = TvUi.text(activity, "", 10.5f, TvDesignTokens.TEXT_MUTED).apply { setPadding(dp(2), 0, dp(2), 0) }
        root.addView(frame, LinearLayout.LayoutParams(fill, ViewGroup.LayoutParams.WRAP_CONTENT))
        root.addView(title)
        root.addView(meta)
        return CardHolder(root, frame, image, badge, progress, title, meta)
    }

    private fun bindCardFocus(holder: CardHolder, onFocused: () -> Unit) {
        fun style(focused: Boolean) {
            holder.frame.foreground = if (focused) TvUi.rounded(Color.TRANSPARENT, dp(9).toFloat(), dp(3), Color.WHITE) else null
            holder.title.setTextColor(if (focused) Color.WHITE else TvDesignTokens.TEXT_SECONDARY)
        }
        holder.itemView.animate().cancel()
        val now = holder.itemView.isFocused
        holder.itemView.scaleX = if (now) 1.05f else 1f
        holder.itemView.scaleY = if (now) 1.05f else 1f
        style(now)
        holder.itemView.setOnFocusChangeListener { v, focused ->
            v.animate().scaleX(if (focused) 1.05f else 1f).scaleY(if (focused) 1.05f else 1f).setDuration(130).setInterpolator(DecelerateInterpolator()).start()
            style(focused)
            if (focused) onFocused()
        }
    }

    private fun bindVideoCard(holder: CardHolder, video: TvVideo, landscape: Boolean, onFocus: ((TvVideo) -> Unit)? = null, onClick: () -> Unit) {
        holder.title.text = video.title
        val left = (video.durationSeconds - video.progressSeconds) / 60
        holder.meta.text = when {
            landscape && video.durationSeconds > 0 && left > 0 -> "Quedan $left min"
            video.kind == "series" && video.episodeCount > 0 -> if (video.episodeCount == 1) "1 episodio" else "${video.episodeCount} episodios"
            else -> listOfNotNull(video.year?.takeIf { it.isNotBlank() }, video.genres.firstOrNull()?.let { genreLabel(it) }).joinToString(" · ")
        }
        val badge = if (landscape) "" else if (video.kind == "series") "SERIE" else video.voteAverage?.takeIf { it > 0.0 }?.let { String.format(Locale.US, "★ %.1f", it) }.orEmpty()
        holder.badge.text = badge
        holder.badge.visibility = if (badge.isBlank()) View.GONE else View.VISIBLE
        holder.progress.visibility = if (video.progressSeconds > 0 && video.durationSeconds > 0) View.VISIBLE else View.GONE
        if (video.durationSeconds > 0) holder.progress.fraction = (video.progressSeconds.toFloat() / video.durationSeconds).coerceIn(0.03f, 1f)
        bindCardFocus(holder) {
            when {
                onFocus != null -> onFocus(video)
                currentSection != "search" -> showInfo(video)
                else -> updateAmbientBackdrop(video)
            }
        }
        if (landscape) loadBackdrop(video, holder.image, width = 300) else Glide.with(holder.image)
            .load(api.glideModel(posterPath(video)))
            .apply(RequestOptions().override(260, 390).format(DecodeFormat.PREFER_RGB_565).transform(FitCenter(), RoundedCorners(dp(9)))
                .dontAnimate().placeholder(R.drawable.poster_placeholder).error(R.drawable.poster_placeholder))
            .into(holder.image)
        holder.itemView.setOnClickListener { onClick() }
    }

    private fun loadCover(holder: CardHolder, cover: String) {
        if (cover.isBlank()) { Glide.with(holder.image).clear(holder.image); holder.image.setImageResource(R.drawable.poster_placeholder); return }
        Glide.with(holder.image).load(api.glideModel(cover))
            .apply(RequestOptions().override(220, 220).format(DecodeFormat.PREFER_RGB_565)
                .diskCacheStrategy(com.bumptech.glide.load.engine.DiskCacheStrategy.ALL).transform(CenterCrop())
                .dontAnimate().placeholder(R.drawable.poster_placeholder).error(R.drawable.poster_placeholder))
            .into(holder.image)
    }

    private fun bindMusicTrack(holder: CardHolder, track: MusicTrack, onClick: () -> Unit) {
        val cover = when {
            track.cover.isNotBlank() -> track.cover
            track.path.isNotBlank() -> "/api/tv/music/cover/${encodePath(track.path)}"
            else -> ""
        }
        holder.title.text = track.title
        holder.meta.text = track.artist
        holder.badge.visibility = View.GONE
        holder.progress.visibility = View.GONE
        bindCardFocus(holder) {
            if (currentSection != "search") showInfoText(track.title, listOf(track.artist, track.album).filter { it.isNotBlank() }.joinToString("   ·   "))
            if (cover.isNotBlank()) updateAmbientCover(cover)
        }
        loadCover(holder, cover)
        holder.itemView.setOnClickListener { onClick() }
    }

    private fun bindPlaylistCard(holder: CardHolder, playlist: MusicPlaylist) {
        val count = if (playlist.trackCount == 1) "1 canción" else "${playlist.trackCount} canciones"
        holder.title.text = playlist.name
        holder.meta.text = count
        holder.badge.visibility = View.GONE
        holder.progress.visibility = View.GONE
        bindCardFocus(holder) { showInfoText(playlist.name, count) }
        loadCover(holder, playlist.cover.orEmpty())
        holder.itemView.setOnClickListener {
            selectedPlaylistId = playlist.id
            selectedPlaylistName = playlist.name
            navItems["playlists"]?.root?.requestFocus()
            resetAndLoadMusicFirstPage()
        }
    }

    private fun bindMessage(holder: MessageHolder, cell: TvGridCell.Message) {
        holder.box.removeAllViews()
        holder.box.addView(TvUi.text(activity, cell.text, 15f, TvDesignTokens.TEXT_SECONDARY, lines = 3).apply { setPadding(0, 0, 0, dp(14)) })
        if (cell.actionLabel.isNotBlank()) holder.box.addView(pillButton(cell.actionLabel, R.drawable.ic_tv_restart) { cell.action() })
    }

    private fun createCineMixesHolder(): CineMixesHolder {
        val box = LinearLayout(activity).apply { orientation = LinearLayout.VERTICAL; clipChildren = false; layoutParams = fullWidth() }
        val title = TvUi.text(activity, "", 16f, bold = true).apply { setPadding(dp(7), dp(2), dp(7), dp(6)) }
        val cards = LinearLayout(activity).apply { clipChildren = false; clipToPadding = false; setPadding(dp(7), dp(4), dp(7), dp(12)) }
        box.addView(title)
        box.addView(HorizontalScrollView(activity).apply { isHorizontalScrollBarEnabled = false; clipChildren = false; isFocusable = false; addView(cards) })
        return CineMixesHolder(box, title, cards)
    }

    /** Tarjeta apaisada con foco propio, para mezclas y colecciones. */
    private fun mixCard(first: Boolean, last: Boolean, onFocus: () -> Unit = {}, onClick: () -> Unit) = FrameLayout(activity).apply {
        isFocusable = true
        isClickable = true
        background = TvUi.rounded(TvDesignTokens.BG_CARD, dp(9).toFloat())
        clipToOutline = true
        setOnFocusChangeListener { v, focused ->
            foreground = if (focused) TvUi.rounded(Color.TRANSPARENT, dp(9).toFloat(), dp(3), Color.WHITE) else null
            v.animate().scaleX(if (focused) 1.05f else 1f).scaleY(if (focused) 1.05f else 1f).setDuration(130).start()
            if (focused) onFocus()
        }
        setOnKeyListener { _, code, event ->
            // Los extremos retienen el foco, igual que en las demás filas.
            event.action == KeyEvent.ACTION_DOWN && ((code == KeyEvent.KEYCODE_DPAD_LEFT && first) || (code == KeyEvent.KEYCODE_DPAD_RIGHT && last))
        }
        setOnClickListener { onClick() }
    }

    private fun bindCollectionRow(holder: CineMixesHolder, group: TvCollectionGroup) {
        holder.title.text = group.title
        holder.cards.removeAllViews()
        (holder.cards.parent as? HorizontalScrollView)?.scrollTo(0, 0)
        val fill = ViewGroup.LayoutParams.MATCH_PARENT
        val cards = group.items.take(20)
        cards.forEachIndexed { index, item ->
            val isCountry = item.kind == "country"
            val card = mixCard(index == 0, index == cards.lastIndex, onFocus = { showCollectionInfo(item) }) { openCollection(group, index) }
            val art = when {
                isCountry -> item.flag?.let { api.glideModel(it) }
                item.backdrop?.startsWith("/") == true -> "https://image.tmdb.org/t/p/w300${item.backdrop}"
                item.backdrop?.startsWith("http") == true -> item.backdrop
                item.poster != null -> api.glideModel("/api/tv/poster/${encodePath(item.poster)}")
                else -> null
            }
            if (art != null) {
                val img = ImageView(activity).apply { scaleType = ImageView.ScaleType.CENTER_CROP; alpha = if (isCountry) 1f else 0.75f }
                card.addView(img, FrameLayout.LayoutParams(fill, fill))
                Glide.with(img).load(art).apply(RequestOptions().override(300, 169).centerCrop().format(DecodeFormat.PREFER_RGB_565)).into(img)
            }
            card.addView(LinearLayout(activity).apply {
                orientation = LinearLayout.VERTICAL
                gravity = Gravity.BOTTOM
                setPadding(dp(10), dp(8), dp(10), dp(8))
                background = GradientDrawable(GradientDrawable.Orientation.TOP_BOTTOM, 
                    // Sobre una bandera clara el texto necesita más fondo que sobre una foto.
                    if (isCountry) intArrayOf(Color.TRANSPARENT, Color.parseColor("#8005070B"), Color.parseColor("#FF05070B"))
                    else intArrayOf(Color.TRANSPARENT, Color.parseColor("#3305070B"), Color.parseColor("#F205070B")))
                addView(TvUi.text(activity, item.title, if (isCountry) 12.5f else 14f, bold = true, lines = 2))
                addView(TvUi.text(activity, if (item.count == 1) "1 título" else "${item.count} títulos", 11f, TvDesignTokens.TEXT_SECONDARY))
            }, FrameLayout.LayoutParams(fill, fill))
            holder.cards.addView(card, LinearLayout.LayoutParams(dp(if (isCountry) 138 else 190), dp(if (isCountry) 92 else 107)).apply { rightMargin = dp(14) })
        }
    }

    private fun bindCineMixes(holder: CineMixesHolder, cell: TvGridCell.CineMixesHeader) {
        holder.title.text = if (cell.genreLabel.isNotBlank()) "Dentro de ${cell.genreLabel}" else "Cine Mixes"
        holder.cards.removeAllViews()
        cell.mixes.forEachIndexed { index, mix ->
            val card = mixCard(index == 0, index == cell.mixes.lastIndex) { openCineMix(mix) }
            mix.items.firstOrNull { !it.poster.isNullOrBlank() }?.let { first ->
                val img = ImageView(activity).apply { scaleType = ImageView.ScaleType.CENTER_CROP; alpha = 0.6f }
                card.addView(img, FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT))
                Glide.with(img).load(api.glideModel(posterPath(first))).apply(RequestOptions().override(320, 180).centerCrop().format(DecodeFormat.PREFER_RGB_565)).into(img)
            }
            card.addView(LinearLayout(activity).apply {
                orientation = LinearLayout.VERTICAL
                gravity = Gravity.BOTTOM
                setPadding(dp(12), dp(10), dp(12), dp(10))
                background = GradientDrawable(GradientDrawable.Orientation.TOP_BOTTOM, intArrayOf(Color.parseColor("#1A05070B"), Color.parseColor("#F205070B")))
                addView(TvUi.text(activity, mix.title, 14f, bold = true, lines = 2))
                addView(TvUi.text(activity, "${mix.count} títulos", 11f, TvDesignTokens.ACCENT_EMERALD))
            }, FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT))
            holder.cards.addView(card, LinearLayout.LayoutParams(dp(190), dp(107)).apply { rightMargin = dp(14) })
        }
    }

    private fun bindMusicMixes(holder: MusicMixesHolder, cell: TvGridCell.MusicMixesHeader) {
        holder.cards.removeAllViews()
        cell.mixes.forEachIndexed { index, mix ->
            val icon = ImageView(activity).apply { setImageResource(mix.iconRes); setColorFilter(Color.WHITE, PorterDuff.Mode.SRC_IN) }
            val card = LinearLayout(activity).apply {
                gravity = Gravity.CENTER_VERTICAL
                isFocusable = true
                isClickable = true
                setPadding(dp(16), 0, dp(16), 0)
                fun style(focused: Boolean) {
                    background = GradientDrawable(GradientDrawable.Orientation.LEFT_RIGHT, intArrayOf(mix.gradientStart, Color.parseColor("#CC0A0F16"))).apply {
                        cornerRadius = dp(12).toFloat()
                        if (focused) setStroke(dp(3), Color.WHITE)
                    }
                }
                style(false)
                setOnFocusChangeListener { v, focused ->
                    style(focused)
                    v.animate().scaleX(if (focused) 1.03f else 1f).scaleY(if (focused) 1.03f else 1f).setDuration(130).start()
                }
                setOnClickListener { playMusicMix(mix.id) }
                addView(icon, LinearLayout.LayoutParams(dp(24), dp(24)).apply { rightMargin = dp(12) })
                addView(LinearLayout(activity).apply {
                    orientation = LinearLayout.VERTICAL
                    addView(TvUi.text(activity, mix.title, 15f, bold = true))
                    addView(TvUi.text(activity, mix.subtitle, 11.5f, TvDesignTokens.TEXT_SECONDARY))
                })
            }
            holder.cards.addView(card, LinearLayout.LayoutParams(0, dp(66), 1f).apply { if (index < cell.mixes.lastIndex) rightMargin = dp(12) })
        }
    }

    // =========================================================================
    // AUXILIARES
    // =========================================================================
    private fun dp(value: Int): Int = (value * density).toInt()

    private fun pillDrawable(accent: Int, active: Boolean, focused: Boolean): GradientDrawable {
        return GradientDrawable().apply {
            cornerRadius = dp(8).toFloat()
            when {
                focused -> {
                    setColor(Color.WHITE)
                    setStroke(dp(2), Color.WHITE)
                }
                active -> {
                    setColor(Color.parseColor("#2610B981"))
                    setStroke(dp(1), Color.parseColor("#10B981"))
                }
                else -> {
                    setColor(Color.parseColor("#14FFFFFF"))
                    setStroke(dp(1), Color.parseColor("#22FFFFFF"))
                }
            }
        }
    }

    private fun keyDrawable(focused: Boolean): GradientDrawable {
        return GradientDrawable().apply {
            cornerRadius = dp(8).toFloat()
            if (focused) {
                setColor(Color.WHITE)
            } else {
                setColor(Color.parseColor("#1AFFFFFF"))
            }
        }
    }

    private fun encodePath(path: String): String = path.trim('/').split('/').joinToString("/") {
        URLEncoder.encode(it, "UTF-8").replace("+", "%20")
    }

    private companion object {
        val DIACRITICS = Regex("\\p{InCombiningDiacriticalMarks}+")
        val SPACES = Regex("\\s+")
    }
}
