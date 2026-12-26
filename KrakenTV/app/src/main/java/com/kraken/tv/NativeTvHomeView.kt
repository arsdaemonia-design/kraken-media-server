package com.kraken.tv

import android.animation.ValueAnimator
import android.app.AlertDialog
import android.app.Dialog
import android.graphics.Color
import android.graphics.PorterDuff
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.graphics.drawable.LayerDrawable
import android.os.Handler
import android.os.Looper
import android.text.InputType
import android.text.TextUtils
import android.view.Gravity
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
import java.util.concurrent.ExecutorService
import java.util.concurrent.atomic.AtomicInteger

sealed class TvGridCell {
    data class VideoHeroHeader(
        val featured: TvVideo?,
        val totalMatches: Int,
        val sectionTitle: String,
        val subtitle: String
    ) : TvGridCell()

    data class ContinueWatchingStrip(
        val items: List<TvVideo>
    ) : TvGridCell()

    data class MusicMixesHeader(
        val mixes: List<MusicMixCard>,
        val totalTracks: Int,
        val activeFilterLabel: String
    ) : TvGridCell()

    data class CineMixesHeader(
        val mixes: List<TvCineMix>,
        val activeMixId: String,
        val genreLabel: String
    ) : TvGridCell()

    data class SectionTitleSpan(
        val title: String,
        val countLabel: String,
        val accentColor: Int
    ) : TvGridCell()

    data class VideoCardCell(
        val video: TvVideo,
        val accentColor: Int
    ) : TvGridCell()

    data class MusicTrackCell(
        val track: MusicTrack,
        val accentColor: Int
    ) : TvGridCell()

    data class PlaylistCardCell(
        val playlist: MusicPlaylist
    ) : TvGridCell()
}

data class MusicMixCard(
    val id: String,
    val title: String,
    val subtitle: String,
    val emoji: String,
    val gradientStart: Int,
    val gradientEnd: Int,
    val accentColor: Int
)

class NativeTvHomeController(
    private val activity: MainActivity,
    private val container: FrameLayout,
    private val executor: ExecutorService
) {
    private val api = KrakenApi(activity)
    private val density = activity.resources.displayMetrics.density
    private val mainHandler = Handler(Looper.getMainLooper())

    // Secciones del menú lateral único (sin duplicar arriba):
    // "search", "home", "movies", "series", "discover", "music", "ost", "playlists"
    private var currentSection = "home"
    private var sidebarExpanded = false

    // Estado de Catálogo de Video
    private var allVideos: List<TvVideo> = emptyList()
    private var continueWatchingList: List<TvVideo> = emptyList()
    private var availableVideoGenres: List<String> = emptyList()
    private var availableVideoCountries: List<String> = emptyList()
    private var adultUnlocked: Boolean = false
    private var quickKidMode: Boolean = false
    private var watchlistKeys: MutableSet<String> = mutableSetOf()

    private var selectedVideoGenre: String = ""     // "" = Todos los géneros
    private var selectedVideoCountry: String = ""   // "" = Todos los países
    private var selectedVideoKind: String = ""      // "" = Todos, "movie", "series"
    private var selectedVideoSort: String = "recent" // "recent", "title", "year", "shuffle", "marathon", "rating"
    private var selectedVideoOnlyCollections: Boolean = false
    private var cineMixes: List<TvCineMix> = emptyList()
    private var selectedCineMix: TvCineMix? = null

    // Estado de Catálogo de Música (Paginado infinito para soportar 14,000+ pistas)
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

    // Estado de Búsqueda en Vivo estilo Netflix (Separada: "video" vs "music")
    private var searchTarget: String = "video" // "video" o "music"
    private var searchQuery: String = ""
    private val searchRequestGen = AtomicInteger(0)
    private var searchRunnable: Runnable? = null

    // Vistas principales
    private var ambientBackdropView: ImageView? = null
    private var ambientRunnable: Runnable? = null
    private var lastAmbientKey: String = ""
    private lateinit var sidebarContainer: LinearLayout
    private val sidebarItemViews = mutableMapOf<String, SidebarItemHolder>()
    private lateinit var filterScrollContainer: HorizontalScrollView
    private lateinit var filterBarContainer: LinearLayout
    private lateinit var statusBanner: TextView
    private lateinit var catalogGrid: RecyclerView
    private lateinit var gridAdapter: CatalogGridAdapter
    private lateinit var gridLayoutManager: GridLayoutManager

    // Panel de Búsqueda estilo Netflix
    private lateinit var searchRootLayout: LinearLayout
    private lateinit var searchDisplayBox: TextView
    private lateinit var searchModeVideoBtn: TextView
    private lateinit var searchModeMusicBtn: TextView
    private lateinit var searchStatusLabel: TextView
    private lateinit var searchResultsGrid: RecyclerView
    private lateinit var searchResultsAdapter: CatalogGridAdapter
    private var firstKeyboardKey: View? = null

    private val gridSpanCount = 5
    private val searchSpanCount = 4

    private data class SidebarItemHolder(
        val key: String,
        val root: LinearLayout,
        val indicator: View,
        val iconView: ImageView,
        val labelView: TextView,
        val accentColor: Int
    )

    fun mount() {
        container.removeAllViews()

        // Usamos FrameLayout raíz para que el menú lateral se despliegue en overlay (encima)
        // sin empujar ni deformar el teclado o la cuadrícula al abrirse/cerrarse.
        val root = FrameLayout(activity).apply {
            setBackgroundColor(Color.parseColor("#05070B"))
            layoutParams = FrameLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.MATCH_PARENT
            )
        }

        // Ambient Backdrop vivo estilo Moonfin en toda la pantalla
        val ambientBg = ImageView(activity).apply {
            scaleType = ImageView.ScaleType.CENTER_CROP
            alpha = 0.34f
            layoutParams = FrameLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.MATCH_PARENT
            )
        }
        ambientBackdropView = ambientBg
        val ambientScrim = View(activity).apply {
            background = GradientDrawable(
                GradientDrawable.Orientation.TOP_BOTTOM,
                intArrayOf(
                    Color.parseColor("#C805070B"),
                    Color.parseColor("#E6061317"),
                    Color.parseColor("#FA05070B")
                )
            )
            layoutParams = FrameLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.MATCH_PARENT
            )
        }
        root.addView(ambientBg)
        root.addView(ambientScrim)

        // Área Principal Derecha con margen izquierdo fijo de 68dp (ancho del sidebar colapsado)
        val rightArea = FrameLayout(activity).apply {
            layoutParams = FrameLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.MATCH_PARENT
            ).apply {
                leftMargin = dp(68)
            }
        }

        // Vista de Catálogo Normal (Barra de filtros sobria + Cuadrícula Vertical Infinita)
        val catalogWrapper = LinearLayout(activity).apply {
            orientation = LinearLayout.VERTICAL
            layoutParams = FrameLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.MATCH_PARENT
            )
        }

        filterScrollContainer = HorizontalScrollView(activity).apply {
            isHorizontalScrollBarEnabled = false
            setBackgroundColor(Color.parseColor("#B8060D12"))
            setPadding(dp(22), dp(10), dp(22), dp(10))
        }
        filterBarContainer = LinearLayout(activity).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
        }
        filterScrollContainer.addView(filterBarContainer)
        catalogWrapper.addView(filterScrollContainer)

        statusBanner = TextView(activity).apply {
            text = "Cargando biblioteca Kraken…"
            textSize = 13f
            setTextColor(Color.parseColor("#9CA3AF"))
            setPadding(dp(24), dp(6), dp(24), dp(4))
        }
        catalogWrapper.addView(statusBanner)

        gridLayoutManager = GridLayoutManager(activity, gridSpanCount).apply {
            isItemPrefetchEnabled = true
            initialPrefetchItemCount = 5
            spanSizeLookup = object : GridLayoutManager.SpanSizeLookup() {
                override fun getSpanSize(position: Int): Int {
                    return if (gridAdapter.isFullWidthSpan(position)) gridSpanCount else 1
                }
            }
        }

        catalogGrid = RecyclerView(activity).apply {
            layoutManager = gridLayoutManager
            setItemViewCacheSize(8)
            clipToPadding = false
            setPadding(dp(20), dp(6), dp(24), dp(60))
            itemAnimator = null
            isFocusable = true
            isFocusableInTouchMode = true
            addOnScrollListener(object : RecyclerView.OnScrollListener() {
                override fun onScrollStateChanged(recyclerView: RecyclerView, newState: Int) {
                    super.onScrollStateChanged(recyclerView, newState)
                    // Pausar peticiones de carátulas en vivo mientras el usuario hace scroll rápido con el D-Pad
                    runCatching {
                        if (newState == RecyclerView.SCROLL_STATE_SETTLING) {
                            Glide.with(activity).pauseRequests()
                        } else {
                            Glide.with(activity).resumeRequests()
                        }
                    }
                }

                override fun onScrolled(recyclerView: RecyclerView, dx: Int, dy: Int) {
                    super.onScrolled(recyclerView, dx, dy)
                    if (dy > 0 && currentSection in listOf("music", "ost", "playlists")) {
                        val totalItems = gridLayoutManager.itemCount
                        val lastVisible = gridLayoutManager.findLastVisibleItemPosition()
                        if (!isMusicPageLoading && musicNextOffset != null && lastVisible >= totalItems - 10) {
                            loadNextMusicPage()
                        }
                    }
                }
            })
        }
        gridAdapter = CatalogGridAdapter(isSearchGrid = false)
        catalogGrid.adapter = gridAdapter
        catalogWrapper.addView(catalogGrid, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, 0, 1f))

        // Vista de Búsqueda en Vivo estilo Netflix (Oculta hasta elegir 🔍 Buscar)
        searchRootLayout = buildNetflixSearchPanel()
        searchRootLayout.visibility = View.GONE

        rightArea.addView(catalogWrapper)
        rightArea.addView(searchRootLayout)

        // Menú Lateral Izquierdo Desplegable en Overlay (Con elevación superior)
        sidebarContainer = buildCollapsibleSidebar()
        sidebarContainer.elevation = dp(20).toFloat()

        root.addView(rightArea)
        root.addView(sidebarContainer)

        container.addView(root)

        setSidebarExpanded(false)
        updateSidebarSelection()
        rebuildFilterBar()
        loadInitialVideoCatalog()
    }

    fun handleBackPress(): Boolean {
        val currentFocused = activity.currentFocus
        if (selectedCineMix != null && (currentFocused == null || !isViewInsideSidebar(currentFocused))) {
            selectedCineMix = null
            rebuildFilterBar()
            renderVideoGrid()
            return true
        }
        if (currentFocused != null && !isViewInsideSidebar(currentFocused)) {
            if (currentSection != "search") {
                catalogGrid.scrollToPosition(0)
            }
            sidebarItemViews[currentSection]?.root?.requestFocus()
            return true
        }
        return false
    }

    private fun updateAmbientBackdrop(video: TvVideo?) {
        val targetView = ambientBackdropView ?: return
        ambientRunnable?.let { mainHandler.removeCallbacks(it) }
        val r = Runnable {
            if (video == null) {
                lastAmbientKey = ""
                targetView.setImageDrawable(null)
                return@Runnable
            }
            val key = "${video.path}|${video.backdrop.orEmpty()}|${video.poster.orEmpty()}"
            if (key == lastAmbientKey) return@Runnable
            lastAmbientKey = key
            val bd = video.backdrop?.trim().orEmpty()
            val req = when {
                bd.startsWith("http://") || bd.startsWith("https://") -> Glide.with(targetView).load(bd)
                bd.startsWith("/") -> Glide.with(targetView).load("https://image.tmdb.org/t/p/w1280$bd")
                else -> {
                    val fallback = video.poster?.let { "/api/tv/poster/${encodePath(it)}?hd=1" }
                        ?: "/api/tv/poster/${encodePath(video.path)}?hd=1"
                    Glide.with(targetView).load(api.glideModel(fallback))
                }
            }
            req.apply(RequestOptions().centerCrop().format(DecodeFormat.PREFER_RGB_565))
                .transition(DrawableTransitionOptions.withCrossFade(350))
                .into(targetView)
        }
        ambientRunnable = r
        mainHandler.postDelayed(r, 180L)
    }

    private fun isViewInsideSidebar(view: View): Boolean {
        var current: View? = view
        while (current != null) {
            if (current === sidebarContainer) return true
            current = current.parent as? View
        }
        return false
    }

    fun refreshContinueWatching() {
        if (currentSection in listOf("home", "movies", "series", "watchlist", "discover")) {
            executor.execute {
                val cw = runCatching { api.continueWatching(kidMode = quickKidMode) }.getOrDefault(emptyList())
                continueWatchingList = cw
                activity.runOnUiThread {
                    if (allVideos.isNotEmpty() && currentSection != "search") {
                        renderVideoGrid()
                    }
                }
            }
        }
    }

    private fun watchlistKeyFor(video: TvVideo): String {
        val norm = video.path.replace('\\', '/').trim().trimEnd('/')
        if (video.kind.equals("series", ignoreCase = true)) {
            val parts = norm.split('/').filter { it.isNotBlank() }
            if (parts.size >= 3) return parts.take(3).joinToString("/")
        }
        return norm
    }

    private fun isInWatchlist(video: TvVideo): Boolean {
        val norm = video.path.replace('\\', '/').trim().trimEnd('/')
        val key = watchlistKeyFor(video)
        return watchlistKeys.contains(key) || watchlistKeys.contains(norm)
    }

    private fun toggleQuickKidMode() {
        quickKidMode = !quickKidMode
        sidebarItemViews["kids"]?.labelView?.text = if (quickKidMode) "Niños: ON" else "Niños: OFF"
        updateSidebarSelection()
        Toast.makeText(
            activity,
            if (quickKidMode) "Modo Niños activado (solo contenido apto)" else "Modo Niños desactivado",
            Toast.LENGTH_SHORT
        ).show()
        loadInitialVideoCatalog()
    }

    // Normalizador sin acentos/diacríticos para búsqueda flexible ("fantasia" == "Fantasía")
    private fun normText(input: String?): String {
        if (input.isNullOrBlank()) return ""
        val nfd = Normalizer.normalize(input, Normalizer.Form.NFD)
        return nfd.replace(Regex("\\p{InCombiningDiacriticalMarks}+"), "")
            .lowercase(Locale.ROOT)
            .trim()
    }

    // =========================================================================
    // MENÚ LATERAL DESPLEGABLE ESTILO NETFLIX / PLEX (EN OVERLAY)
    // =========================================================================
    private fun buildCollapsibleSidebar(): LinearLayout {
        val sidebarBg = LayerDrawable(
            arrayOf(
                GradientDrawable(
                    GradientDrawable.Orientation.LEFT_RIGHT,
                    intArrayOf(Color.parseColor("#FA050B0E"), Color.parseColor("#EB07171B"))
                ),
                GradientDrawable().apply {
                    setColor(Color.TRANSPARENT)
                    setStroke(dp(1), Color.parseColor("#4010B981"))
                }
            )
        ).apply {
            setLayerInset(1, -dp(2), -dp(2), 0, -dp(2))
        }
        val sidebar = LinearLayout(activity).apply {
            orientation = LinearLayout.VERTICAL
            background = sidebarBg
            setPadding(dp(10), dp(18), dp(10), dp(16))
            layoutParams = FrameLayout.LayoutParams(
                dp(68),
                ViewGroup.LayoutParams.MATCH_PARENT,
                Gravity.START
            )
        }

        val brandRow = LinearLayout(activity).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
            setPadding(dp(8), dp(2), dp(8), dp(18))
        }
        val brandLogo = ImageView(activity).apply {
            setImageResource(R.drawable.ic_kraken_icon)
            scaleType = ImageView.ScaleType.FIT_CENTER
            layoutParams = LinearLayout.LayoutParams(dp(34), dp(34))
        }
        val brandText = TextView(activity).apply {
            text = "KRAKEN"
            textSize = 15f
            letterSpacing = 0.16f
            setTextColor(Color.WHITE)
            setTypeface(typeface, Typeface.BOLD)
            setPadding(dp(10), 0, 0, 0)
            visibility = View.GONE
        }
        brandRow.addView(brandLogo)
        brandRow.addView(brandText)
        sidebar.addView(brandRow)
        sidebar.tag = brandText

        val navScroll = ScrollView(activity).apply {
            isVerticalScrollBarEnabled = false
            layoutParams = LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, 0, 1f)
        }
        val navList = LinearLayout(activity).apply {
            orientation = LinearLayout.VERTICAL
        }

        fun addSidebarItem(key: String, iconRes: Int, label: String, colorHex: String, onSelect: () -> Unit) {
            val accent = Color.parseColor(colorHex)
            val itemRoot = LinearLayout(activity).apply {
                id = View.generateViewId()
                orientation = LinearLayout.HORIZONTAL
                gravity = Gravity.CENTER_VERTICAL
                isFocusable = true
                isFocusableInTouchMode = true
                setPadding(dp(8), dp(10), dp(10), dp(10))
                layoutParams = LinearLayout.LayoutParams(
                    ViewGroup.LayoutParams.MATCH_PARENT,
                    ViewGroup.LayoutParams.WRAP_CONTENT
                ).apply {
                    bottomMargin = dp(4)
                }
            }

            val indicator = View(activity).apply {
                layoutParams = LinearLayout.LayoutParams(dp(3), dp(18)).apply {
                    rightMargin = dp(9)
                }
                background = GradientDrawable().apply {
                    setColor(accent)
                    cornerRadius = dp(2).toFloat()
                }
                visibility = View.INVISIBLE
            }

            val iconView = ImageView(activity).apply {
                setImageResource(iconRes)
                scaleType = ImageView.ScaleType.FIT_CENTER
                layoutParams = LinearLayout.LayoutParams(dp(20), dp(20))
            }

            val labelView = TextView(activity).apply {
                text = label
                textSize = 13.5f
                setTextColor(Color.parseColor("#CBD5E1"))
                setTypeface(typeface, Typeface.BOLD)
                maxLines = 1
                ellipsize = TextUtils.TruncateAt.END
                setPadding(dp(14), 0, dp(4), 0)
                visibility = View.GONE
            }

            itemRoot.addView(indicator)
            itemRoot.addView(iconView)
            itemRoot.addView(labelView)

            itemRoot.setOnFocusChangeListener { _, focused ->
                if (focused) {
                    setSidebarExpanded(true)
                } else {
                    mainHandler.postDelayed({
                        val focusNow = activity.currentFocus
                        if (focusNow == null || !isViewInsideSidebar(focusNow)) {
                            setSidebarExpanded(false)
                        }
                    }, 60)
                }
                styleSidebarItem(key, focused)
            }

            itemRoot.setOnClickListener {
                onSelect()
            }

            sidebarItemViews[key] = SidebarItemHolder(key, itemRoot, indicator, iconView, labelView, accent)
            navList.addView(itemRoot)
        }

        addSidebarItem("search", R.drawable.ic_tv_search, "Buscar", "#10B981") { switchSection("search") }
        addSidebarItem("home", R.drawable.ic_tv_home, "Inicio", "#10B981") { switchSection("home") }
        addSidebarItem("movies", R.drawable.ic_tv_movies, "Películas", "#10B981") { switchSection("movies") }
        addSidebarItem("series", R.drawable.ic_tv_series, "Series", "#0EA5E9") { switchSection("series") }
        addSidebarItem("watchlist", R.drawable.ic_tv_playlists, "Por ver", "#F59E0B") { switchSection("watchlist") }
        addSidebarItem("discover", R.drawable.ic_tv_sparkles, "Descubre / Maratón", "#8B5CF6") { switchSection("discover") }
        addSidebarItem("kids", R.drawable.ic_tv_sparkles, "Niños: OFF", "#F59E0B") { toggleQuickKidMode() }
        addSidebarItem("music", R.drawable.ic_tv_music, "Mi Música", "#0EA5E9") { switchSection("music") }
        addSidebarItem("ost", R.drawable.ic_tv_music, "OST Nerd", "#8B5CF6") { switchSection("ost") }
        addSidebarItem("playlists", R.drawable.ic_tv_playlists, "Playlists", "#F59E0B") { switchSection("playlists") }
        addSidebarItem("pin", R.drawable.ic_tv_lock, "Bóveda +18", "#EC4899") { showMasterPinDialog() }
        addSidebarItem("account", R.drawable.ic_tv_user, "Cuenta / Salir", "#94A3B8") { showAccountDialog() }

        navScroll.addView(navList)
        sidebar.addView(navScroll)
        return sidebar
    }

    private fun setSidebarExpanded(expanded: Boolean) {
        if (sidebarExpanded == expanded && sidebarContainer.layoutParams.width > 0) return
        sidebarExpanded = expanded
        val startW = sidebarContainer.layoutParams.width.takeIf { it > 0 } ?: dp(68)
        val targetW = if (expanded) dp(228) else dp(68)
        (sidebarContainer.tag as? View)?.visibility = if (expanded) View.VISIBLE else View.GONE
        sidebarItemViews.values.forEach { holder ->
            holder.labelView.visibility = if (expanded) View.VISIBLE else View.GONE
        }
        ValueAnimator.ofInt(startW, targetW).apply {
            duration = 150L
            interpolator = DecelerateInterpolator()
            addUpdateListener { anim ->
                val lp = sidebarContainer.layoutParams
                lp.width = anim.animatedValue as Int
                sidebarContainer.layoutParams = lp
            }
            start()
        }
    }

    private fun styleSidebarItem(key: String, focused: Boolean) {
        val holder = sidebarItemViews[key] ?: return
        val isActive = (key == currentSection) || (key == "kids" && quickKidMode)
        holder.indicator.visibility = if (isActive || focused) View.VISIBLE else View.INVISIBLE
        holder.root.background = GradientDrawable().apply {
            cornerRadius = dp(10).toFloat()
            when {
                focused -> {
                    setColor(Color.parseColor("#FFFFFF"))
                }
                isActive -> {
                    setColor(Color.argb(38, Color.red(holder.accentColor), Color.green(holder.accentColor), Color.blue(holder.accentColor)))
                }
                else -> {
                    setColor(Color.TRANSPARENT)
                }
            }
        }
        val iconColor = when {
            focused -> Color.parseColor("#05070B")
            isActive -> holder.accentColor
            else -> Color.parseColor("#94A3B8")
        }
        val textColor = when {
            focused -> Color.parseColor("#05070B")
            isActive -> Color.WHITE
            else -> Color.parseColor("#CBD5E1")
        }
        holder.iconView.setColorFilter(iconColor, PorterDuff.Mode.SRC_IN)
        holder.labelView.setTextColor(textColor)
    }

    private fun updateSidebarSelection() {
        sidebarItemViews.keys.forEach { key ->
            val focused = sidebarItemViews[key]?.root?.isFocused == true
            styleSidebarItem(key, focused)
        }
    }

    private fun switchSection(section: String) {
        currentSection = section
        updateSidebarSelection()

        if (section == "search") {
            searchRootLayout.visibility = View.VISIBLE
            updateSearchModeButtons()
            triggerLiveSearch(immediate = true)
            firstKeyboardKey?.requestFocus()
            return
        }

        searchRootLayout.visibility = View.GONE

        when (section) {
            "home" -> {
                selectedVideoKind = ""
                selectedVideoSort = "title"
                selectedCineMix = null
                rebuildFilterBar()
                if (allVideos.isEmpty()) loadInitialVideoCatalog() else renderVideoGrid()
            }
            "movies" -> {
                selectedVideoKind = "movie"
                selectedVideoSort = "title"
                selectedCineMix = null
                rebuildFilterBar()
                if (allVideos.isEmpty()) loadInitialVideoCatalog() else renderVideoGrid()
            }
            "series" -> {
                selectedVideoKind = "series"
                selectedVideoSort = "title"
                selectedCineMix = null
                rebuildFilterBar()
                if (allVideos.isEmpty()) loadInitialVideoCatalog() else renderVideoGrid()
            }
            "watchlist" -> {
                selectedVideoKind = ""
                selectedVideoGenre = ""
                selectedVideoCountry = ""
                selectedVideoOnlyCollections = false
                selectedCineMix = null
                selectedVideoSort = "recent"
                rebuildFilterBar()
                if (allVideos.isEmpty()) loadInitialVideoCatalog() else renderVideoGrid()
            }
            "discover" -> {
                selectedVideoKind = ""
                selectedVideoSort = "shuffle"
                rebuildFilterBar()
                if (allVideos.isEmpty()) loadInitialVideoCatalog() else renderVideoGrid()
            }
            "music" -> {
                selectedPlaylistId = ""
                selectedPlaylistName = ""
                selectedMusicCategory = ""
                rebuildFilterBar()
                resetAndLoadMusicFirstPage()
            }
            "ost" -> {
                selectedPlaylistId = ""
                selectedPlaylistName = ""
                selectedMusicCategory = ""
                rebuildFilterBar()
                resetAndLoadMusicFirstPage()
            }
            "playlists" -> {
                selectedPlaylistId = ""
                selectedPlaylistName = ""
                rebuildFilterBar()
                if (availablePlaylists.isEmpty()) {
                    resetAndLoadMusicFirstPage()
                } else {
                    renderPlaylistsGrid()
                }
            }
        }
    }

    // =========================================================================
    // BARRA DE FILTROS CONTEXTUALES (GÉNEROS Y ORDEN — SIN DUPLICAR EL SIDEBAR)
    // =========================================================================
    private fun rebuildFilterBar() {
        filterBarContainer.removeAllViews()

        if (currentSection == "playlists") {
            filterScrollContainer.visibility = View.GONE
            return
        }
        filterScrollContainer.visibility = View.VISIBLE

        fun addFilterChip(label: String, colorHex: String, isActive: Boolean, iconRes: Int? = null, onClick: () -> Unit) {
            val accent = Color.parseColor(colorHex)
            val chip = LinearLayout(activity).apply {
                orientation = LinearLayout.HORIZONTAL
                gravity = Gravity.CENTER_VERTICAL
                isFocusable = true
                isFocusableInTouchMode = true
                setPadding(dp(12), dp(7), dp(14), dp(7))
                background = pillDrawable(accent, active = isActive, focused = false)
                layoutParams = LinearLayout.LayoutParams(
                    ViewGroup.LayoutParams.WRAP_CONTENT,
                    ViewGroup.LayoutParams.WRAP_CONTENT
                ).apply {
                    rightMargin = dp(8)
                }
            }
            var iconView: ImageView? = null
            if (iconRes != null) {
                iconView = ImageView(activity).apply {
                    setImageResource(iconRes)
                    setColorFilter(if (isActive) accent else Color.parseColor("#CBD5E1"), PorterDuff.Mode.SRC_IN)
                    layoutParams = LinearLayout.LayoutParams(dp(14), dp(14)).apply { rightMargin = dp(6) }
                }
                chip.addView(iconView)
            }
            val textView = TextView(activity).apply {
                text = label
                textSize = 12.5f
                setTextColor(if (isActive) Color.WHITE else Color.parseColor("#CBD5E1"))
                setTypeface(typeface, Typeface.BOLD)
            }
            chip.addView(textView)
            chip.setOnFocusChangeListener { v, focused ->
                v.animate().scaleX(if (focused) 1.05f else 1.0f).scaleY(if (focused) 1.05f else 1.0f).setDuration(120).start()
                v.background = pillDrawable(accent, active = isActive, focused = focused)
                textView.setTextColor(if (focused) Color.parseColor("#05070B") else if (isActive) Color.WHITE else Color.parseColor("#CBD5E1"))
                iconView?.setColorFilter(if (focused) Color.parseColor("#05070B") else if (isActive) accent else Color.parseColor("#CBD5E1"), PorterDuff.Mode.SRC_IN)
            }
            chip.setOnClickListener { onClick() }
            filterBarContainer.addView(chip)
        }

        if (currentSection in listOf("home", "movies", "series", "discover")) {
            selectedCineMix?.let { active ->
                addFilterChip("✕ Mix: ${active.title}", "#10B981", true) {
                    selectedCineMix = null
                    rebuildFilterBar()
                    renderVideoGrid()
                }
            }
            addFilterChip("Sinapsis", "#8B5CF6", false, R.drawable.ic_tv_sparkles) {
                showKrakenSynapseWizard()
            }
            val sortLabel = when (selectedVideoSort) {
                "title" -> "Ordenar: A-Z ▾"
                "year" -> "Ordenar: Año ▾"
                "rating" -> "Ordenar: Nota ▾"
                "shuffle" -> "Ordenar: Aleatorio ▾"
                "marathon" -> "Ordenar: Maratón ▾"
                else -> "Ordenar: Recientes ▾"
            }
            addFilterChip(sortLabel, "#10B981", selectedVideoSort != "recent" || selectedVideoOnlyCollections, R.drawable.ic_tv_sort) {
                showSortPickerDialog()
            }
            if (availableVideoCountries.isNotEmpty()) {
                val cLabel = if (selectedVideoCountry.isBlank()) "País ▾" else "País: $selectedVideoCountry ▾"
                addFilterChip(cLabel, "#0EA5E9", selectedVideoCountry.isNotBlank(), R.drawable.ic_tv_globe) {
                    showCountryPickerDialog()
                }
            }

            addFilterChip("Todos", "#10B981", selectedVideoGenre.isBlank()) {
                selectedVideoGenre = ""
                selectedCineMix = null
                refreshCineMixesAsync()
                rebuildFilterBar()
                renderVideoGrid()
            }
            availableVideoGenres.forEach { genre ->
                val isSelected = selectedVideoGenre.equals(genre, ignoreCase = true)
                addFilterChip(genre, "#10B981", isSelected) {
                    selectedVideoGenre = if (isSelected) "" else genre
                    selectedCineMix = null
                    refreshCineMixesAsync()
                    rebuildFilterBar()
                    renderVideoGrid()
                }
            }
        } else if (currentSection in listOf("music", "ost")) {
            addFilterChip("Aleatorio", "#10B981", false, R.drawable.ic_tv_sparkles) {
                if (loadedMusicTracks.isNotEmpty()) {
                    val shuffled = loadedMusicTracks.shuffled()
                    activity.playAudio(shuffled.first(), shuffled)
                }
            }
            val genLabel = if (selectedMusicGenre.isBlank()) "Género Musical ▾" else "Género: $selectedMusicGenre ▾"
            addFilterChip(genLabel, "#8B5CF6", selectedMusicGenre.isNotBlank()) {
                showMusicGenrePicker()
            }
            addFilterChip("Todas", "#0EA5E9", selectedMusicCategory.isBlank() && selectedPlaylistId.isBlank()) {
                selectedPlaylistId = ""
                selectedPlaylistName = ""
                selectedMusicCategory = ""
                rebuildFilterBar()
                resetAndLoadMusicFirstPage()
            }
            availableMusicCategories.forEach { cat ->
                val isSelected = selectedMusicCategory.equals(cat, ignoreCase = true)
                addFilterChip(cat, "#0EA5E9", isSelected) {
                    selectedPlaylistId = ""
                    selectedPlaylistName = ""
                    selectedMusicCategory = if (isSelected) "" else cat
                    rebuildFilterBar()
                    resetAndLoadMusicFirstPage()
                }
            }
        }
    }

    private fun showOledListPicker(title: String, options: List<Pair<String, String>>, activeKey: String, onPick: (String) -> Unit) {
        val dialog = Dialog(activity).apply {
            requestWindowFeature(Window.FEATURE_NO_TITLE)
            window?.setBackgroundDrawableResource(android.R.color.transparent)
        }
        val box = LinearLayout(activity).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(24), dp(20), dp(24), dp(20))
            background = GradientDrawable().apply {
                setColor(Color.parseColor("#F50B1018"))
                cornerRadius = dp(16).toFloat()
                setStroke(dp(1), Color.parseColor("#33FFFFFF"))
            }
            layoutParams = ViewGroup.LayoutParams(dp(440), ViewGroup.LayoutParams.WRAP_CONTENT)
        }
        val titleTv = TextView(activity).apply {
            text = title
            textSize = 18f
            setTextColor(Color.WHITE)
            setTypeface(typeface, Typeface.BOLD)
            setPadding(0, 0, 0, dp(12))
        }
        box.addView(titleTv)
        val scroll = ScrollView(activity).apply {
            layoutParams = LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, dp(320))
        }
        val list = LinearLayout(activity).apply { orientation = LinearLayout.VERTICAL }
        options.forEach { (key, label) ->
            val isAct = key == activeKey
            val row = TextView(activity).apply {
                text = if (isAct) "✓  $label" else label
                textSize = 14f
                setTextColor(if (isAct) Color.parseColor("#10B981") else Color.WHITE)
                setTypeface(typeface, Typeface.BOLD)
                isFocusable = true
                isFocusableInTouchMode = true
                setPadding(dp(14), dp(11), dp(14), dp(11))
                background = pillDrawable(Color.parseColor("#10B981"), active = isAct, focused = false)
                layoutParams = LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT).apply {
                    bottomMargin = dp(6)
                }
                setOnFocusChangeListener { v, focused ->
                    v.background = pillDrawable(Color.parseColor("#10B981"), active = isAct, focused = focused)
                    setTextColor(if (focused) Color.parseColor("#05070B") else if (isAct) Color.parseColor("#10B981") else Color.WHITE)
                }
                setOnClickListener {
                    dialog.dismiss()
                    onPick(key)
                }
            }
            list.addView(row)
        }
        scroll.addView(list)
        box.addView(scroll)
        dialog.setContentView(box)
        dialog.show()
    }

    private fun showSortPickerDialog() {
        val opts = listOf(
            "recent" to "Recientes (últimos agregados)",
            "rating" to "Mejor calificación TMDB",
            "year" to "Año (más recientes primero)",
            "title" to "Alfabético (A - Z)",
            "collections" to if (selectedVideoOnlyCollections) "Mostrar todo (quitar filtro Sagas)" else "Solo Sagas / Colecciones",
            "shuffle" to "Orden aleatorio",
            "marathon" to "Modo Maratón (Series)"
        )
        showOledListPicker("Ordenar catálogo", opts, if (selectedVideoOnlyCollections) "collections" else selectedVideoSort) { key ->
            if (key == "collections") {
                selectedVideoOnlyCollections = !selectedVideoOnlyCollections
            } else {
                selectedVideoSort = key
            }
            rebuildFilterBar()
            renderVideoGrid()
        }
    }

    private fun showCountryPickerDialog() {
        val opts = mutableListOf("" to "Todos los países")
        availableVideoCountries.forEach { code ->
            val cnt = allVideos.count { v -> (v.country ?: "").split(",").any { it.trim().equals(code, true) } }
            if (cnt > 0) opts += (code to "$code  ($cnt títulos)")
        }
        showOledListPicker("Cine del Mundo (País)", opts, selectedVideoCountry) { code ->
            selectedVideoCountry = code
            rebuildFilterBar()
            renderVideoGrid()
        }
    }

    private fun showMusicGenrePicker() {
        val opts = listOf("" to "Todos los géneros musicales") + availableMusicGenres.map { it to it }
        showOledListPicker("Filtrar por Género Musical", opts, selectedMusicGenre) { g ->
            selectedPlaylistId = ""
            selectedPlaylistName = ""
            selectedMusicGenre = g
            rebuildFilterBar()
            resetAndLoadMusicFirstPage()
        }
    }

    // =========================================================================
    // CARGA Y RENDERIZADO EN CUADRÍCULA VERTICAL (VIDEO)
    // =========================================================================
    private fun loadInitialVideoCatalog() {
        statusBanner.visibility = View.VISIBLE
        statusBanner.text = "Cargando catálogo de Películas y Series…"
        executor.execute {
            try {
                val all = mutableListOf<TvVideo>()
                var offset = 0
                var next: Int?
                var genres = emptyList<String>()
                var countries = emptyList<String>()
                var unlocked = false
                do {
                    val page = api.libraryPage(offset, limit = 60, kidMode = quickKidMode)
                    all.addAll(page.items)
                    if (genres.isEmpty()) genres = page.genres
                    if (countries.isEmpty()) countries = page.countries
                    unlocked = page.adultUnlocked
                    next = page.nextOffset
                    if (next != null && next <= offset) break
                    offset = next ?: offset
                } while (next != null)

                val cw = runCatching { api.continueWatching(kidMode = quickKidMode) }.getOrDefault(emptyList())
                val wl = runCatching { api.watchlistKeys() }.getOrDefault(emptySet())
                val mixes = runCatching { api.fetchCineMixes(selectedVideoGenre) }.getOrDefault(emptyList())
                allVideos = all
                continueWatchingList = cw
                watchlistKeys = wl.toMutableSet()
                cineMixes = mixes
                availableVideoGenres = genres
                availableVideoCountries = countries
                adultUnlocked = unlocked

                activity.runOnUiThread {
                    statusBanner.visibility = View.GONE
                    rebuildFilterBar()
                    if (currentSection != "search") {
                        renderVideoGrid()
                    }
                }
            } catch (e: Exception) {
                activity.runOnUiThread {
                    statusBanner.visibility = View.VISIBLE
                    statusBanner.text = "Error cargando videos: ${e.message}"
                }
            }
        }
    }

    private fun refreshCineMixesAsync() {
        val targetGenre = selectedVideoGenre
        executor.execute {
            val mixes = runCatching { api.fetchCineMixes(targetGenre) }.getOrDefault(emptyList())
            activity.runOnUiThread {
                if (selectedVideoGenre == targetGenre) {
                    cineMixes = mixes
                    if (currentSection in listOf("home", "movies", "series", "discover")) {
                        renderVideoGrid()
                    }
                }
            }
        }
    }

    private fun showKrakenSynapseWizard() {
        val dialog = Dialog(activity).apply {
            requestWindowFeature(Window.FEATURE_NO_TITLE)
            window?.setBackgroundDrawableResource(android.R.color.transparent)
        }

        var step = 1
        val selVibes = mutableSetOf<String>()
        val selIngredients = mutableSetOf<String>()
        val selFormats = mutableSetOf<String>()
        val selAffinities = mutableSetOf("unwatched")
        var seed = (System.currentTimeMillis() % 1000).toInt()
        var currentResults: List<TvSynapseMatch> = emptyList()

        val root = LinearLayout(activity).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(26), dp(22), dp(26), dp(20))
            background = GradientDrawable().apply {
                setColor(Color.parseColor("#F50B1018"))
                cornerRadius = dp(18).toFloat()
                setStroke(dp(1), Color.parseColor("#4410B981"))
            }
            layoutParams = ViewGroup.LayoutParams(dp(780), dp(470))
        }

        val headerRow = LinearLayout(activity).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
            setPadding(0, 0, 0, dp(10))
        }
        val titleTv = TextView(activity).apply {
            text = "Sinapsis Kraken"
            textSize = 20f
            setTextColor(Color.WHITE)
            setTypeface(typeface, Typeface.BOLD)
            layoutParams = LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f)
        }
        val stepIndicator = TextView(activity).apply {
            textSize = 12f
            setTextColor(Color.parseColor("#34D399"))
            setTypeface(typeface, Typeface.BOLD)
        }
        headerRow.addView(titleTv)
        headerRow.addView(stepIndicator)
        root.addView(headerRow)

        val subtitleTv = TextView(activity).apply {
            textSize = 13f
            setTextColor(Color.parseColor("#9CA3AF"))
            setPadding(0, 0, 0, dp(12))
        }
        root.addView(subtitleTv)

        val bodyScroll = ScrollView(activity).apply {
            layoutParams = LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, 0, 1f)
        }
        val bodyContainer = LinearLayout(activity).apply {
            orientation = LinearLayout.VERTICAL
        }
        bodyScroll.addView(bodyContainer)
        root.addView(bodyScroll)

        val footerRow = LinearLayout(activity).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
            setPadding(0, dp(14), 0, 0)
        }
        root.addView(footerRow)

        fun makeFooterBtn(label: String, primary: Boolean, accentHex: String = "#10B981", onClick: () -> Unit): TextView {
            val accent = Color.parseColor(accentHex)
            return TextView(activity).apply {
                text = label
                textSize = 13f
                setTypeface(typeface, Typeface.BOLD)
                setTextColor(if (primary) Color.parseColor("#05070B") else Color.WHITE)
                isFocusable = true
                isFocusableInTouchMode = true
                setPadding(dp(16), dp(9), dp(16), dp(9))
                background = GradientDrawable().apply {
                    cornerRadius = dp(8).toFloat()
                    setColor(if (primary) accent else Color.parseColor("#1A2233"))
                    if (!primary) setStroke(dp(1), Color.parseColor("#33FFFFFF"))
                }
                layoutParams = LinearLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT).apply {
                    rightMargin = dp(10)
                }
                setOnFocusChangeListener { v, focused ->
                    v.animate().scaleX(if (focused) 1.06f else 1.0f).scaleY(if (focused) 1.06f else 1.0f).setDuration(110).start()
                    v.background = GradientDrawable().apply {
                        cornerRadius = dp(8).toFloat()
                        if (focused) {
                            setColor(Color.WHITE)
                        } else {
                            setColor(if (primary) accent else Color.parseColor("#1A2233"))
                            if (!primary) setStroke(dp(1), Color.parseColor("#33FFFFFF"))
                        }
                    }
                    setTextColor(if (focused || primary) Color.parseColor("#05070B") else Color.WHITE)
                }
                setOnClickListener { onClick() }
            }
        }

        lateinit var renderWizard: () -> Unit

        fun fetchAndShowReveal() {
            step = 5
            stepIndicator.text = "CONECTANDO…"
            subtitleTv.text = "Buscando la mejor coincidencia en tu biblioteca…"
            bodyContainer.removeAllViews()
            footerRow.removeAllViews()
            executor.execute {
                val results = runCatching {
                    api.fetchSynapse(
                        vibes = selVibes.toList(),
                        ingredients = selIngredients.toList(),
                        formats = selFormats.toList(),
                        affinities = selAffinities.toList(),
                        seed = seed,
                        kidMode = quickKidMode
                    )
                }.getOrDefault(emptyList())
                activity.runOnUiThread {
                    if (!dialog.isShowing) return@runOnUiThread
                    currentResults = results
                    renderWizard()
                }
            }
        }

        renderWizard = {
            bodyContainer.removeAllViews()
            footerRow.removeAllViews()

            if (step <= 4) {
                stepIndicator.text = "PASO $step DE 4"
                val (subText, options, targetSet) = when (step) {
                    1 -> Triple(
                        "1. Elige una o varias vibras para activar la sinapsis:",
                        listOf(
                            "dark" to "Oscura / Tensa",
                            "adrenaline" to "Adrenalina / Acción",
                            "mind" to "Sci-Fi / Mind-Bending",
                            "laugh" to "Ligera / Comedia",
                            "emotion" to "Drama / Emoción",
                            "doc" to "Real / Documental"
                        ),
                        selVibes
                    )
                    2 -> Triple(
                        "2. Ingredientes y temáticas favoritas:",
                        listOf(
                            "theme:vampires" to "Vampiros",
                            "theme:cult" to "Cine de Culto",
                            "theme:mindfuck" to "Mindfuck",
                            "theme:cyberpunk" to "Cyberpunk",
                            "theme:zombies" to "Zombis",
                            "theme:serial_killers" to "Asesinos Seriales",
                            "theme:occult" to "Ocultismo",
                            "theme:space" to "Espacio Profundo",
                            "theme:heist" to "Atracos & Robos",
                            "theme:martial_arts" to "Artes Marciales"
                        ),
                        selIngredients
                    )
                    3 -> Triple(
                        "3. Formato y duración:",
                        listOf(
                            "movie" to "Película",
                            "series" to "Serie",
                            "short" to "Corta (<95 min)",
                            "epic" to "Épica (>120 min)"
                        ),
                        selFormats
                    )
                    else -> Triple(
                        "4. Pulso final de afinidad:",
                        listOf(
                            "unwatched" to "Sin ver",
                            "top_rated" to "Joya (7.5+)",
                            "retro" to "Retro (<2005)",
                            "recent" to "Reciente (2020+)",
                            "audio_es" to "Audio Español"
                        ),
                        selAffinities
                    )
                }
                subtitleTv.text = subText

                var currentRow: LinearLayout? = null
                var nextBtnRef: TextView? = null
                val pillViews = mutableListOf<View>()

                val nextLabel = if (step < 4) "Siguiente →" else "Revelar Match →"
                val nextBtn = makeFooterBtn(nextLabel, primary = true) {
                    if (step < 4) {
                        step += 1
                        renderWizard()
                    } else {
                        fetchAndShowReveal()
                    }
                }
                nextBtnRef = nextBtn

                options.forEachIndexed { idx, (id, label) ->
                    if (idx % 3 == 0) {
                        currentRow = LinearLayout(activity).apply {
                            orientation = LinearLayout.HORIZONTAL
                            layoutParams = LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT).apply {
                                bottomMargin = dp(10)
                            }
                        }
                        bodyContainer.addView(currentRow)
                    }
                    val isSel = targetSet.contains(id)
                    val pill = TextView(activity).apply {
                        text = if (isSel) "✓  $label" else label
                        textSize = 13.5f
                        setTypeface(typeface, Typeface.BOLD)
                        setTextColor(if (isSel) Color.WHITE else Color.parseColor("#CBD5E1"))
                        isFocusable = true
                        isFocusableInTouchMode = true
                        setPadding(dp(14), dp(12), dp(14), dp(12))
                        background = pillDrawable(Color.parseColor("#10B981"), active = isSel, focused = false)
                        layoutParams = LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f).apply {
                            if (idx % 3 != 2) rightMargin = dp(10)
                        }
                        setOnFocusChangeListener { v, focused ->
                            val activeNow = targetSet.contains(id)
                            v.background = pillDrawable(Color.parseColor("#10B981"), active = activeNow, focused = focused)
                            setTextColor(if (focused) Color.parseColor("#05070B") else if (activeNow) Color.WHITE else Color.parseColor("#CBD5E1"))
                        }
                        setOnClickListener {
                            if (targetSet.contains(id)) targetSet.remove(id) else targetSet.add(id)
                            val activeNow = targetSet.contains(id)
                            text = if (activeNow) "✓  $label" else label
                            background = pillDrawable(Color.parseColor("#10B981"), active = activeNow, focused = isFocused)
                            setTextColor(if (isFocused) Color.parseColor("#05070B") else if (activeNow) Color.WHITE else Color.parseColor("#CBD5E1"))
                        }
                    }
                    pillViews += pill
                    currentRow?.addView(pill)
                }

                footerRow.addView(makeFooterBtn("↺ Reiniciar", primary = false) {
                    step = 1
                    selVibes.clear()
                    selIngredients.clear()
                    selFormats.clear()
                    selAffinities.clear()
                    selAffinities.add("unwatched")
                    renderWizard()
                })
                if (step > 1) {
                    footerRow.addView(makeFooterBtn("← Atrás", primary = false) {
                        step -= 1
                        renderWizard()
                    })
                }
                footerRow.addView(View(activity).apply {
                    layoutParams = LinearLayout.LayoutParams(0, 1, 1f)
                })
                if (step < 4) {
                    footerRow.addView(makeFooterBtn("Saltar al Match", primary = false) {
                        fetchAndShowReveal()
                    })
                }
                footerRow.addView(nextBtn)
                pillViews.firstOrNull()?.requestFocus()
                pillViews.lastOrNull()?.nextFocusDownId = nextBtnRef.id.takeIf { it != View.NO_ID } ?: View.generateViewId().also { nextBtnRef.id = it }
            } else {
                stepIndicator.text = "MATCH SINÁPTICO"
                val top = currentResults.firstOrNull()
                if (top == null) {
                    subtitleTv.text = "No se encontraron títulos para esta combinación."
                } else {
                    subtitleTv.text = "${top.affinityPct}% DE AFINIDAD · ${top.reasons.joinToString(" · ")}"
                    val card = LinearLayout(activity).apply {
                        orientation = LinearLayout.HORIZONTAL
                        setPadding(dp(12), dp(12), dp(12), dp(12))
                        background = GradientDrawable().apply {
                            setColor(Color.parseColor("#111722"))
                            cornerRadius = dp(12).toFloat()
                            setStroke(dp(1), Color.parseColor("#3310B981"))
                        }
                    }
                    val poster = ImageView(activity).apply {
                        scaleType = ImageView.ScaleType.FIT_CENTER
                        background = GradientDrawable().apply {
                            setColor(TvDesignTokens.BG_CARD)
                            cornerRadius = dp(10).toFloat()
                        }
                        clipToOutline = true
                        layoutParams = LinearLayout.LayoutParams(dp(130), dp(195)).apply { rightMargin = dp(18) }
                    }
                    val posterPath = top.video.poster?.let { "/api/tv/poster/${encodePath(it)}?hd=1" }
                        ?: "/api/tv/poster/${encodePath(top.video.path)}?hd=1"
                    Glide.with(poster).load(api.glideModel(posterPath))
                        .apply(RequestOptions().transform(FitCenter(), RoundedCorners(dp(10))))
                        .into(poster)
                    val infoCol = LinearLayout(activity).apply {
                        orientation = LinearLayout.VERTICAL
                        layoutParams = LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f)
                    }
                    val topTitle = TextView(activity).apply {
                        text = top.video.title
                        textSize = 22f
                        setTextColor(Color.WHITE)
                        setTypeface(typeface, Typeface.BOLD)
                    }
                    val topMeta = TextView(activity).apply {
                        text = listOfNotNull(top.video.year, top.video.voteAverage?.let { "★ $it" }, top.video.kind.uppercase(Locale.ROOT)).joinToString(" · ")
                        textSize = 13f
                        setTextColor(Color.parseColor("#34D399"))
                        setPadding(0, dp(4), 0, dp(8))
                    }
                    val topOverview = TextView(activity).apply {
                        text = top.overview ?: "Sin descripción disponible."
                        textSize = 13f
                        setTextColor(Color.parseColor("#D1D5DB"))
                        maxLines = 5
                        ellipsize = TextUtils.TruncateAt.END
                    }
                    infoCol.addView(topTitle)
                    infoCol.addView(topMeta)
                    infoCol.addView(topOverview)
                    card.addView(poster)
                    card.addView(infoCol)
                    bodyContainer.addView(card)
                }

                footerRow.addView(makeFooterBtn("← Nueva", primary = false) {
                    step = 1
                    renderWizard()
                })
                footerRow.addView(makeFooterBtn("Otra opción", primary = false) {
                    seed += 17
                    fetchAndShowReveal()
                })
                footerRow.addView(View(activity).apply {
                    layoutParams = LinearLayout.LayoutParams(0, 1, 1f)
                })
                if (top != null) {
                    val playMatchBtn = makeFooterBtn("▶ Reproducir", primary = true) {
                        dialog.dismiss()
                        if (top.video.kind == "series") SeriesDetailActivity.launch(activity, top.video)
                        else activity.play(top.video)
                    }
                    footerRow.addView(playMatchBtn)
                    playMatchBtn.requestFocus()
                }
            }
        }

        dialog.setContentView(root)
        renderWizard()
        dialog.show()
    }

    private fun renderVideoGrid() {
        var filtered = allVideos

        if (currentSection == "watchlist") {
            filtered = filtered.filter { isInWatchlist(it) }
        }

        val activeMix = selectedCineMix
        if (activeMix != null && activeMix.items.isNotEmpty()) {
            val mixPaths = activeMix.items.map { it.path.lowercase(Locale.ROOT) }.toSet()
            val mixTitles = activeMix.items.map { normText(it.title) }.toSet()
            filtered = filtered.filter { v ->
                mixPaths.contains(v.path.lowercase(Locale.ROOT)) || mixTitles.contains(normText(v.title))
            }
        }

        if (selectedVideoKind.isNotBlank()) {
            filtered = filtered.filter { it.kind.equals(selectedVideoKind, ignoreCase = true) }
        }
        if (selectedVideoGenre.isNotBlank()) {
            filtered = filtered.filter { v ->
                v.genres.any { normText(it) == normText(selectedVideoGenre) }
            }
        }
        if (selectedVideoCountry.isNotBlank()) {
            filtered = filtered.filter { v ->
                (v.country ?: "").split(",").any { it.trim().equals(selectedVideoCountry, ignoreCase = true) }
            }
        }

        if (selectedVideoOnlyCollections) {
            filtered = filtered.filter { !it.collectionName.isNullOrBlank() }
                .sortedWith(compareBy({ it.collectionName }, { it.year ?: "0000" }))
        }

        filtered = when (selectedVideoSort) {
            "shuffle" -> filtered.shuffled()
            "marathon" -> filtered.sortedWith(compareByDescending<TvVideo> { it.kind == "series" }.thenByDescending { it.episodeCount })
            "year" -> filtered.sortedByDescending { it.year ?: "0000" }
            "rating" -> filtered.sortedByDescending { it.voteAverage ?: 0.0 }
            "title" -> filtered.sortedBy { normText(it.title) }
            else -> filtered.sortedByDescending { it.id }
        }

        val cells = mutableListOf<TvGridCell>()

        val featured = when {
            selectedVideoSort == "shuffle" -> filtered.firstOrNull()
            continueWatchingList.isNotEmpty() && selectedVideoKind.isBlank() && selectedVideoGenre.isBlank() && selectedVideoCountry.isBlank() && activeMix == null -> continueWatchingList.first()
            else -> filtered.firstOrNull { !it.overview.isNullOrBlank() } ?: filtered.firstOrNull()
        }

        val sectionName = when {
            currentSection == "watchlist" -> "Por ver"
            activeMix != null -> activeMix.title
            selectedVideoOnlyCollections -> "Sagas y Colecciones"
            selectedVideoCountry.isNotBlank() -> "Cine de $selectedVideoCountry"
            selectedVideoGenre.isNotBlank() -> selectedVideoGenre
            selectedVideoKind == "movie" -> "Películas"
            selectedVideoKind == "series" -> "Series"
            selectedVideoSort == "shuffle" -> "Descubre Hoy"
            selectedVideoSort == "marathon" -> "Modo Maratón"
            selectedVideoSort == "rating" -> "Mejor Calificadas"
            else -> "Catálogo"
        }

        cells += TvGridCell.VideoHeroHeader(
            featured = featured,
            totalMatches = filtered.size,
            sectionTitle = sectionName,
            subtitle = "${filtered.size} títulos disponibles · Usa ↓ para bajar por la cuadrícula o arriba para filtrar por género"
        )

        if (continueWatchingList.isNotEmpty() && selectedVideoGenre.isBlank() && currentSection == "home" && activeMix == null) {
            cells += TvGridCell.ContinueWatchingStrip(continueWatchingList)
        }

        if (cineMixes.isNotEmpty() && currentSection in listOf("home", "movies", "series", "discover")) {
            cells += TvGridCell.CineMixesHeader(
                mixes = cineMixes,
                activeMixId = activeMix?.id ?: "",
                genreLabel = selectedVideoGenre
            )
        }

        val accentColor = when {
            selectedVideoSort == "shuffle" -> Color.parseColor("#8B5CF6")
            selectedVideoSort == "marathon" -> Color.parseColor("#F59E0B")
            selectedVideoKind == "series" -> Color.parseColor("#0EA5E9")
            else -> Color.parseColor("#10B981")
        }

        cells += TvGridCell.SectionTitleSpan(
            title = sectionName,
            countLabel = "${filtered.size} títulos",
            accentColor = accentColor
        )

        filtered.forEach { video ->
            cells += TvGridCell.VideoCardCell(video, accentColor)
        }

        gridAdapter.submitAll(cells)
        catalogGrid.scrollToPosition(0)
    }

    // =========================================================================
    // CARGA Y RENDERIZADO EN CUADRÍCULA VERTICAL INFINITA (MÚSICA 14,000+ PISTAS)
    // =========================================================================
    private fun resetAndLoadMusicFirstPage(forceQuery: String = "") {
        val reqId = musicRequestGen.incrementAndGet()
        loadedMusicTracks.clear()
        musicTotalCount = 0
        musicNextOffset = 0
        isMusicPageLoading = true

        statusBanner.visibility = View.VISIBLE
        statusBanner.text = "Cargando biblioteca musical…"

        executor.execute {
            try {
                val musicSection = if (currentSection == "ost") "nerd" else "music"
                val page = if (selectedPlaylistId.isNotBlank()) {
                    api.musicPlaylistPage(selectedPlaylistId, offset = 0, limit = 30)
                } else {
                    api.musicLibraryPage(
                        offset = 0,
                        limit = 30,
                        query = forceQuery,
                        category = selectedMusicCategory,
                        genre = selectedMusicGenre,
                        section = musicSection
                    )
                }
                if (reqId != musicRequestGen.get()) return@execute

                if (page.categories.isNotEmpty()) availableMusicCategories = page.categories
                if (page.genres.isNotEmpty()) availableMusicGenres = page.genres
                if (page.playlists.isNotEmpty()) availablePlaylists = page.playlists

                loadedMusicTracks.addAll(page.items)
                musicTotalCount = page.total
                musicNextOffset = page.nextOffset
                isMusicPageLoading = false

                activity.runOnUiThread {
                    statusBanner.visibility = View.GONE
                    rebuildFilterBar()
                    if (currentSection == "playlists" && selectedPlaylistId.isBlank()) {
                        renderPlaylistsGrid()
                    } else {
                        renderMusicGridFirstPage()
                    }
                }
            } catch (e: Exception) {
                if (reqId != musicRequestGen.get()) return@execute
                isMusicPageLoading = false
                activity.runOnUiThread {
                    statusBanner.visibility = View.VISIBLE
                    statusBanner.text = "Reintentando conectar con biblioteca musical…"
                    mainHandler.postDelayed({
                        if (reqId == musicRequestGen.get()) {
                            resetAndLoadMusicFirstPage(forceQuery)
                        }
                    }, 2000)
                }
            }
        }
    }

    private fun loadNextMusicPage() {
        val offset = musicNextOffset ?: return
        if (isMusicPageLoading) return
        isMusicPageLoading = true
        val reqId = musicRequestGen.get()
        val musicSection = if (currentSection == "ost") "nerd" else "music"

        executor.execute {
            try {
                val page = if (selectedPlaylistId.isNotBlank()) {
                    api.musicPlaylistPage(selectedPlaylistId, offset = offset, limit = 30)
                } else {
                    api.musicLibraryPage(
                        offset = offset,
                        limit = 30,
                        query = "",
                        category = selectedMusicCategory,
                        genre = selectedMusicGenre,
                        section = musicSection
                    )
                }
                if (reqId != musicRequestGen.get()) return@execute

                val newItems = page.items
                musicTotalCount = page.total
                musicNextOffset = page.nextOffset
                loadedMusicTracks.addAll(newItems)
                isMusicPageLoading = false

                val accent = if (currentSection == "ost") Color.parseColor("#8B5CF6") else Color.parseColor("#0EA5E9")
                val newCells = newItems.map { TvGridCell.MusicTrackCell(it, accent) }

                activity.runOnUiThread {
                    gridAdapter.appendCells(newCells)
                }
            } catch (_: Exception) {
                isMusicPageLoading = false
            }
        }
    }

    private fun renderMusicGridFirstPage() {
        val cells = mutableListOf<TvGridCell>()

        val mixes = listOf(
            MusicMixCard(
                id = "favs",
                title = "Mis Favoritos",
                subtitle = "Mix esencial instantáneo",
                emoji = "💚",
                gradientStart = Color.parseColor("#064E3B"),
                gradientEnd = Color.parseColor("#090D16"),
                accentColor = Color.parseColor("#10B981")
            ),
            MusicMixCard(
                id = "today",
                title = "Para Ti Hoy",
                subtitle = "Selección fresca aleatoria",
                emoji = "✨",
                gradientStart = Color.parseColor("#3B0764"),
                gradientEnd = Color.parseColor("#090D16"),
                accentColor = Color.parseColor("#A855F7")
            ),
            MusicMixCard(
                id = "chill",
                title = "Chill & Noche",
                subtitle = "Sesión continua relajante",
                emoji = "🌙",
                gradientStart = Color.parseColor("#0C4A6E"),
                gradientEnd = Color.parseColor("#090D16"),
                accentColor = Color.parseColor("#38BDF8")
            ),
            MusicMixCard(
                id = "radio",
                title = "Radio Kraken ∞",
                subtitle = "Las ${String.format(Locale.US, "%,d", musicTotalCount)} pistas sin pausa",
                emoji = "📻",
                gradientStart = Color.parseColor("#78350F"),
                gradientEnd = Color.parseColor("#090D16"),
                accentColor = Color.parseColor("#F59E0B")
            )
        )

        val filterDesc = listOfNotNull(
            selectedPlaylistName.takeIf { it.isNotBlank() }?.let { "Playlist: $it" },
            selectedMusicCategory.takeIf { it.isNotBlank() }?.let { "Carpeta: $it" },
            selectedMusicGenre.takeIf { it.isNotBlank() }?.let { "Género: $it" }
        ).joinToString(" · ").ifBlank {
            if (currentSection == "ost") "OST Nerd & Soundtracks" else "Catálogo Musical Completo"
        }

        cells += TvGridCell.MusicMixesHeader(
            mixes = mixes,
            totalTracks = musicTotalCount,
            activeFilterLabel = filterDesc
        )

        val accent = if (currentSection == "ost") Color.parseColor("#8B5CF6") else Color.parseColor("#0EA5E9")
        val formattedTotal = String.format(Locale.US, "%,d", musicTotalCount)

        cells += TvGridCell.SectionTitleSpan(
            title = "🎵 $filterDesc",
            countLabel = "$formattedTotal canciones en total · Desplázate hacia abajo (↓) para cargar más",
            accentColor = accent
        )

        loadedMusicTracks.forEach { track ->
            cells += TvGridCell.MusicTrackCell(track, accent)
        }

        gridAdapter.submitAll(cells)
        catalogGrid.scrollToPosition(0)
    }

    private fun renderPlaylistsGrid() {
        val cells = mutableListOf<TvGridCell>()
        cells += TvGridCell.SectionTitleSpan(
            title = "📋 Tus Playlists",
            countLabel = "${availablePlaylists.size} playlists · Selecciona una para abrir sus canciones",
            accentColor = Color.parseColor("#F59E0B")
        )
        availablePlaylists.forEach { pl ->
            cells += TvGridCell.PlaylistCardCell(pl)
        }
        gridAdapter.submitAll(cells)
        catalogGrid.scrollToPosition(0)
    }

    // =========================================================================
    // PANEL DE BÚSQUEDA EN VIVO ESTILO NETFLIX (NAVEGACIÓN D-PAD 100% FIJA)
    // =========================================================================
    private fun buildNetflixSearchPanel(): LinearLayout {
        val root = LinearLayout(activity).apply {
            orientation = LinearLayout.HORIZONTAL
            setBackgroundColor(Color.parseColor("#050505"))
            layoutParams = FrameLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.MATCH_PARENT
            )
            setPadding(dp(18), dp(14), dp(18), dp(14))
        }

        // Columna Izquierda: Teclado simétrico 6x6 estilo Netflix con rutas de foco explícitas
        val leftKeyboardCol = LinearLayout(activity).apply {
            orientation = LinearLayout.VERTICAL
            layoutParams = LinearLayout.LayoutParams(dp(296), ViewGroup.LayoutParams.MATCH_PARENT).apply {
                rightMargin = dp(18)
            }
            setPadding(dp(14), dp(12), dp(14), dp(12))
            background = GradientDrawable().apply {
                setColor(Color.parseColor("#090D16"))
                cornerRadius = dp(16).toFloat()
                setStroke(dp(1), Color.parseColor("#1E293B"))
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

        searchModeVideoBtn = createModeToggle("🎬 Videos", "video")
        searchModeMusicBtn = createModeToggle("🎵 Música", "music")
        searchModeVideoBtn.nextFocusRightId = searchModeMusicBtn.id
        searchModeMusicBtn.nextFocusLeftId = searchModeVideoBtn.id

        modeRow.addView(searchModeVideoBtn)
        modeRow.addView(searchModeMusicBtn)
        leftKeyboardCol.addView(modeRow)

        // 2. Visor de búsqueda en vivo NO enfocable (evita que EditText secuestre las flechas del control remoto)
        searchDisplayBox = TextView(activity).apply {
            text = "🔍  Escribe con el teclado inferior…"
            textSize = 14f
            setTextColor(Color.parseColor("#9CA3AF"))
            setTypeface(typeface, Typeface.BOLD)
            setSingleLine(true)
            ellipsize = TextUtils.TruncateAt.START
            isFocusable = false
            isFocusableInTouchMode = false
            setPadding(dp(12), dp(10), dp(12), dp(10))
            background = GradientDrawable().apply {
                setColor(Color.parseColor("#050505"))
                cornerRadius = dp(10).toFloat()
                setStroke(dp(2), Color.parseColor("#10B981"))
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
                }
                setOnClickListener { onClick() }
            }
        }

        val btnSpace = makeActionKey("␣ Espacio", 1.25f) { updateSearchQuery(searchQuery + " ") }
        val btnBackspace = makeActionKey("⌫ Borrar", 1.1f) {
            if (searchQuery.isNotEmpty()) updateSearchQuery(searchQuery.dropLast(1))
        }
        val btnClear = makeActionKey("🗑 Limpiar", 1.1f) { updateSearchQuery("") }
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
            text = "Escribe para buscar en Películas y Series…"
            textSize = 15.5f
            setTextColor(Color.WHITE)
            setTypeface(typeface, Typeface.BOLD)
            setPadding(dp(8), dp(2), dp(8), dp(10))
        }
        rightResultsCol.addView(searchStatusLabel)

        val searchGridManager = GridLayoutManager(activity, searchSpanCount)
        searchResultsGrid = RecyclerView(activity).apply {
            layoutManager = searchGridManager
            clipToPadding = false
            setPadding(dp(4), dp(4), dp(8), dp(48))
            itemAnimator = null
            isFocusable = true
            isFocusableInTouchMode = true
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
        if (searchQuery.isEmpty()) {
            searchDisplayBox.text = "🔍  Escribe con el teclado inferior…"
            searchDisplayBox.setTextColor(Color.parseColor("#9CA3AF"))
        } else {
            searchDisplayBox.text = "🔍  \"$searchQuery▏\""
            searchDisplayBox.setTextColor(Color.parseColor("#10B981"))
        }
        triggerLiveSearch(immediate = false)
    }

    private fun updateSearchModeButtons() {
        val vActive = searchTarget == "video"
        val mActive = searchTarget == "music"
        searchModeVideoBtn.background = pillDrawable(Color.parseColor("#10B981"), active = vActive, focused = searchModeVideoBtn.isFocused)
        searchModeMusicBtn.background = pillDrawable(Color.parseColor("#0EA5E9"), active = mActive, focused = searchModeMusicBtn.isFocused)
    }

    private fun triggerLiveSearch(immediate: Boolean) {
        searchRunnable?.let { mainHandler.removeCallbacks(it) }
        val task = Runnable { executeLiveSearch() }
        searchRunnable = task
        mainHandler.postDelayed(task, if (immediate) 10L else 180L)
    }

    private fun executeLiveSearch() {
        val q = searchQuery.trim()
        val reqId = searchRequestGen.incrementAndGet()

        if (searchTarget == "video") {
            val tokens = normText(q).split(Regex("\\s+")).filter { it.isNotEmpty() }
            val matches = if (tokens.isEmpty()) {
                allVideos.take(40)
            } else {
                allVideos.filter { v ->
                    val haystack = normText("${v.title} ${v.genres.joinToString(" ")} ${v.year.orEmpty()} ${v.category} ${v.path} ${v.director.orEmpty()} ${v.cast.orEmpty()} ${v.studio.orEmpty()} ${v.collectionName.orEmpty()} ${v.keywords.orEmpty()} ${v.resolution.orEmpty()}")
                    tokens.all { tok -> haystack.contains(tok) }
                }
            }
            searchStatusLabel.text = if (tokens.isEmpty()) {
                "🎬 Buscar en Videos · Sugerencias (${allVideos.size} títulos totales)"
            } else {
                "🎬 Videos para \"$q\": ${matches.size} resultados"
            }
            val cells = matches.map { TvGridCell.VideoCardCell(it, Color.parseColor("#10B981")) }
            searchResultsAdapter.submitAll(cells)
        } else {
            val cleanQ = normText(q)
            searchStatusLabel.text = if (cleanQ.isBlank()) {
                "🎵 Buscando pistas musicales sugeridas…"
            } else {
                "🎵 Buscando \"$q\" en toda tu biblioteca musical…"
            }
            executor.execute {
                try {
                    var page = api.musicLibraryPage(offset = 0, limit = 60, query = q)
                    // Si el servidor aún no se reinició y q tenía/no tenía acentos, probar con texto sin acentos
                    if (page.items.isEmpty() && cleanQ.isNotBlank() && cleanQ != q) {
                        page = api.musicLibraryPage(offset = 0, limit = 60, query = cleanQ)
                    }
                    if (reqId != searchRequestGen.get()) return@execute
                    val cells = page.items.map { TvGridCell.MusicTrackCell(it, Color.parseColor("#0EA5E9")) }
                    val totalFormatted = String.format(Locale.US, "%,d", page.total)
                    activity.runOnUiThread {
                        searchStatusLabel.text = if (cleanQ.isBlank()) {
                            "🎵 Buscar en Música · $totalFormatted canciones disponibles"
                        } else {
                            "🎵 Canciones para \"$q\": $totalFormatted encontradas (mostrando ${page.items.size})"
                        }
                        searchResultsAdapter.submitAll(cells)
                    }
                } catch (e: Exception) {
                    if (reqId != searchRequestGen.get()) return@execute
                    activity.runOnUiThread {
                        searchStatusLabel.text = "Error al buscar música: ${e.message}"
                    }
                }
            }
        }
    }

    // =========================================================================
    // DIÁLOGOS DE BÓVEDA +18 Y CUENTA
    // =========================================================================
    private fun showMasterPinDialog() {
        val input = EditText(activity).apply {
            hint = "PIN de 4-6 dígitos (vacío = bloquear)"
            setTextColor(Color.WHITE)
            setHintTextColor(Color.parseColor("#6B7280"))
            inputType = InputType.TYPE_CLASS_NUMBER or InputType.TYPE_NUMBER_VARIATION_PASSWORD
            setPadding(dp(16), dp(14), dp(16), dp(14))
            background = GradientDrawable().apply {
                setColor(Color.parseColor("#0D121D"))
                cornerRadius = dp(10).toFloat()
                setStroke(dp(1), Color.parseColor("#2A3548"))
            }
            layoutParams = LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.WRAP_CONTENT
            ).apply { bottomMargin = dp(18) }
        }
        val dlg = Dialog(activity, android.R.style.Theme_Black_NoTitleBar_Fullscreen)
        val root = FrameLayout(activity).apply {
            setBackgroundColor(Color.argb(235, 5, 7, 11))
            setPadding(dp(40), dp(36), dp(40), dp(36))
        }
        val card = LinearLayout(activity).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(28), dp(26), dp(28), dp(24))
            background = GradientDrawable().apply {
                setColor(Color.parseColor("#090D16"))
                cornerRadius = dp(16).toFloat()
                setStroke(dp(1), Color.parseColor("#1F2937"))
            }
            layoutParams = FrameLayout.LayoutParams(dp(460), ViewGroup.LayoutParams.WRAP_CONTENT, Gravity.CENTER)
        }
        val titleTv = TextView(activity).apply {
            text = "Bóveda +18"
            textSize = 20f
            setTextColor(Color.WHITE)
            setTypeface(typeface, Typeface.BOLD)
            setPadding(0, 0, 0, dp(6))
        }
        val msgTv = TextView(activity).apply {
            text = "Ingresa tu PIN Maestro para desbloquear el contenido +18 (o déjalo vacío para bloquear):"
            textSize = 13.5f
            setTextColor(Color.parseColor("#9CA3AF"))
            setPadding(0, 0, 0, dp(16))
        }
        val btnRow = LinearLayout(activity).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.END
        }
        val cancelBtn = TextView(activity).apply {
            text = "Cancelar"
            textSize = 13.5f
            setTextColor(Color.parseColor("#D1D5DB"))
            setTypeface(typeface, Typeface.BOLD)
            isFocusable = true
            isFocusableInTouchMode = true
            setPadding(dp(18), dp(10), dp(18), dp(10))
            background = heroBtnDrawable(primary = false, focused = false)
            setOnFocusChangeListener { v, focused -> v.background = heroBtnDrawable(primary = false, focused = focused) }
            setOnClickListener { dlg.dismiss() }
            layoutParams = LinearLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT).apply {
                rightMargin = dp(10)
            }
        }
        val applyBtn = TextView(activity).apply {
            text = "Aplicar"
            textSize = 13.5f
            setTextColor(Color.parseColor("#05070B"))
            setTypeface(typeface, Typeface.BOLD)
            isFocusable = true
            isFocusableInTouchMode = true
            setPadding(dp(20), dp(10), dp(20), dp(10))
            background = heroBtnDrawable(primary = true, focused = false)
            setOnFocusChangeListener { v, focused -> v.background = heroBtnDrawable(primary = true, focused = focused) }
            setOnClickListener {
                val pin = input.text.toString().trim()
                SessionStore.saveMasterPin(activity, pin.takeIf { it.isNotEmpty() })
                dlg.dismiss()
                loadInitialVideoCatalog()
            }
        }
        btnRow.addView(cancelBtn)
        btnRow.addView(applyBtn)
        card.addView(titleTv)
        card.addView(msgTv)
        card.addView(input)
        card.addView(btnRow)
        root.addView(card)
        dlg.setContentView(root)
        dlg.show()
        input.requestFocus()
    }

    private fun showAccountDialog() {
        val server = SessionStore.server(activity)
        val email = SessionStore.email(activity).orEmpty()
        val dlg = Dialog(activity, android.R.style.Theme_Black_NoTitleBar_Fullscreen)
        val root = FrameLayout(activity).apply {
            setBackgroundColor(Color.argb(235, 5, 7, 11))
            setPadding(dp(40), dp(36), dp(40), dp(36))
        }
        val card = LinearLayout(activity).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(28), dp(26), dp(28), dp(24))
            background = GradientDrawable().apply {
                setColor(Color.parseColor("#090D16"))
                cornerRadius = dp(16).toFloat()
                setStroke(dp(1), Color.parseColor("#1F2937"))
            }
            layoutParams = FrameLayout.LayoutParams(dp(480), ViewGroup.LayoutParams.WRAP_CONTENT, Gravity.CENTER)
        }
        val titleTv = TextView(activity).apply {
            text = "Cuenta Kraken TV"
            textSize = 20f
            setTextColor(Color.WHITE)
            setTypeface(typeface, Typeface.BOLD)
            setPadding(0, 0, 0, dp(10))
        }
        val infoTv = TextView(activity).apply {
            text = "Servidor: $server\nUsuario: ${email.ifBlank { "Sesión vinculada" }}"
            textSize = 14f
            setTextColor(Color.parseColor("#D1D5DB"))
            setLineSpacing(dp(4).toFloat(), 1.0f)
            setPadding(0, 0, 0, dp(16))
        }
        val videoQualOptions = listOf(
            "original" to "Original (máxima calidad)",
            "1080p" to "1080p (6 Mbps)",
            "720p" to "720p (3 Mbps)",
            "480p" to "480p (Ahorro)",
            "360p" to "360p (Red baja)"
        )
        val audioQualOptions = listOf(
            "original" to "Original (sin compresión)",
            "normal" to "Normal (160 kbps AAC)",
            "saver" to "Ahorro (96 kbps AAC)",
            "ultra" to "Ahorro Extremo (64 kbps AAC)"
        )
        val videoQualBtn = TextView(activity).apply {
            val curV = SessionStore.videoQuality(activity)
            val lblV = videoQualOptions.firstOrNull { it.first == curV }?.second ?: "Original"
            text = "Calidad de Video: $lblV"
            textSize = 13f
            setTextColor(Color.WHITE)
            setTypeface(typeface, Typeface.BOLD)
            isFocusable = true
            isFocusableInTouchMode = true
            setPadding(dp(16), dp(11), dp(16), dp(11))
            background = pillDrawable(Color.parseColor("#10B981"), active = false, focused = false)
            layoutParams = LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT).apply {
                bottomMargin = dp(8)
            }
            setOnFocusChangeListener { v, focused ->
                v.background = pillDrawable(Color.parseColor("#10B981"), active = false, focused = focused)
                setTextColor(if (focused) Color.parseColor("#05070B") else Color.WHITE)
            }
            setOnClickListener {
                showOledListPicker("Calidad de Video por Defecto", videoQualOptions, SessionStore.videoQuality(activity)) { picked ->
                    SessionStore.saveVideoQuality(activity, picked)
                    val newLbl = videoQualOptions.firstOrNull { it.first == picked }?.second ?: picked
                    text = "Calidad de Video: $newLbl"
                }
            }
        }
        val audioQualBtn = TextView(activity).apply {
            val curA = SessionStore.audioQuality(activity)
            val lblA = audioQualOptions.firstOrNull { it.first == curA }?.second ?: "Original"
            text = "Calidad de Audio / Ahorro: $lblA"
            textSize = 13f
            setTextColor(Color.WHITE)
            setTypeface(typeface, Typeface.BOLD)
            isFocusable = true
            isFocusableInTouchMode = true
            setPadding(dp(16), dp(11), dp(16), dp(11))
            background = pillDrawable(Color.parseColor("#06B6D4"), active = false, focused = false)
            layoutParams = LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT).apply {
                bottomMargin = dp(18)
            }
            setOnFocusChangeListener { v, focused ->
                v.background = pillDrawable(Color.parseColor("#06B6D4"), active = false, focused = focused)
                setTextColor(if (focused) Color.parseColor("#05070B") else Color.WHITE)
            }
            setOnClickListener {
                showOledListPicker("Calidad de Audio / Ahorro de Datos", audioQualOptions, SessionStore.audioQuality(activity)) { picked ->
                    SessionStore.saveAudioQuality(activity, picked)
                    val newLbl = audioQualOptions.firstOrNull { it.first == picked }?.second ?: picked
                    text = "Calidad de Audio / Ahorro: $newLbl"
                }
            }
        }
        val btnRow = LinearLayout(activity).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.END
        }
        val cancelBtn = TextView(activity).apply {
            text = "Cerrar"
            textSize = 13.5f
            setTextColor(Color.parseColor("#D1D5DB"))
            setTypeface(typeface, Typeface.BOLD)
            isFocusable = true
            isFocusableInTouchMode = true
            setPadding(dp(18), dp(10), dp(18), dp(10))
            background = heroBtnDrawable(primary = false, focused = false)
            setOnFocusChangeListener { v, focused -> v.background = heroBtnDrawable(primary = false, focused = focused) }
            setOnClickListener { dlg.dismiss() }
            layoutParams = LinearLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT).apply {
                rightMargin = dp(10)
            }
        }
        val logoutBtn = TextView(activity).apply {
            text = "Cerrar sesión / Cambiar servidor"
            textSize = 13.5f
            setTextColor(Color.parseColor("#05070B"))
            setTypeface(typeface, Typeface.BOLD)
            isFocusable = true
            isFocusableInTouchMode = true
            setPadding(dp(18), dp(10), dp(18), dp(10))
            background = heroBtnDrawable(primary = true, focused = false)
            setOnFocusChangeListener { v, focused -> v.background = heroBtnDrawable(primary = true, focused = focused) }
            setOnClickListener {
                dlg.dismiss()
                SessionStore.clear(activity)
                activity.recreate()
            }
        }
        btnRow.addView(cancelBtn)
        btnRow.addView(logoutBtn)
        card.addView(titleTv)
        card.addView(infoTv)
        card.addView(videoQualBtn)
        card.addView(audioQualBtn)
        card.addView(btnRow)
        root.addView(card)
        dlg.setContentView(root)
        dlg.show()
        cancelBtn.requestFocus()
    }

    private fun showMovieDetailDialog(video: TvVideo) {
        val dlg = Dialog(activity, android.R.style.Theme_Black_NoTitleBar_Fullscreen)
        val scroll = ScrollView(activity).apply {
            setBackgroundColor(Color.parseColor("#05070B"))
            isVerticalScrollBarEnabled = false
        }
        val root = LinearLayout(activity).apply {
            orientation = LinearLayout.VERTICAL
            layoutParams = ViewGroup.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.WRAP_CONTENT
            )
        }

        val heroBox = FrameLayout(activity).apply {
            layoutParams = LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, dp(316))
        }
        val backdropImg = ImageView(activity).apply {
            scaleType = ImageView.ScaleType.CENTER_CROP
            layoutParams = FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT)
        }
        val bd = video.backdrop?.trim().orEmpty()
        val backdropUrl = when {
            bd.startsWith("http://") || bd.startsWith("https://") -> bd
            bd.startsWith("/") -> "https://image.tmdb.org/t/p/w1280$bd"
            else -> null
        }
        if (backdropUrl != null) {
            Glide.with(backdropImg).load(backdropUrl).apply(RequestOptions().centerCrop().format(DecodeFormat.PREFER_RGB_565)).into(backdropImg)
        } else {
            val fallback = video.poster?.let { "/api/tv/poster/${encodePath(it)}?hd=1" } ?: "/api/tv/poster/${encodePath(video.path)}?hd=1"
            Glide.with(backdropImg).load(api.glideModel(fallback)).apply(RequestOptions().centerCrop().format(DecodeFormat.PREFER_RGB_565)).into(backdropImg)
        }
        val gradV = View(activity).apply {
            background = GradientDrawable(
                GradientDrawable.Orientation.TOP_BOTTOM,
                intArrayOf(Color.argb(60, 5, 7, 11), Color.argb(180, 5, 7, 11), Color.parseColor("#05070B"))
            )
            layoutParams = FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT)
        }
        val gradH = View(activity).apply {
            background = GradientDrawable(
                GradientDrawable.Orientation.LEFT_RIGHT,
                intArrayOf(Color.parseColor("#F005070B"), Color.argb(170, 5, 7, 11), Color.argb(40, 5, 7, 11))
            )
            layoutParams = FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT)
        }
        heroBox.addView(backdropImg)
        heroBox.addView(gradV)
        heroBox.addView(gradH)

        val headerOverlay = LinearLayout(activity).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.BOTTOM
            setPadding(dp(34), dp(24), dp(34), dp(18))
            layoutParams = FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT)
        }
        val posterImg = ImageView(activity).apply {
            scaleType = ImageView.ScaleType.FIT_CENTER
            background = GradientDrawable().apply {
                setColor(TvDesignTokens.BG_CARD)
                cornerRadius = dp(12).toFloat()
            }
            clipToOutline = true
            layoutParams = LinearLayout.LayoutParams(dp(124), dp(186)).apply { rightMargin = dp(24) }
        }
        val posterPath = video.poster?.let { "/api/tv/poster/${encodePath(it)}?hd=1" } ?: "/api/tv/poster/${encodePath(video.path)}?hd=1"
        Glide.with(posterImg)
            .load(api.glideModel(posterPath))
            .apply(RequestOptions().override(260, 390).format(DecodeFormat.PREFER_RGB_565).transform(FitCenter(), RoundedCorners(dp(12))).placeholder(R.drawable.poster_placeholder))
            .into(posterImg)

        val infoCol = LinearLayout(activity).apply {
            orientation = LinearLayout.VERTICAL
            layoutParams = LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f)
        }
        val eyebrow = TextView(activity).apply {
            text = video.collectionName?.takeIf { it.isNotBlank() }?.uppercase(Locale.ROOT) ?: "PELÍCULA"
            textSize = 11f
            setTextColor(Color.parseColor("#34D399"))
            setTypeface(typeface, Typeface.BOLD)
            setPadding(0, 0, 0, dp(4))
        }
        val titleTv = TextView(activity).apply {
            text = video.title
            textSize = 25f
            setTextColor(Color.WHITE)
            setTypeface(typeface, Typeface.BOLD)
            maxLines = 2
            ellipsize = TextUtils.TruncateAt.END
            setPadding(0, 0, 0, dp(6))
        }
        val pillsRow = LinearLayout(activity).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
            setPadding(0, 0, 0, dp(6))
        }
        val detailPills = mutableListOf<Pair<String, String>>()
        video.voteAverage?.takeIf { it > 0.0 }?.let { detailPills += String.format(Locale.US, "★ %.1f", it) to "gold" }
        video.year?.takeIf { it.isNotBlank() }?.let { detailPills += it to "cyan" }
        video.resolution?.takeIf { it.isNotBlank() }?.let { detailPills += it.uppercase(Locale.ROOT) to "emerald" }
        if (video.durationSeconds > 60) {
            val mins = video.durationSeconds / 60
            val durStr = if (mins >= 60) "${mins / 60}h ${mins % 60}m" else "${mins}m"
            detailPills += durStr to "slate"
        }
        video.country?.takeIf { it.isNotBlank() }?.let { detailPills += it.split(",").first().trim() to "cyan" }
        detailPills.take(5).forEach { (txt, tone) ->
            pillsRow.addView(makeFrostPill(txt, tone = tone))
        }

        val metaTv = TextView(activity).apply {
            text = if (video.genres.isNotEmpty()) video.genres.take(4).joinToString("  ·  ") else "Biblioteca local"
            textSize = 13f
            setTextColor(Color.parseColor("#CBD5E1"))
            setPadding(0, 0, 0, dp(14))
        }

        val btnRow = LinearLayout(activity).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
        }
        var selectedAudioTrack: Int? = null
        var audioTracks: List<AudioTrack> = emptyList()
        var audioPos = -1

        val playBtn = TextView(activity).apply {
            text = if (video.progressSeconds > 0) "▶ Reanudar" else "▶ Reproducir"
            textSize = 14f
            setTextColor(Color.parseColor("#05070B"))
            setTypeface(typeface, Typeface.BOLD)
            isFocusable = true
            isFocusableInTouchMode = true
            setPadding(dp(22), dp(11), dp(22), dp(11))
            background = heroBtnDrawable(primary = true, focused = false)
            setOnFocusChangeListener { v, focused ->
                v.animate().scaleX(if (focused) 1.05f else 1.0f).scaleY(if (focused) 1.05f else 1.0f).setDuration(130).setInterpolator(DecelerateInterpolator()).start()
                v.background = heroBtnDrawable(primary = true, focused = focused)
            }
            setOnClickListener {
                dlg.dismiss()
                activity.play(video, video.progressSeconds, audioTrack = selectedAudioTrack)
            }
            layoutParams = LinearLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT).apply {
                rightMargin = dp(10)
            }
        }
        btnRow.addView(playBtn)

        val audioBtn = TextView(activity).apply {
            text = "🔊 Audio: Auto"
            textSize = 13.5f
            setTextColor(Color.WHITE)
            setTypeface(typeface, Typeface.BOLD)
            isFocusable = true
            isFocusableInTouchMode = true
            setPadding(dp(18), dp(11), dp(18), dp(11))
            background = heroBtnDrawable(primary = false, focused = false)
            setOnFocusChangeListener { v, focused ->
                v.animate().scaleX(if (focused) 1.05f else 1.0f).scaleY(if (focused) 1.05f else 1.0f).setDuration(130).setInterpolator(DecelerateInterpolator()).start()
                v.background = heroBtnDrawable(primary = false, focused = focused)
            }
            setOnClickListener {
                if (audioTracks.isEmpty()) {
                    Toast.makeText(activity, "Solo 1 pista de audio o cargando pistas…", Toast.LENGTH_SHORT).show()
                    return@setOnClickListener
                }
                audioPos = if (audioPos + 1 >= audioTracks.size) -1 else audioPos + 1
                if (audioPos < 0) {
                    selectedAudioTrack = null
                    text = if (audioTracks.size > 1) "🔊 Audio: Auto (${audioTracks.size})" else "🔊 Audio: Auto"
                } else {
                    val trk = audioTracks[audioPos]
                    selectedAudioTrack = trk.index
                    val shortLbl = trk.title.take(22) + if (trk.title.length > 22) "…" else ""
                    text = "🔊 $shortLbl"
                }
            }
            layoutParams = LinearLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT).apply {
                rightMargin = dp(10)
            }
        }
        btnRow.addView(audioBtn)
        if (video.id > 0) {
            executor.execute {
                val tracks = api.getMediaTracks(video.id)
                if (tracks.isNotEmpty()) {
                    activity.runOnUiThread {
                        audioTracks = tracks
                        if (selectedAudioTrack == null && tracks.size > 1) {
                            audioBtn.text = "🔊 Audio: Auto (${tracks.size})"
                        }
                    }
                }
            }
        }

        val wlKey = watchlistKeyFor(video)
        var inWl = isInWatchlist(video)
        val wlBtn = TextView(activity).apply {
            text = if (inWl) "✓ En Por ver" else "+ Por ver"
            textSize = 13.5f
            setTextColor(if (inWl) Color.parseColor("#FDE68A") else Color.WHITE)
            setTypeface(typeface, Typeface.BOLD)
            isFocusable = true
            isFocusableInTouchMode = true
            setPadding(dp(18), dp(11), dp(18), dp(11))
            background = heroBtnDrawable(primary = false, focused = false)
            setOnFocusChangeListener { v, focused ->
                v.animate().scaleX(if (focused) 1.05f else 1.0f).scaleY(if (focused) 1.05f else 1.0f).setDuration(130).setInterpolator(DecelerateInterpolator()).start()
                v.background = heroBtnDrawable(primary = false, focused = focused)
            }
            setOnClickListener {
                executor.execute {
                    val res = runCatching { api.toggleWatchlist(wlKey, video.path) }.getOrNull()
                    if (res != null) {
                        inWl = res
                        if (res) watchlistKeys.add(wlKey) else watchlistKeys.remove(wlKey)
                        activity.runOnUiThread {
                            text = if (inWl) "✓ En Por ver" else "+ Por ver"
                            setTextColor(if (inWl) Color.parseColor("#FDE68A") else Color.WHITE)
                            Toast.makeText(activity, if (inWl) "Añadido a Por ver" else "Quitado de Por ver", Toast.LENGTH_SHORT).show()
                            if (currentSection == "watchlist") renderVideoGrid()
                        }
                    }
                }
            }
            layoutParams = LinearLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT).apply {
                rightMargin = dp(10)
            }
        }
        btnRow.addView(wlBtn)

        if (video.progressSeconds > 0) {
            val restartBtn = TextView(activity).apply {
                text = "↺ Desde el inicio"
                textSize = 13.5f
                setTextColor(Color.WHITE)
                setTypeface(typeface, Typeface.BOLD)
                isFocusable = true
                isFocusableInTouchMode = true
                setPadding(dp(18), dp(11), dp(18), dp(11))
                background = heroBtnDrawable(primary = false, focused = false)
                setOnFocusChangeListener { v, focused ->
                    v.animate().scaleX(if (focused) 1.05f else 1.0f).scaleY(if (focused) 1.05f else 1.0f).setDuration(130).setInterpolator(DecelerateInterpolator()).start()
                    v.background = heroBtnDrawable(primary = false, focused = focused)
                }
                setOnClickListener {
                    dlg.dismiss()
                    activity.play(video, 0L, audioTrack = selectedAudioTrack)
                }
                layoutParams = LinearLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT).apply {
                    rightMargin = dp(10)
                }
            }
            btnRow.addView(restartBtn)
        }

        val closeBtn = TextView(activity).apply {
            text = "Cerrar"
            textSize = 13.5f
            setTextColor(Color.parseColor("#E2E8F0"))
            setTypeface(typeface, Typeface.BOLD)
            isFocusable = true
            isFocusableInTouchMode = true
            setPadding(dp(18), dp(11), dp(18), dp(11))
            background = heroBtnDrawable(primary = false, focused = false)
            setOnFocusChangeListener { v, focused ->
                v.animate().scaleX(if (focused) 1.05f else 1.0f).scaleY(if (focused) 1.05f else 1.0f).setDuration(130).setInterpolator(DecelerateInterpolator()).start()
                v.background = heroBtnDrawable(primary = false, focused = focused)
            }
            setOnClickListener { dlg.dismiss() }
        }
        btnRow.addView(closeBtn)

        infoCol.addView(eyebrow)
        infoCol.addView(titleTv)
        if (detailPills.isNotEmpty()) infoCol.addView(pillsRow)
        infoCol.addView(metaTv)
        infoCol.addView(btnRow)
        headerOverlay.addView(posterImg)
        headerOverlay.addView(infoCol)
        heroBox.addView(headerOverlay)
        root.addView(heroBox)

        val body = LinearLayout(activity).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(34), dp(10), dp(34), dp(32))
        }
        val frostCard = LinearLayout(activity).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(20), dp(18), dp(20), dp(18))
            background = GradientDrawable().apply {
                setColor(Color.parseColor("#CC0B1220"))
                cornerRadius = dp(16).toFloat()
                setStroke(dp(1), Color.parseColor("#29FFFFFF"))
            }
            layoutParams = LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.WRAP_CONTENT
            ).apply {
                bottomMargin = dp(20)
            }
        }
        val overviewText = video.overview?.takeIf { it.isNotBlank() } ?: "Sin sinopsis disponible para este título."
        frostCard.addView(TextView(activity).apply {
            text = overviewText
            textSize = 14.5f
            setTextColor(Color.parseColor("#E5E7EB"))
            setLineSpacing(dp(4).toFloat(), 1.0f)
            setPadding(0, 0, 0, if (!video.director.isNullOrBlank() || !video.cast.isNullOrBlank()) dp(12) else 0)
        })
        if (!video.director.isNullOrBlank()) {
            frostCard.addView(TextView(activity).apply {
                text = "Dirección: ${video.director}"
                textSize = 13f
                setTextColor(Color.parseColor("#9CA3AF"))
                setPadding(0, 0, 0, if (!video.cast.isNullOrBlank()) dp(4) else 0)
            })
        }
        if (!video.cast.isNullOrBlank()) {
            frostCard.addView(TextView(activity).apply {
                text = "Reparto: ${video.cast}"
                textSize = 13f
                setTextColor(Color.parseColor("#9CA3AF"))
                maxLines = 2
                ellipsize = TextUtils.TruncateAt.END
            })
        }
        body.addView(frostCard)

        val similarTitle = TextView(activity).apply {
            text = "Títulos similares"
            textSize = 16.5f
            setTextColor(Color.WHITE)
            setTypeface(typeface, Typeface.BOLD)
            setPadding(0, dp(6), 0, dp(10))
            visibility = View.GONE
        }
        val similarScroll = HorizontalScrollView(activity).apply {
            isHorizontalScrollBarEnabled = false
            visibility = View.GONE
        }
        val similarRow = LinearLayout(activity).apply {
            orientation = LinearLayout.HORIZONTAL
            setPadding(0, dp(4), dp(12), dp(8))
        }
        similarScroll.addView(similarRow)
        body.addView(similarTitle)
        body.addView(similarScroll)
        root.addView(body)
        scroll.addView(root)
        dlg.setContentView(scroll)
        dlg.show()
        playBtn.requestFocus()

        executor.execute {
            val sims = runCatching { api.similarVideos(video.id, kidMode = quickKidMode) }.getOrDefault(emptyList())
            if (sims.isEmpty()) return@execute
            mainHandler.post {
                if (!dlg.isShowing) return@post
                similarTitle.visibility = View.VISIBLE
                similarScroll.visibility = View.VISIBLE
                sims.take(12).forEach { sim ->
                    val card = LinearLayout(activity).apply {
                        orientation = LinearLayout.VERTICAL
                        isFocusable = true
                        isFocusableInTouchMode = true
                        setPadding(dp(4), dp(4), dp(4), dp(6))
                        layoutParams = LinearLayout.LayoutParams(dp(122), ViewGroup.LayoutParams.WRAP_CONTENT).apply {
                            rightMargin = dp(10)
                        }
                        background = cardBorderDrawable(Color.TRANSPARENT, Color.WHITE, focused = false)
                        setOnFocusChangeListener { v, focused ->
                            v.animate().scaleX(if (focused) 1.06f else 1.0f).scaleY(if (focused) 1.06f else 1.0f).setDuration(140).start()
                            v.background = cardBorderDrawable(Color.TRANSPARENT, Color.WHITE, focused = focused)
                        }
                        setOnClickListener {
                            dlg.dismiss()
                            if (sim.kind == "series") SeriesDetailActivity.launch(activity, sim)
                            else showMovieDetailDialog(sim)
                        }
                    }
                    val img = ImageView(activity).apply {
                        scaleType = ImageView.ScaleType.FIT_CENTER
                        background = GradientDrawable().apply {
                            setColor(TvDesignTokens.BG_CARD)
                            cornerRadius = dp(10).toFloat()
                        }
                        clipToOutline = true
                        layoutParams = LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, dp(183))
                    }
                    val p = sim.poster?.let { "/api/tv/poster/${encodePath(it)}?hd=1" } ?: "/api/tv/poster/${encodePath(sim.path)}?hd=1"
                    Glide.with(img).load(api.glideModel(p)).apply(
                        RequestOptions().override(220, 330).format(DecodeFormat.PREFER_RGB_565).transform(FitCenter(), RoundedCorners(dp(10))).placeholder(R.drawable.poster_placeholder)
                    ).into(img)
                    val tv = TextView(activity).apply {
                        text = sim.title
                        textSize = 12f
                        setTextColor(Color.WHITE)
                        setTypeface(typeface, Typeface.BOLD)
                        maxLines = 1
                        ellipsize = TextUtils.TruncateAt.END
                        setPadding(dp(2), dp(6), dp(2), 0)
                    }
                    card.addView(img)
                    card.addView(tv)
                    similarRow.addView(card)
                }
            }
        }
    }

    // =========================================================================
    // ADAPTER DE CUADRÍCULA VERTICAL (SOPORTA HEADERS ANCHOS + TARJETAS EN GRID)
    // =========================================================================
    private inner class CatalogGridAdapter(
        private val isSearchGrid: Boolean
    ) : RecyclerView.Adapter<RecyclerView.ViewHolder>() {

        private val cells = mutableListOf<TvGridCell>()

        fun submitAll(newCells: List<TvGridCell>) {
            cells.clear()
            cells.addAll(newCells)
            notifyDataSetChanged()
        }

        fun appendCells(moreCells: List<TvGridCell>) {
            if (moreCells.isEmpty()) return
            val start = cells.size
            cells.addAll(moreCells)
            notifyItemRangeInserted(start, moreCells.size)
        }

        fun isFullWidthSpan(position: Int): Boolean {
            if (isSearchGrid) return false
            val cell = cells.getOrNull(position) ?: return false
            return when (cell) {
                is TvGridCell.VideoHeroHeader,
                is TvGridCell.ContinueWatchingStrip,
                is TvGridCell.MusicMixesHeader,
                is TvGridCell.CineMixesHeader,
                is TvGridCell.SectionTitleSpan -> true
                else -> false
            }
        }

        override fun getItemCount(): Int = cells.size

        override fun getItemViewType(position: Int): Int = when (cells[position]) {
            is TvGridCell.VideoHeroHeader -> 0
            is TvGridCell.ContinueWatchingStrip -> 1
            is TvGridCell.MusicMixesHeader -> 2
            is TvGridCell.SectionTitleSpan -> 3
            is TvGridCell.VideoCardCell -> 4
            is TvGridCell.MusicTrackCell -> 5
            is TvGridCell.PlaylistCardCell -> 6
            is TvGridCell.CineMixesHeader -> 7
        }

        override fun onCreateViewHolder(parent: ViewGroup, viewType: Int): RecyclerView.ViewHolder {
            return when (viewType) {
                0 -> createVideoHeroHolder(parent)
                1 -> createContinueStripHolder(parent)
                2 -> createMusicMixesHolder(parent)
                3 -> createSectionTitleHolder(parent)
                4 -> createVideoCardHolder(parent)
                5 -> createMusicTrackHolder(parent)
                7 -> createCineMixesHolder(parent)
                else -> createPlaylistCardHolder(parent)
            }
        }

        override fun onBindViewHolder(holder: RecyclerView.ViewHolder, position: Int) {
            when (val cell = cells[position]) {
                is TvGridCell.VideoHeroHeader -> bindVideoHero(holder as VideoHeroHolder, cell)
                is TvGridCell.ContinueWatchingStrip -> bindContinueStrip(holder as ContinueStripHolder, cell)
                is TvGridCell.MusicMixesHeader -> bindMusicMixes(holder as MusicMixesHolder, cell)
                is TvGridCell.SectionTitleSpan -> bindSectionTitle(holder as SectionTitleHolder, cell)
                is TvGridCell.VideoCardCell -> bindVideoCard(holder as VideoCardHolder, cell)
                is TvGridCell.MusicTrackCell -> bindMusicTrack(holder as MusicTrackHolder, cell)
                is TvGridCell.PlaylistCardCell -> bindPlaylistCard(holder as PlaylistCardHolder, cell)
                is TvGridCell.CineMixesHeader -> bindCineMixes(holder as CineMixesHolder, cell)
            }
        }

        override fun onViewRecycled(holder: RecyclerView.ViewHolder) {
            when (holder) {
                is VideoCardHolder -> Glide.with(holder.poster).clear(holder.poster)
                is MusicTrackHolder -> Glide.with(holder.cover).clear(holder.cover)
            }
            super.onViewRecycled(holder)
        }
    }

    // -------------------------------------------------------------------------
    // VIEW HOLDERS DE LA CUADRÍCULA VERTICAL
    // -------------------------------------------------------------------------
    private class VideoHeroHolder(
        view: View,
        val backdrop: ImageView,
        val badge: TextView,
        val title: TextView,
        val pillsRow: LinearLayout,
        val meta: TextView,
        val subtitle: TextView,
        val playBtn: TextView,
        val infoBtn: TextView,
        val randomBtn: TextView
    ) : RecyclerView.ViewHolder(view)

    private class ContinueStripHolder(
        view: View,
        val horizontalRecycler: RecyclerView
    ) : RecyclerView.ViewHolder(view)

    private class MusicMixesHolder(
        view: View,
        val headerSubtitle: TextView,
        val cardsRow: LinearLayout
    ) : RecyclerView.ViewHolder(view)

    private class CineMixesHolder(
        view: View,
        val headerTitle: TextView,
        val cardsRow: LinearLayout
    ) : RecyclerView.ViewHolder(view)

    private class SectionTitleHolder(
        view: View,
        val dot: View,
        val title: TextView,
        val count: TextView
    ) : RecyclerView.ViewHolder(view)

    private class VideoCardHolder(
        view: View,
        val posterFrame: FrameLayout,
        val poster: ImageView,
        val badge: TextView,
        val progress: ProgressBar,
        val title: TextView,
        val meta: TextView
    ) : RecyclerView.ViewHolder(view)

    private class MusicTrackHolder(
        view: View,
        val cover: ImageView,
        val title: TextView,
        val artist: TextView,
        val album: TextView
    ) : RecyclerView.ViewHolder(view)

    private class PlaylistCardHolder(
        view: View,
        val cover: ImageView,
        val title: TextView,
        val count: TextView
    ) : RecyclerView.ViewHolder(view)

    private fun createVideoHeroHolder(parent: ViewGroup): VideoHeroHolder {
        val card = FrameLayout(parent.context).apply {
            layoutParams = RecyclerView.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT,
                dp(370)
            ).apply {
                setMargins(dp(4), dp(2), dp(4), dp(14))
            }
            background = GradientDrawable().apply {
                setColor(Color.parseColor("#05070B"))
                cornerRadius = dp(18).toFloat()
            }
            clipToOutline = true
            clipChildren = true
            clipToPadding = true
        }

        val frostBorderOverlay = View(parent.context).apply {
            layoutParams = FrameLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.MATCH_PARENT
            )
            background = GradientDrawable().apply {
                setColor(Color.TRANSPARENT)
                cornerRadius = dp(18).toFloat()
                setStroke(dp(1), Color.parseColor("#3834D399"))
            }
        }

        val backdrop = ImageView(parent.context).apply {
            scaleType = ImageView.ScaleType.CENTER_CROP
            layoutParams = FrameLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.MATCH_PARENT
            )
            alpha = 0.86f
        }

        val gradientH = View(parent.context).apply {
            layoutParams = FrameLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.MATCH_PARENT
            )
            background = GradientDrawable(
                GradientDrawable.Orientation.LEFT_RIGHT,
                intArrayOf(
                    Color.parseColor("#FA05070B"),
                    Color.parseColor("#CC06181A"),
                    Color.parseColor("#1F05070B")
                )
            )
        }

        val gradientV = View(parent.context).apply {
            layoutParams = FrameLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.MATCH_PARENT
            )
            background = GradientDrawable(
                GradientDrawable.Orientation.BOTTOM_TOP,
                intArrayOf(
                    Color.parseColor("#FA05070B"),
                    Color.parseColor("#6605070B"),
                    Color.TRANSPARENT
                )
            )
        }

        val content = LinearLayout(parent.context).apply {
            orientation = LinearLayout.VERTICAL
            gravity = Gravity.BOTTOM
            setPadding(dp(26), dp(20), dp(260), dp(22))
            layoutParams = FrameLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.MATCH_PARENT
            )
        }

        val badge = TextView(parent.context).apply {
            textSize = 10.5f
            letterSpacing = 0.14f
            setTextColor(Color.parseColor("#6EE7B7"))
            setTypeface(typeface, Typeface.BOLD)
            setPadding(dp(10), dp(4), dp(10), dp(4))
            background = GradientDrawable().apply {
                setColor(Color.parseColor("#2E10B981"))
                cornerRadius = dp(12).toFloat()
                setStroke(dp(1), Color.parseColor("#6634D399"))
            }
            layoutParams = LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.WRAP_CONTENT,
                ViewGroup.LayoutParams.WRAP_CONTENT
            ).apply { bottomMargin = dp(4) }
        }
        val title = TextView(parent.context).apply {
            textSize = 32f
            setTextColor(Color.WHITE)
            setTypeface(typeface, Typeface.BOLD)
            maxLines = 2
            ellipsize = TextUtils.TruncateAt.END
            setPadding(0, dp(2), 0, dp(6))
        }
        val pillsRow = LinearLayout(parent.context).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
            setPadding(0, 0, 0, dp(5))
        }
        val meta = TextView(parent.context).apply {
            textSize = 12.5f
            setTextColor(Color.parseColor("#CBD5E1"))
            setTypeface(typeface, Typeface.BOLD)
            maxLines = 1
            ellipsize = TextUtils.TruncateAt.END
            setPadding(0, 0, 0, dp(6))
        }
        val subtitle = TextView(parent.context).apply {
            textSize = 13f
            setTextColor(Color.parseColor("#9CA3AF"))
            maxLines = 2
            ellipsize = TextUtils.TruncateAt.END
            setPadding(0, 0, 0, dp(14))
        }

        val btnRow = LinearLayout(parent.context).apply {
            orientation = LinearLayout.HORIZONTAL
        }

        fun makeBtn(primary: Boolean): TextView = TextView(parent.context).apply {
            textSize = 13f
            setTextColor(if (primary) Color.parseColor("#05070B") else Color.WHITE)
            setTypeface(typeface, Typeface.BOLD)
            isFocusable = true
            isFocusableInTouchMode = true
            setPadding(dp(18), dp(9), dp(18), dp(9))
            background = heroBtnDrawable(primary, focused = false)
            layoutParams = LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.WRAP_CONTENT,
                ViewGroup.LayoutParams.WRAP_CONTENT
            ).apply { rightMargin = dp(10) }
            setOnFocusChangeListener { v, focused ->
                v.animate().scaleX(if (focused) 1.06f else 1.0f).scaleY(if (focused) 1.06f else 1.0f).setDuration(130).setInterpolator(DecelerateInterpolator()).start()
                v.background = heroBtnDrawable(primary, focused)
                setTextColor(if (primary) Color.parseColor("#05070B") else Color.WHITE)
            }
        }

        val playBtn = makeBtn(primary = true)
        val infoBtn = makeBtn(primary = false)
        val randomBtn = makeBtn(primary = false)
        btnRow.addView(playBtn)
        btnRow.addView(infoBtn)
        btnRow.addView(randomBtn)

        content.addView(badge)
        content.addView(title)
        content.addView(pillsRow)
        content.addView(meta)
        content.addView(subtitle)
        content.addView(btnRow)

        card.addView(backdrop)
        card.addView(gradientH)
        card.addView(gradientV)
        card.addView(frostBorderOverlay)
        card.addView(content)
        return VideoHeroHolder(card, backdrop, badge, title, pillsRow, meta, subtitle, playBtn, infoBtn, randomBtn)
    }

    private fun bindVideoHero(holder: VideoHeroHolder, cell: TvGridCell.VideoHeroHeader) {
        val video = cell.featured
        holder.pillsRow.removeAllViews()
        if (video == null) {
            holder.pillsRow.visibility = View.GONE
            holder.badge.text = cell.sectionTitle.uppercase(Locale.ROOT)
            holder.title.text = "Sin resultados para este filtro"
            holder.meta.text = ""
            holder.subtitle.text = "Prueba quitando un filtro o cambiando el género en la barra superior."
            holder.playBtn.text = "Mostrar Todo"
            holder.playBtn.setOnClickListener {
                selectedVideoGenre = ""
                selectedVideoCountry = ""
                selectedVideoKind = ""
                selectedCineMix = null
                selectedVideoSort = "recent"
                rebuildFilterBar()
                renderVideoGrid()
            }
            holder.infoBtn.visibility = View.GONE
            holder.randomBtn.visibility = View.GONE
            return
        }
        holder.infoBtn.visibility = View.VISIBLE
        holder.randomBtn.visibility = View.VISIBLE
        holder.badge.text = if (video.kind == "series") "SERIE DESTACADA" else "PELÍCULA DESTACADA"
        holder.title.text = video.title
        updateAmbientBackdrop(video)

        val heroPills = mutableListOf<Pair<String, String>>()
        video.voteAverage?.takeIf { it > 0.0 }?.let { heroPills += String.format(Locale.US, "★ %.1f", it) to "gold" }
        video.year?.takeIf { it.isNotBlank() }?.let { heroPills += it to "cyan" }
        video.resolution?.takeIf { it.isNotBlank() }?.let { heroPills += it.uppercase(Locale.ROOT) to "emerald" }
        if (video.kind == "series") {
            if (video.seasonCount > 1 && video.episodeCount > 0) {
                heroPills += "${video.seasonCount} temp · ${video.episodeCount} eps" to "slate"
            } else if (video.episodeCount > 0) {
                heroPills += "${video.episodeCount} episodios" to "slate"
            }
        } else if (video.durationSeconds > 60) {
            val mins = video.durationSeconds / 60
            val durStr = if (mins >= 60) "${mins / 60}h ${mins % 60}m" else "${mins}m"
            heroPills += durStr to "slate"
        }
        video.country?.takeIf { it.isNotBlank() }?.let { heroPills += it.split(",").first().trim() to "cyan" }

        if (heroPills.isNotEmpty()) {
            holder.pillsRow.visibility = View.VISIBLE
            heroPills.take(5).forEach { (txt, tone) ->
                holder.pillsRow.addView(makeFrostPill(txt, tone = tone))
            }
        } else {
            holder.pillsRow.visibility = View.GONE
        }

        holder.meta.text = if (video.genres.isNotEmpty()) video.genres.take(4).joinToString("  ·  ") else ""
        holder.subtitle.text = video.overview?.takeIf { it.isNotBlank() } ?: cell.subtitle

        holder.playBtn.text = if (video.kind == "series") "Ver Temporadas" else if (video.progressSeconds > 0) "▶ Reanudar" else "▶ Reproducir"
        holder.playBtn.setOnClickListener {
            if (video.kind == "series") SeriesDetailActivity.launch(activity, video)
            else activity.play(video, video.progressSeconds)
        }
        holder.infoBtn.text = "ⓘ Más info"
        holder.infoBtn.setOnClickListener {
            if (video.kind == "series") SeriesDetailActivity.launch(activity, video)
            else showMovieDetailDialog(video)
        }
        holder.randomBtn.text = "Aleatorio"
        holder.randomBtn.setOnClickListener {
            val pick = allVideos.shuffled().firstOrNull() ?: return@setOnClickListener
            if (pick.kind == "series") SeriesDetailActivity.launch(activity, pick) else showMovieDetailDialog(pick)
        }

        val bd = video.backdrop?.trim().orEmpty()
        if (bd.startsWith("http://") || bd.startsWith("https://")) {
            Glide.with(holder.backdrop).load(bd).apply(RequestOptions().centerCrop().format(DecodeFormat.PREFER_RGB_565)).into(holder.backdrop)
        } else if (bd.startsWith("/")) {
            Glide.with(holder.backdrop).load("https://image.tmdb.org/t/p/w1280$bd").apply(RequestOptions().centerCrop().format(DecodeFormat.PREFER_RGB_565)).into(holder.backdrop)
        } else {
            val fallback = video.poster?.let { "/api/tv/poster/${encodePath(it)}?hd=1" }
                ?: "/api/tv/poster/${encodePath(video.path)}?hd=1"
            Glide.with(holder.backdrop)
                .load(api.glideModel(fallback))
                .apply(RequestOptions().centerCrop().format(DecodeFormat.PREFER_RGB_565).dontAnimate())
                .into(holder.backdrop)
        }
    }

    private fun createContinueStripHolder(parent: ViewGroup): ContinueStripHolder {
        val wrapper = LinearLayout(parent.context).apply {
            orientation = LinearLayout.VERTICAL
            layoutParams = RecyclerView.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.WRAP_CONTENT
            ).apply {
                setMargins(dp(6), 0, dp(6), dp(14))
            }
        }
        val title = TextView(parent.context).apply {
            text = "▶ Seguir viendo"
            textSize = 16.5f
            setTextColor(Color.WHITE)
            setTypeface(typeface, Typeface.BOLD)
            setPadding(dp(4), 0, dp(4), dp(8))
        }
        val rv = RecyclerView(parent.context).apply {
            layoutManager = LinearLayoutManager(parent.context, LinearLayoutManager.HORIZONTAL, false)
            itemAnimator = null
            isFocusable = false
        }
        wrapper.addView(title)
        wrapper.addView(rv)
        return ContinueStripHolder(wrapper, rv)
    }

    private fun bindContinueStrip(holder: ContinueStripHolder, cell: TvGridCell.ContinueWatchingStrip) {
        holder.horizontalRecycler.adapter = ContinueWatchingAdapter(cell.items)
    }

    private fun createCineMixesHolder(parent: ViewGroup): CineMixesHolder {
        val wrapper = LinearLayout(parent.context).apply {
            orientation = LinearLayout.VERTICAL
            layoutParams = RecyclerView.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.WRAP_CONTENT
            ).apply {
                setMargins(dp(6), dp(4), dp(6), dp(14))
            }
        }
        val headerTitle = TextView(parent.context).apply {
            text = "✨ Cine Mixes"
            textSize = 18f
            setTextColor(Color.WHITE)
            setTypeface(typeface, Typeface.BOLD)
            setPadding(dp(4), 0, 0, dp(8))
        }
        val hScroll = HorizontalScrollView(parent.context).apply {
            isHorizontalScrollBarEnabled = false
            clipChildren = false
            clipToPadding = false
            layoutParams = LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.WRAP_CONTENT
            )
        }
        val cardsRow = LinearLayout(parent.context).apply {
            orientation = LinearLayout.HORIZONTAL
            clipChildren = false
            clipToPadding = false
            setPadding(dp(6), dp(8), dp(12), dp(8))
            layoutParams = ViewGroup.LayoutParams(
                ViewGroup.LayoutParams.WRAP_CONTENT,
                ViewGroup.LayoutParams.WRAP_CONTENT
            )
        }
        hScroll.addView(cardsRow)
        wrapper.addView(headerTitle)
        wrapper.addView(hScroll)
        return CineMixesHolder(wrapper, headerTitle, cardsRow)
    }

    private fun bindCineMixes(holder: CineMixesHolder, cell: TvGridCell.CineMixesHeader) {
        holder.headerTitle.text = if (cell.genreLabel.isNotBlank()) "🎬 Subgéneros en ${cell.genreLabel}" else "✨ Cine Mixes"
        holder.cardsRow.removeAllViews()

        cell.mixes.forEach { mix ->
            val isActive = mix.id == cell.activeMixId
            val card = FrameLayout(holder.itemView.context).apply {
                isFocusable = true
                isFocusableInTouchMode = true
                layoutParams = LinearLayout.LayoutParams(dp(124), dp(178)).apply {
                    rightMargin = dp(12)
                }
                background = cardBorderDrawable(
                    Color.parseColor("#11131A"),
                    if (isActive) Color.parseColor("#10B981") else Color.parseColor("#2A2F3D"),
                    focused = false
                )
                setOnFocusChangeListener { v, focused ->
                    v.animate().scaleX(if (focused) 1.05f else 1.0f).scaleY(if (focused) 1.05f else 1.0f).setDuration(140).start()
                    v.background = cardBorderDrawable(
                        Color.parseColor("#11131A"),
                        if (isActive) Color.parseColor("#10B981") else Color.parseColor("#475569"),
                        focused = focused
                    )
                }
                setOnClickListener {
                    selectedCineMix = if (isActive) null else mix
                    rebuildFilterBar()
                    renderVideoGrid()
                }
            }

            val firstPoster = mix.items.firstOrNull { !it.poster.isNullOrBlank() }?.poster
            if (!firstPoster.isNullOrBlank()) {
                val img = ImageView(holder.itemView.context).apply {
                    scaleType = ImageView.ScaleType.CENTER_CROP
                    alpha = 0.78f
                    layoutParams = FrameLayout.LayoutParams(
                        ViewGroup.LayoutParams.MATCH_PARENT,
                        ViewGroup.LayoutParams.MATCH_PARENT
                    )
                }
                val url = "/api/tv/poster/${encodePath(firstPoster)}?hd=1"
                Glide.with(img)
                    .load(api.glideModel(url))
                    .apply(RequestOptions().override(260, 390).transform(CenterCrop(), RoundedCorners(dp(12))).format(DecodeFormat.PREFER_RGB_565))
                    .into(img)
                card.addView(img)
            }

            val overlay = LinearLayout(holder.itemView.context).apply {
                orientation = LinearLayout.VERTICAL
                gravity = Gravity.BOTTOM
                setPadding(dp(10), dp(10), dp(10), dp(10))
                layoutParams = FrameLayout.LayoutParams(
                    ViewGroup.LayoutParams.MATCH_PARENT,
                    ViewGroup.LayoutParams.MATCH_PARENT
                )
                background = GradientDrawable(
                    GradientDrawable.Orientation.TOP_BOTTOM,
                    intArrayOf(Color.argb(40, 0, 0, 0), Color.argb(230, 5, 7, 11))
                )
            }
            val badge = TextView(holder.itemView.context).apply {
                text = "${mix.icon} ${mix.count}"
                textSize = 10.5f
                setTextColor(Color.parseColor("#34D399"))
                setTypeface(typeface, Typeface.BOLD)
            }
            val title = TextView(holder.itemView.context).apply {
                text = mix.title
                textSize = 13f
                setTextColor(Color.WHITE)
                setTypeface(typeface, Typeface.BOLD)
                maxLines = 2
                ellipsize = TextUtils.TruncateAt.END
            }
            overlay.addView(badge)
            overlay.addView(title)
            card.addView(overlay)
            holder.cardsRow.addView(card)
        }
    }

    private fun createMusicMixesHolder(parent: ViewGroup): MusicMixesHolder {
        val wrapper = LinearLayout(parent.context).apply {
            orientation = LinearLayout.VERTICAL
            layoutParams = RecyclerView.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.WRAP_CONTENT
            ).apply {
                setMargins(dp(6), dp(4), dp(6), dp(12))
            }
        }
        val headerTitle = TextView(parent.context).apply {
            text = "🎧 Mixes Para Ti"
            textSize = 18f
            setTextColor(Color.WHITE)
            setTypeface(typeface, Typeface.BOLD)
        }
        val headerSub = TextView(parent.context).apply {
            textSize = 12.5f
            setTextColor(Color.parseColor("#9CA3AF"))
            setPadding(0, dp(2), 0, dp(10))
        }
        val cardsRow = LinearLayout(parent.context).apply {
            orientation = LinearLayout.HORIZONTAL
            layoutParams = LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.WRAP_CONTENT
            )
        }
        wrapper.addView(headerTitle)
        wrapper.addView(headerSub)
        wrapper.addView(cardsRow)
        return MusicMixesHolder(wrapper, headerSub, cardsRow)
    }

    private fun bindMusicMixes(holder: MusicMixesHolder, cell: TvGridCell.MusicMixesHeader) {
        val totalFmt = String.format(Locale.US, "%,d", cell.totalTracks)
        holder.headerSubtitle.text = "${cell.activeFilterLabel} · $totalFmt canciones indexadas en tu servidor"
        holder.cardsRow.removeAllViews()

        cell.mixes.forEachIndexed { idx, mix ->
            val card = LinearLayout(holder.itemView.context).apply {
                orientation = LinearLayout.VERTICAL
                gravity = Gravity.BOTTOM
                isFocusable = true
                isFocusableInTouchMode = true
                layoutParams = LinearLayout.LayoutParams(0, dp(112), 1f).apply {
                    if (idx < cell.mixes.size - 1) rightMargin = dp(12)
                }
                setPadding(dp(14), dp(12), dp(14), dp(12))
            }
            val emoji = TextView(holder.itemView.context).apply {
                text = mix.emoji
                textSize = 22f
                setPadding(0, 0, 0, dp(4))
            }
            val title = TextView(holder.itemView.context).apply {
                text = mix.title
                textSize = 15f
                setTextColor(Color.WHITE)
                setTypeface(typeface, Typeface.BOLD)
                maxLines = 1
            }
            val sub = TextView(holder.itemView.context).apply {
                text = mix.subtitle
                textSize = 11f
                setTextColor(Color.parseColor("#D1D5DB"))
                maxLines = 1
                ellipsize = TextUtils.TruncateAt.END
            }
            card.addView(emoji)
            card.addView(title)
            card.addView(sub)

            fun mixBg(focused: Boolean) = GradientDrawable(
                GradientDrawable.Orientation.TL_BR,
                intArrayOf(mix.gradientStart, mix.gradientEnd)
            ).apply {
                cornerRadius = dp(14).toFloat()
                setStroke(if (focused) dp(3) else dp(1), if (focused) mix.accentColor else Color.parseColor("#26FFFFFF"))
            }

            card.background = mixBg(false)
            card.setOnFocusChangeListener { v, focused ->
                v.scaleX = if (focused) 1.04f else 1.0f
                v.scaleY = if (focused) 1.04f else 1.0f
                v.background = mixBg(focused)
            }
            card.setOnClickListener {
                if (loadedMusicTracks.isNotEmpty()) {
                    val queue = when (mix.id) {
                        "favs" -> loadedMusicTracks.take(80)
                        "chill" -> loadedMusicTracks.reversed().take(80)
                        else -> loadedMusicTracks.shuffled().take(100)
                    }
                    activity.playAudio(queue.first(), queue)
                }
            }
            holder.cardsRow.addView(card)
        }
    }

    private fun createSectionTitleHolder(parent: ViewGroup): SectionTitleHolder {
        val row = LinearLayout(parent.context).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
            setPadding(dp(6), dp(8), dp(6), dp(10))
            layoutParams = RecyclerView.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.WRAP_CONTENT
            )
        }
        val dot = View(parent.context).apply {
            layoutParams = LinearLayout.LayoutParams(dp(5), dp(18)).apply { rightMargin = dp(10) }
            background = GradientDrawable().apply {
                setColor(Color.parseColor("#10B981"))
                cornerRadius = dp(3).toFloat()
            }
        }
        val title = TextView(parent.context).apply {
            textSize = 17f
            setTextColor(Color.WHITE)
            setTypeface(typeface, Typeface.BOLD)
        }
        val count = TextView(parent.context).apply {
            textSize = 12.5f
            setTextColor(Color.parseColor("#9CA3AF"))
            setPadding(dp(12), 0, 0, 0)
        }
        row.addView(dot)
        row.addView(title)
        row.addView(count)
        return SectionTitleHolder(row, dot, title, count)
    }

    private fun bindSectionTitle(holder: SectionTitleHolder, cell: TvGridCell.SectionTitleSpan) {
        (holder.dot.background as? GradientDrawable)?.setColor(cell.accentColor)
        holder.title.text = cell.title
        holder.count.text = cell.countLabel
    }

    private fun createVideoCardHolder(parent: ViewGroup): VideoCardHolder {
        val root = LinearLayout(parent.context).apply {
            orientation = LinearLayout.VERTICAL
            isFocusable = true
            isFocusableInTouchMode = true
            layoutParams = RecyclerView.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.WRAP_CONTENT
            ).apply {
                setMargins(dp(7), dp(7), dp(7), dp(12))
            }
            setPadding(dp(2), dp(2), dp(2), dp(4))
        }

        val posterFrame = FrameLayout(parent.context).apply {
            layoutParams = LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, dp(212))
            setPadding(dp(2), dp(2), dp(2), dp(2))
            clipToOutline = true
        }
        val poster = ImageView(parent.context).apply {
            scaleType = ImageView.ScaleType.FIT_CENTER
            layoutParams = FrameLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.MATCH_PARENT
            )
        }
        val badge = TextView(parent.context).apply {
            textSize = 9.5f
            setTextColor(Color.WHITE)
            setTypeface(typeface, Typeface.BOLD)
            setPadding(dp(6), dp(2), dp(6), dp(2))
            layoutParams = FrameLayout.LayoutParams(
                ViewGroup.LayoutParams.WRAP_CONTENT,
                ViewGroup.LayoutParams.WRAP_CONTENT,
                Gravity.TOP or Gravity.END
            ).apply { setMargins(dp(6), dp(6), dp(6), dp(6)) }
        }
        val progress = ProgressBar(parent.context, null, android.R.attr.progressBarStyleHorizontal).apply {
            max = 100
            progressDrawable = GradientDrawable().apply {
                setColor(Color.parseColor("#10B981"))
            }
            visibility = View.GONE
            layoutParams = FrameLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT,
                dp(4),
                Gravity.BOTTOM
            ).apply { setMargins(dp(4), 0, dp(4), dp(4)) }
        }
        posterFrame.addView(poster)
        posterFrame.addView(badge)
        posterFrame.addView(progress)

        val title = TextView(parent.context).apply {
            textSize = 12.5f
            setTextColor(Color.WHITE)
            setTypeface(typeface, Typeface.BOLD)
            maxLines = 1
            ellipsize = TextUtils.TruncateAt.END
            setPadding(dp(4), dp(7), dp(4), dp(1))
        }
        val meta = TextView(parent.context).apply {
            textSize = 11f
            setTextColor(Color.parseColor("#9CA3AF"))
            maxLines = 1
            ellipsize = TextUtils.TruncateAt.END
            setPadding(dp(4), 0, dp(4), 0)
        }

        root.addView(posterFrame)
        root.addView(title)
        root.addView(meta)
        return VideoCardHolder(root, posterFrame, poster, badge, progress, title, meta)
    }

    private fun bindVideoCard(holder: VideoCardHolder, cell: TvGridCell.VideoCardCell) {
        val video = cell.video
        holder.title.text = video.title
        holder.meta.text = when {
            video.kind == "series" && video.episodeCount > 0 -> "${video.episodeCount} eps · ${video.year ?: "Serie"}"
            !video.year.isNullOrBlank() -> "${video.year} · ${video.genres.firstOrNull() ?: "Película"}"
            else -> video.genres.firstOrNull() ?: if (video.kind == "series") "Serie" else "Película"
        }

        val badgeLabel = when {
            video.kind == "series" -> "SERIE"
            video.voteAverage != null && video.voteAverage > 0.0 -> String.format(Locale.US, "★ %.1f", video.voteAverage)
            else -> video.year ?: "HD"
        }
        holder.badge.text = badgeLabel
        holder.badge.background = GradientDrawable().apply {
            setColor(Color.parseColor("#BF0B1220"))
            cornerRadius = dp(8).toFloat()
            setStroke(dp(1), Color.parseColor("#52FFFFFF"))
        }

        if (video.progressSeconds > 0 && video.durationSeconds > 0) {
            val pct = ((video.progressSeconds * 100L) / video.durationSeconds).toInt().coerceIn(5, 100)
            holder.progress.progress = pct
            holder.progress.visibility = View.VISIBLE
        } else if (video.progressSeconds > 0) {
            holder.progress.progress = 30
            holder.progress.visibility = View.VISIBLE
        } else {
            holder.progress.visibility = View.GONE
        }

        holder.itemView.background = null
        holder.itemView.elevation = 0f
        holder.posterFrame.background = cardBorderDrawable(TvDesignTokens.BG_CARD, TvDesignTokens.ACCENT_EMERALD, focused = false)
        holder.itemView.setOnFocusChangeListener { v, focused ->
            v.animate()
                .scaleX(if (focused) 1.06f else 1.0f)
                .scaleY(if (focused) 1.06f else 1.0f)
                .setDuration(140)
                .setInterpolator(DecelerateInterpolator())
                .start()
            v.elevation = if (focused) dp(16).toFloat() else 0f
            holder.posterFrame.background = cardBorderDrawable(TvDesignTokens.BG_CARD, TvDesignTokens.ACCENT_EMERALD, focused = focused)
            holder.title.setTextColor(if (focused) TvDesignTokens.ACCENT_EMERALD else Color.WHITE)
            if (focused) updateAmbientBackdrop(video)
        }

        val path = video.poster?.let { "/api/tv/poster/${encodePath(it)}?hd=1" }
            ?: "/api/tv/poster/${encodePath(video.path)}?hd=1"
        Glide.with(holder.poster)
            .load(api.glideModel(path))
            .apply(
                RequestOptions()
                    .override(260, 390)
                    .format(DecodeFormat.PREFER_RGB_565)
                    .transform(FitCenter(), RoundedCorners(dp(12)))
                    .dontAnimate()
                    .placeholder(R.drawable.poster_placeholder)
                    .error(R.drawable.poster_placeholder)
            )
            .into(holder.poster)

        holder.itemView.setOnClickListener {
            if (video.kind == "series") SeriesDetailActivity.launch(activity, video)
            else showMovieDetailDialog(video)
        }
    }

    private fun createMusicTrackHolder(parent: ViewGroup): MusicTrackHolder {
        val root = LinearLayout(parent.context).apply {
            orientation = LinearLayout.VERTICAL
            isFocusable = true
            isFocusableInTouchMode = true
            layoutParams = RecyclerView.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.WRAP_CONTENT
            ).apply {
                setMargins(dp(6), dp(6), dp(6), dp(10))
            }
            setPadding(dp(5), dp(5), dp(5), dp(8))
        }

        val cover = ImageView(parent.context).apply {
            scaleType = ImageView.ScaleType.CENTER_CROP
            layoutParams = LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, dp(138))
        }
        val title = TextView(parent.context).apply {
            textSize = 12.5f
            setTextColor(Color.WHITE)
            setTypeface(typeface, Typeface.BOLD)
            maxLines = 1
            ellipsize = TextUtils.TruncateAt.END
            setPadding(dp(4), dp(6), dp(4), dp(1))
        }
        val artist = TextView(parent.context).apply {
            textSize = 11f
            setTextColor(Color.parseColor("#38BDF8"))
            maxLines = 1
            ellipsize = TextUtils.TruncateAt.END
            setPadding(dp(4), 0, dp(4), 0)
        }
        val album = TextView(parent.context).apply {
            textSize = 10f
            setTextColor(Color.parseColor("#9CA3AF"))
            maxLines = 1
            ellipsize = TextUtils.TruncateAt.END
            setPadding(dp(4), 0, dp(4), 0)
        }

        root.addView(cover)
        root.addView(title)
        root.addView(artist)
        root.addView(album)
        return MusicTrackHolder(root, cover, title, artist, album)
    }

    private fun bindMusicTrack(holder: MusicTrackHolder, cell: TvGridCell.MusicTrackCell) {
        val track = cell.track
        holder.title.text = track.title
        holder.artist.text = track.artist
        holder.album.text = track.album

        holder.itemView.background = cardBorderDrawable(Color.parseColor("#0D131F"), cell.accentColor, focused = false)
        holder.itemView.setOnFocusChangeListener { v, focused ->
            v.scaleX = if (focused) 1.05f else 1.0f
            v.scaleY = if (focused) 1.05f else 1.0f
            v.background = cardBorderDrawable(Color.parseColor("#162032"), cell.accentColor, focused = focused)
        }

        val coverPath = when {
            track.cover.isNotBlank() -> track.cover
            track.path.isNotBlank() -> "/api/tv/music/cover/${encodePath(track.path)}"
            else -> ""
        }
        if (coverPath.isNotBlank()) {
            Glide.with(holder.cover)
                .load(api.glideModel(coverPath))
                .apply(
                    RequestOptions()
                        .override(160, 160)
                        .format(DecodeFormat.PREFER_RGB_565)
                        .diskCacheStrategy(com.bumptech.glide.load.engine.DiskCacheStrategy.ALL)
                        .transform(CenterCrop(), RoundedCorners(dp(10)))
                        .dontAnimate()
                        .placeholder(R.drawable.poster_placeholder)
                        .error(R.drawable.poster_placeholder)
                )
                .into(holder.cover)
        } else {
            holder.cover.setImageResource(R.drawable.poster_placeholder)
        }

        holder.itemView.setOnClickListener {
            val queueWindow = if (loadedMusicTracks.isNotEmpty()) {
                val idx = loadedMusicTracks.indexOfFirst { it.id == track.id }.coerceAtLeast(0)
                val from = (idx - 10).coerceAtLeast(0)
                val to = (idx + 90).coerceAtMost(loadedMusicTracks.size)
                loadedMusicTracks.subList(from, to).toList()
            } else {
                listOf(track)
            }
            activity.playAudio(track, queueWindow)
        }
    }

    private fun createPlaylistCardHolder(parent: ViewGroup): PlaylistCardHolder {
        val root = LinearLayout(parent.context).apply {
            orientation = LinearLayout.VERTICAL
            isFocusable = true
            isFocusableInTouchMode = true
            layoutParams = RecyclerView.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.WRAP_CONTENT
            ).apply {
                setMargins(dp(6), dp(6), dp(6), dp(10))
            }
            setPadding(dp(6), dp(6), dp(6), dp(10))
            background = cardBorderDrawable(Color.parseColor("#0D131F"), Color.parseColor("#F59E0B"), focused = false)
            setOnFocusChangeListener { v, focused ->
                v.scaleX = if (focused) 1.05f else 1.0f
                v.scaleY = if (focused) 1.05f else 1.0f
                v.background = cardBorderDrawable(Color.parseColor("#1F2937"), Color.parseColor("#F59E0B"), focused = focused)
            }
        }
        val cover = ImageView(parent.context).apply {
            scaleType = ImageView.ScaleType.CENTER_CROP
            layoutParams = LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, dp(138))
        }
        val title = TextView(parent.context).apply {
            textSize = 13.5f
            setTextColor(Color.WHITE)
            setTypeface(typeface, Typeface.BOLD)
            maxLines = 1
            ellipsize = TextUtils.TruncateAt.END
            setPadding(dp(4), dp(8), dp(4), dp(2))
        }
        val count = TextView(parent.context).apply {
            textSize = 11.5f
            setTextColor(Color.parseColor("#FBBF24"))
            setPadding(dp(4), 0, dp(4), 0)
        }
        root.addView(cover)
        root.addView(title)
        root.addView(count)
        return PlaylistCardHolder(root, cover, title, count)
    }

    private fun bindPlaylistCard(holder: PlaylistCardHolder, cell: TvGridCell.PlaylistCardCell) {
        val pl = cell.playlist
        holder.title.text = "📋 ${pl.name}"
        holder.count.text = "${pl.trackCount} canciones"

        if (!pl.cover.isNullOrBlank()) {
            Glide.with(holder.cover)
                .load(api.glideModel(pl.cover))
                .apply(
                    RequestOptions()
                        .override(200, 200)
                        .format(DecodeFormat.PREFER_RGB_565)
                        .transform(CenterCrop(), RoundedCorners(dp(10)))
                        .dontAnimate()
                        .placeholder(R.drawable.poster_placeholder)
                        .error(R.drawable.poster_placeholder)
                )
                .into(holder.cover)
        } else {
            holder.cover.setImageResource(R.drawable.poster_placeholder)
        }

        holder.itemView.setOnClickListener {
            selectedPlaylistId = pl.id
            selectedPlaylistName = pl.name
            currentSection = "music"
            updateSidebarSelection()
            rebuildFilterBar()
            resetAndLoadMusicFirstPage()
        }
    }

    // -------------------------------------------------------------------------
    // ADAPTER HORIZONTAL DE "SEGUIR VIENDO" (16:9 CON PLAY Y BARRA VERDE)
    // -------------------------------------------------------------------------
    private inner class ContinueWatchingAdapter(
        private val items: List<TvVideo>
    ) : RecyclerView.Adapter<ContinueWatchingAdapter.Holder>() {

        inner class Holder(
            view: View,
            val thumb: ImageView,
            val progress: ProgressBar,
            val title: TextView,
            val status: TextView
        ) : RecyclerView.ViewHolder(view)

        override fun getItemCount(): Int = items.size

        override fun onCreateViewHolder(parent: ViewGroup, viewType: Int): Holder {
            val root = LinearLayout(parent.context).apply {
                orientation = LinearLayout.VERTICAL
                isFocusable = true
                isFocusableInTouchMode = true
                layoutParams = RecyclerView.LayoutParams(dp(148), ViewGroup.LayoutParams.WRAP_CONTENT).apply {
                    rightMargin = dp(12)
                }
                setPadding(dp(4), dp(4), dp(4), dp(8))
                background = cardBorderDrawable(Color.parseColor("#0D131F"), TvDesignTokens.ACCENT_PRIMARY, focused = false)
                setOnFocusChangeListener { v, focused ->
                    v.animate().scaleX(if (focused) 1.06f else 1.0f).scaleY(if (focused) 1.06f else 1.0f).setDuration(140).setInterpolator(DecelerateInterpolator()).start()
                    v.background = cardBorderDrawable(Color.parseColor("#111A2E"), TvDesignTokens.ACCENT_EMERALD, focused = focused)
                }
            }

            val thumbFrame = FrameLayout(parent.context).apply {
                layoutParams = LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, dp(212))
                background = GradientDrawable().apply {
                    setColor(TvDesignTokens.BG_CARD)
                    cornerRadius = dp(10).toFloat()
                }
                clipToOutline = true
            }
            val thumb = ImageView(parent.context).apply {
                scaleType = ImageView.ScaleType.FIT_CENTER
                layoutParams = FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT)
            }
            val playBadge = TextView(parent.context).apply {
                text = "▶"
                textSize = 15f
                setTextColor(Color.WHITE)
                gravity = Gravity.CENTER
                layoutParams = FrameLayout.LayoutParams(dp(36), dp(36), Gravity.CENTER)
                background = GradientDrawable().apply {
                    shape = GradientDrawable.OVAL
                    setColor(Color.parseColor("#CC050505"))
                    setStroke(dp(2), Color.parseColor("#10B981"))
                }
            }
            val progressBar = ProgressBar(parent.context, null, android.R.attr.progressBarStyleHorizontal).apply {
                max = 100
                layoutParams = FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, dp(5), Gravity.BOTTOM)
                progressDrawable = GradientDrawable().apply { setColor(Color.parseColor("#10B981")) }
            }
            thumbFrame.addView(thumb)
            thumbFrame.addView(playBadge)
            thumbFrame.addView(progressBar)

            val title = TextView(parent.context).apply {
                textSize = 12.5f
                setTextColor(Color.WHITE)
                setTypeface(typeface, Typeface.BOLD)
                maxLines = 1
                ellipsize = TextUtils.TruncateAt.END
                setPadding(dp(6), dp(6), dp(6), dp(1))
            }
            val status = TextView(parent.context).apply {
                textSize = 11f
                setTextColor(Color.parseColor("#10B981"))
                maxLines = 1
                setPadding(dp(6), 0, dp(6), 0)
            }

            root.addView(thumbFrame)
            root.addView(title)
            root.addView(status)
            return Holder(root, thumb, progressBar, title, status)
        }

        override fun onBindViewHolder(holder: Holder, position: Int) {
            val item = items[position]
            holder.title.text = item.title
            val pct = if (item.durationSeconds > 0) {
                ((item.progressSeconds * 100) / item.durationSeconds).toInt().coerceIn(3, 98)
            } else 15
            holder.progress.progress = pct
            val minsLeft = ((item.durationSeconds - item.progressSeconds).coerceAtLeast(0) / 60)
            holder.status.text = if (minsLeft > 0) "$pct% visto · faltan ${minsLeft}m" else "$pct% visto"

            val posterPath = item.poster?.let { "/api/tv/poster/${encodePath(it)}" }
                ?: "/api/tv/poster/${encodePath(item.path)}"
            Glide.with(holder.thumb)
                .load(api.glideModel(posterPath))
                .apply(
                    RequestOptions()
                        .override(260, 390)
                        .format(DecodeFormat.PREFER_RGB_565)
                        .transform(FitCenter(), RoundedCorners(dp(10)))
                        .dontAnimate()
                        .placeholder(R.drawable.poster_placeholder)
                        .error(R.drawable.poster_placeholder)
                )
                .into(holder.thumb)

            holder.itemView.setOnClickListener {
                if (item.kind == "series") SeriesDetailActivity.launch(activity, item)
                else activity.play(item, item.progressSeconds)
            }
        }
    }

    // =========================================================================
    // HELPERS VISUALES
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
                setColor(Color.parseColor("#10B981"))
                setStroke(dp(2), Color.WHITE)
            } else {
                setColor(Color.parseColor("#131B2E"))
                setStroke(dp(1), Color.parseColor("#1E293B"))
            }
        }
    }

    private fun makeFrostPill(text: String, tone: String = "slate"): TextView {
        val (textHex, fillHex, strokeHex) = when (tone) {
            "gold" -> Triple("#FDE68A", "#38F59E0B", "#88FBBF24")
            "emerald" -> Triple("#6EE7B7", "#3810B981", "#8834D399")
            "cyan" -> Triple("#A5F3FC", "#3006B6D4", "#7022D3EE")
            else -> Triple("#F1F5F9", "#28FFFFFF", "#4DFFFFFF")
        }
        return TextView(activity).apply {
            this.text = text
            textSize = 11.5f
            setTypeface(typeface, Typeface.BOLD)
            setTextColor(Color.parseColor(textHex))
            setPadding(dp(10), dp(4), dp(10), dp(4))
            background = GradientDrawable().apply {
                setColor(Color.parseColor(fillHex))
                cornerRadius = dp(14).toFloat()
                setStroke(dp(1), Color.parseColor(strokeHex))
            }
            layoutParams = LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.WRAP_CONTENT,
                ViewGroup.LayoutParams.WRAP_CONTENT
            ).apply {
                rightMargin = dp(7)
            }
        }
    }

    private fun heroBtnDrawable(primary: Boolean, focused: Boolean): GradientDrawable {
        return GradientDrawable().apply {
            cornerRadius = dp(10).toFloat()
            if (primary) {
                setColor(Color.parseColor(if (focused) "#34D399" else "#FFFFFF"))
                if (focused) setStroke(dp(3), Color.WHITE)
            } else {
                setColor(Color.parseColor(if (focused) "#4510B981" else "#CC1E293B"))
                setStroke(dp(if (focused) 2 else 1), Color.parseColor(if (focused) "#34D399" else "#33FFFFFF"))
            }
        }
    }

    private fun cardBorderDrawable(bgColor: Int, borderColor: Int, focused: Boolean): GradientDrawable {
        return GradientDrawable().apply {
            setColor(bgColor)
            cornerRadius = dp(12).toFloat()
            if (focused) {
                setStroke(dp(3), borderColor)
            } else if (bgColor != Color.TRANSPARENT) {
                setStroke(dp(1), Color.parseColor("#1F2937"))
            }
        }
    }

    private fun encodePath(path: String): String = path.trim('/').split('/').joinToString("/") {
        URLEncoder.encode(it, "UTF-8").replace("+", "%20")
    }
}
