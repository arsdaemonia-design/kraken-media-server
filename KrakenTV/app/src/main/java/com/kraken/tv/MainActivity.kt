package com.kraken.tv

import android.annotation.SuppressLint
import android.app.AlertDialog
import android.app.UiModeManager
import android.content.BroadcastReceiver
import android.content.ClipData
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.content.pm.PackageManager
import android.content.res.Configuration
import android.graphics.Color
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.text.InputType
import android.util.Base64
import android.view.KeyEvent
import android.view.ViewGroup
import android.webkit.CookieManager
import android.webkit.JavascriptInterface
import android.webkit.JsPromptResult
import android.webkit.JsResult
import android.webkit.ServiceWorkerClient
import android.webkit.ServiceWorkerController
import android.webkit.WebChromeClient
import android.webkit.WebResourceRequest
import android.webkit.WebResourceResponse
import android.webkit.WebSettings
import android.webkit.WebView
import android.webkit.WebViewClient
import android.widget.EditText
import android.widget.FrameLayout
import android.widget.Toast
import androidx.activity.result.contract.ActivityResultContracts
import androidx.core.content.FileProvider
import androidx.fragment.app.FragmentActivity
import org.json.JSONObject
import java.io.File
import java.util.concurrent.Executors

class MainActivity : FragmentActivity() {
    private val loginLauncher = registerForActivityResult(ActivityResultContracts.StartActivityForResult()) { result ->
        if (result.resultCode == RESULT_OK) loadPreferredInterface() else finish()
    }
    private val playerLauncher = registerForActivityResult(ActivityResultContracts.StartActivityForResult()) {
        nativeHome?.refreshContinueWatching()
        // Al volver de ExoPlayer en móvil/tablet, refrescar progreso "Seguir viendo" y episodio actual
        webView?.evaluateJavascript(
            "if (typeof clearHeroCache === 'function') { clearHeroCache(); } if (typeof cargarLib === 'function' && window.currentLibrary === 'video') { cargarLib(); }",
            null
        )
    }
    private val executor = Executors.newSingleThreadExecutor()
    private val offlineDownloadExecutor = Executors.newFixedThreadPool(2)
    private var webView: WebView? = null
    private var nativeHome: NativeTvHomeController? = null
    private var loadedServerUrl: String = ""

    private fun isTelevision(): Boolean {
        return BuildConfig.IS_TV_FLAVOR
    }

    private fun interceptOfflineRequest(request: WebResourceRequest?): WebResourceResponse? {
        if (isTelevision() || request == null) return null
        val reqUrl = request.url?.toString().orEmpty()
        val offlineHeader = request.requestHeaders?.get("X-Kraken-Offline-Only")
            ?: request.requestHeaders?.get("x-kraken-offline-only")
        val offlineOnly = KrakenOfflineManager.isOfflineOnly(this) || offlineHeader == "1"

        if (reqUrl.contains("/descargas/") || reqUrl.contains("/caratula/")) {
            if (request.method.equals("OPTIONS", ignoreCase = true)) {
                val preflightHeaders = mapOf(
                    "Access-Control-Allow-Origin" to "*",
                    "Access-Control-Allow-Methods" to "GET, HEAD, OPTIONS",
                    "Access-Control-Allow-Headers" to "Range, Authorization, Content-Type, X-Kraken-Offline-Only",
                    "Access-Control-Max-Age" to "86400"
                )
                return WebResourceResponse("text/plain", "utf-8", 204, "No Content", preflightHeaders, java.io.ByteArrayInputStream(ByteArray(0)))
            }
            if (!offlineOnly && reqUrl.contains("_retry=1")) return null
            val rangeHeader = request.requestHeaders?.get("Range")
                ?: request.requestHeaders?.get("range")
            val localResp = KrakenOfflineManager.buildWebResourceResponse(this, reqUrl, rangeHeader, request.method ?: "GET")
            if (localResp != null) return localResp
            if (offlineOnly) return KrakenOfflineManager.buildOfflineBlockedResponse()
        } else if (offlineOnly && (reqUrl.contains("/stream/") || reqUrl.contains("/api/hls/") || reqUrl.contains("/hls/"))) {
            return KrakenOfflineManager.buildOfflineBlockedResponse()
        }
        return null
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val root = FrameLayout(this).apply {
            id = R.id.main_container
            setBackgroundColor(Color.parseColor("#050505"))
        }
        setContentView(root)

        if (!isTelevision()) {
            KrakenDownloadQueue.progressListener = { json ->
                runOnUiThread {
                    webView?.evaluateJavascript(
                        "window._onNativeBatchProgress && window._onNativeBatchProgress(JSON.parse(${org.json.JSONObject.quote(json)}));",
                        null
                    )
                }
            }
            val filter = IntentFilter(KrakenAudioForegroundService.ACTION_MEDIA_CMD)
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
                registerReceiver(mediaCmdReceiver, filter, Context.RECEIVER_NOT_EXPORTED)
                if (checkSelfPermission(android.Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED) {
                    requestPermissions(arrayOf(android.Manifest.permission.POST_NOTIFICATIONS), 7702)
                }
            } else {
                @Suppress("DEPRECATION")
                registerReceiver(mediaCmdReceiver, filter)
            }
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.N) {
                runCatching {
                    ServiceWorkerController.getInstance().setServiceWorkerClient(object : ServiceWorkerClient() {
                        override fun shouldInterceptRequest(request: WebResourceRequest?): WebResourceResponse? {
                            interceptOfflineRequest(request)?.let { return it }
                            return super.shouldInterceptRequest(request)
                        }
                    })
                }
            }
        }

        val serverUrl = SessionStore.server(this)
        val token = SessionStore.token(this)
        if (serverUrl.isBlank() || (isTelevision() && token.isNullOrBlank())) {
            openLogin()
        } else {
            loadPreferredInterface()
        }
    }

    private fun loadPreferredInterface() {
        val serverUrl = SessionStore.server(this)
        val token = SessionStore.token(this)
        if (serverUrl.isBlank() || (isTelevision() && token.isNullOrBlank())) {
            openLogin()
            return
        }
        if (isTelevision()) {
            loadNativeTvInterface()
        } else {
            loadWebInterface()
        }
    }

    private fun loadNativeTvInterface() {
        webView?.destroy()
        webView = null
        val container = findViewById<FrameLayout>(R.id.main_container)
        val controller = NativeTvHomeController(this, container)
        nativeHome = controller
        controller.mount()
    }

    private fun openLogin() {
        loginLauncher.launch(Intent(this, LoginActivity::class.java))
    }

    @SuppressLint("SetJavaScriptEnabled")
    private fun loadWebInterface() {
        val base = SessionStore.server(this).trimEnd('/')
        if (base.isBlank()) {
            openLogin()
            return
        }

        val container = findViewById<FrameLayout>(R.id.main_container)
        if (webView == null) {
            val wv = WebView(this).apply {
                layoutParams = FrameLayout.LayoutParams(
                    ViewGroup.LayoutParams.MATCH_PARENT,
                    ViewGroup.LayoutParams.MATCH_PARENT
                )
                setBackgroundColor(Color.parseColor("#050505"))
                isFocusable = true
                isFocusableInTouchMode = true

                settings.apply {
                    javaScriptEnabled = true
                    domStorageEnabled = true
                    databaseEnabled = true
                    mediaPlaybackRequiresUserGesture = false
                    mixedContentMode = WebSettings.MIXED_CONTENT_ALWAYS_ALLOW
                    cacheMode = WebSettings.LOAD_DEFAULT
                    useWideViewPort = true
                    loadWithOverviewMode = isTelevision()
                    userAgentString = if (isTelevision()) {
                        "$userAgentString KrakenTV/5.0.2"
                    } else {
                        "$userAgentString KrakenMobile/5.0.2"
                    }
                }

                CookieManager.getInstance().setAcceptCookie(true)
                CookieManager.getInstance().setAcceptThirdPartyCookies(this, true)

                addJavascriptInterface(KrakenTvBridge(), if (isTelevision()) "KrakenTV" else "KrakenMobile")

                webViewClient = object : WebViewClient() {
                    override fun onPageStarted(view: WebView?, url: String?, favicon: android.graphics.Bitmap?) {
                        super.onPageStarted(view, url, favicon)
                        injectSessionAndTvMode(view)
                    }

                    override fun onPageFinished(view: WebView?, url: String?) {
                        super.onPageFinished(view, url)
                        injectSessionAndTvMode(view)
                    }

                    override fun shouldOverrideUrlLoading(view: WebView?, request: WebResourceRequest?): Boolean {
                        return false
                    }

                    override fun shouldInterceptRequest(view: WebView?, request: WebResourceRequest?): WebResourceResponse? {
                        interceptOfflineRequest(request)?.let { return it }
                        return super.shouldInterceptRequest(view, request)
                    }
                }

                webChromeClient = object : WebChromeClient() {
                    override fun onJsPrompt(
                        view: WebView?,
                        url: String?,
                        message: String?,
                        defaultValue: String?,
                        result: JsPromptResult?
                    ): Boolean {
                        if (isFinishing || isDestroyed) {
                            result?.cancel()
                            return true
                        }
                        val input = EditText(this@MainActivity).apply {
                            setText(defaultValue.orEmpty())
                            setTextColor(Color.WHITE)
                            setHintTextColor(Color.GRAY)
                            val msgLower = message.orEmpty().lowercase()
                            if (msgLower.contains("pin") || msgLower.contains("contraseña") || msgLower.contains("password")) {
                                inputType = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_VARIATION_PASSWORD
                            } else {
                                inputType = InputType.TYPE_CLASS_TEXT
                            }
                        }
                        AlertDialog.Builder(this@MainActivity)
                            .setTitle(if (isTelevision()) "Kraken TV" else "Kraken")
                            .setMessage(message.orEmpty())
                            .setView(input)
                            .setPositiveButton("Aceptar") { _, _ -> result?.confirm(input.text.toString()) }
                            .setNegativeButton("Cancelar") { _, _ -> result?.cancel() }
                            .setOnCancelListener { result?.cancel() }
                            .show()
                        input.requestFocus()
                        return true
                    }

                    override fun onJsConfirm(view: WebView?, url: String?, message: String?, result: JsResult?): Boolean {
                        if (isFinishing || isDestroyed) {
                            result?.cancel()
                            return true
                        }
                        AlertDialog.Builder(this@MainActivity)
                            .setTitle("Confirmar")
                            .setMessage(message.orEmpty())
                            .setPositiveButton("Sí") { _, _ -> result?.confirm() }
                            .setNegativeButton("No") { _, _ -> result?.cancel() }
                            .setOnCancelListener { result?.cancel() }
                            .show()
                        return true
                    }

                    override fun onJsAlert(view: WebView?, url: String?, message: String?, result: JsResult?): Boolean {
                        if (isFinishing || isDestroyed) {
                            result?.cancel()
                            return true
                        }
                        Toast.makeText(this@MainActivity, message.orEmpty(), Toast.LENGTH_LONG).show()
                        result?.confirm()
                        return true
                    }
                }
            }
            container.removeAllViews()
            container.addView(wv)
            webView = wv
        }

        if (loadedServerUrl != base) {
            loadedServerUrl = base
            webView?.loadUrl(base)
        } else {
            injectSessionAndTvMode(webView)
            webView?.reload()
        }
        webView?.requestFocus()
    }

    private fun injectSessionAndTvMode(view: WebView?) {
        view ?: return
        val token = SessionStore.token(this).orEmpty()
        val email = SessionStore.email(this).orEmpty()
        val pin = SessionStore.masterPin(this).orEmpty()

        val tokenJs = JSONObject.quote(token)
        val userObj = JSONObject().apply {
            put("email", email)
            put("username", email.substringBefore('@').ifBlank { "Usuario" })
        }.toString()
        val userJs = JSONObject.quote(userObj)
        val pinJs = JSONObject.quote(pin)

        val isTv = isTelevision()
        val tvFlagJs = if (isTv) "window.KRAKEN_TV_MODE = true;" else "window.KRAKEN_MOBILE_APP = true; window.KRAKEN_TV_MODE = false;"
        val tvActivateJs = if (isTv) "if (typeof window.activateKrakenTvMode === 'function') { window.activateKrakenTvMode(); }" else ""
        val nativeVQ = JSONObject.quote(SessionStore.videoQuality(this))
        val nativeAQ = JSONObject.quote(SessionStore.audioQuality(this))

        val script = """
            (function() {
                try {
                    $tvFlagJs
                    var nativeToken = $tokenJs;
                    if (nativeToken && nativeToken.length > 10) {
                        var currentToken = localStorage.getItem('kraken_auth_token');
                        if (currentToken !== nativeToken) {
                            localStorage.setItem('kraken_auth_token', nativeToken);
                            localStorage.setItem('kraken_user', $userJs);
                        }
                    }
                    var nativePin = $pinJs;
                    if (nativePin && nativePin.length > 0) {
                        sessionStorage.setItem('kraken_master_pin', nativePin);
                    }
                    var webVQ = localStorage.getItem('kraken_video_quality');
                    var webAQ = localStorage.getItem('kraken_audio_quality');
                    if (webVQ || webAQ) {
                        var nb = window.KrakenMobile || window.KrakenTV;
                        if (nb && typeof nb.syncNativeQualityPrefs === 'function') {
                            nb.syncNativeQualityPrefs(webVQ || 'original', webAQ || 'original');
                        }
                    } else {
                        if ($nativeVQ && $nativeVQ !== 'original') localStorage.setItem('kraken_video_quality', $nativeVQ);
                        if ($nativeAQ && $nativeAQ !== 'original') localStorage.setItem('kraken_audio_quality', $nativeAQ);
                    }
                    $tvActivateJs
                } catch (e) {
                    console.warn('KrakenTV bridge init error:', e);
                }
            })();
        """.trimIndent()
        view.evaluateJavascript(script, null)
    }

    inner class KrakenTvBridge {
        @JavascriptInterface
        fun isTvDevice(): Boolean = isTelevision()

        @JavascriptInterface
        fun playVideo(id: Int, title: String, path: String, startSeconds: Long) {
            runOnUiThread {
                val cleanTitle = title.ifBlank { path.substringAfterLast('/') }
                val localFile = KrakenOfflineManager.getLocalMediaFile(this@MainActivity, path)
                if (localFile != null) {
                    val intent = Intent(this@MainActivity, PlayerActivity::class.java)
                        .putExtra("url", Uri.fromFile(localFile).toString())
                        .putExtra("direct", true)
                        .putExtra("title", cleanTitle)
                        .putExtra("media_id", id)
                        .putExtra("path", path)
                        .putExtra("resume_seconds", startSeconds)
                        .putExtra("audio_mode", false)
                    playerLauncher.launch(intent)
                    return@runOnUiThread
                }
                if (!isTelevision() && KrakenOfflineManager.isOfflineOnly(this@MainActivity)) {
                    Toast.makeText(
                        this@MainActivity,
                        "Modo Offline activo: este video no está descargado",
                        Toast.LENGTH_SHORT
                    ).show()
                    return@runOnUiThread
                }
                val video = TvVideo(
                    id = id,
                    title = cleanTitle,
                    path = path,
                    poster = null,
                    category = "",
                    year = null,
                    adult = false,
                    progressSeconds = startSeconds
                )
                play(video, startSeconds)
            }
        }

        @JavascriptInterface
        fun saveOfflineUrl(mediaUrl: String, coverUrl: String): Boolean {
            return KrakenOfflineManager.downloadByUrls(this@MainActivity, mediaUrl, coverUrl)
        }

        @JavascriptInterface
        fun saveOfflineUrlAsync(reqId: String, mediaUrl: String, coverUrl: String) {
            saveOfflineUrlWithSizeAsync(reqId, mediaUrl, coverUrl, -1L)
        }

        @JavascriptInterface
        fun saveOfflineUrlWithSizeAsync(reqId: String, mediaUrl: String, coverUrl: String, expectedBytes: Long) {
            offlineDownloadExecutor.execute {
                val ok = runCatching {
                    KrakenOfflineManager.downloadByUrls(this@MainActivity, mediaUrl, coverUrl, expectedBytes)
                }.getOrDefault(false)
                val safeId = org.json.JSONObject.quote(reqId)
                runOnUiThread {
                    webView?.evaluateJavascript(
                        "window._resolveNativeOfflineSave && window._resolveNativeOfflineSave($safeId, $ok);",
                        null
                    )
                }
            }
        }

        @JavascriptInterface
        fun getNativeErrorLogs(): String = KrakenOfflineManager.readNativeLogs(this@MainActivity)

        @JavascriptInterface
        fun startOfflineBatch(batchId: String, label: String, tracksJson: String): Boolean {
            if (isTelevision()) return false
            val ok = KrakenDownloadQueue.enqueue(this@MainActivity, batchId, label, tracksJson)
            if (!ok) return false
            runCatching {
                val svc = Intent(this@MainActivity, KrakenDownloadForegroundService::class.java)
                    .setAction(KrakenDownloadForegroundService.ACTION_START)
                if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
                    startForegroundService(svc)
                } else {
                    startService(svc)
                }
            }
            return true
        }

        @JavascriptInterface
        fun cancelOfflineBatch(batchId: String): Boolean {
            KrakenDownloadQueue.cancel(this@MainActivity, batchId.ifBlank { "*" })
            return true
        }

        @JavascriptInterface
        fun getOfflineBatchState(): String = KrakenDownloadQueue.stateJson(this@MainActivity, true)

        @JavascriptInterface
        fun ackOfflineBatch(batchId: String): Boolean {
            KrakenDownloadQueue.ack(this@MainActivity, batchId)
            return true
        }

        @JavascriptInterface
        fun clearNativeErrorLogs(): Boolean = KrakenOfflineManager.clearNativeLogs(this@MainActivity)

        @JavascriptInterface
        fun inspectOfflineUrl(mediaUrl: String): String = KrakenOfflineManager.inspectTrack(this@MainActivity, mediaUrl)

        @JavascriptInterface
        fun getLocalPlaybackUrl(mediaUrlOrPath: String): String = if (isTelevision()) "" else KrakenOfflineManager.getLocalPlaybackUrl(this@MainActivity, mediaUrlOrPath)

        @JavascriptInterface
        fun verifyAndPurgeCorruptOffline(): String = KrakenOfflineManager.verifyAndPurgeCorrupt(this@MainActivity)

        @JavascriptInterface
        fun removeOfflineUrl(mediaUrl: String): Boolean {
            return KrakenOfflineManager.removeByUrlOrPath(this@MainActivity, mediaUrl)
        }

        @JavascriptInterface
        fun isOfflineUrl(mediaUrl: String): Boolean {
            val rel = KrakenOfflineManager.extractRelPathFromUrl(mediaUrl)
            return KrakenOfflineManager.getLocalMediaFile(this@MainActivity, rel) != null
        }

        @JavascriptInterface
        fun listOfflineFiles(): String {
            return KrakenOfflineManager.listIndexJson(this@MainActivity)
        }

        @JavascriptInterface
        fun clearAllOffline(): Boolean {
            return KrakenOfflineManager.clearAllOffline(this@MainActivity)
        }

        @JavascriptInterface
        fun setOfflineMode(enabled: Boolean) {
            if (!isTelevision()) {
                KrakenOfflineManager.setOfflineOnly(this@MainActivity, enabled)
            }
        }

        @JavascriptInterface
        fun isOfflineMode(): Boolean {
            return if (isTelevision()) false else KrakenOfflineManager.isOfflineOnly(this@MainActivity)
        }

        @JavascriptInterface
        fun updateAudioPlaybackState(isPlaying: Boolean, title: String, artist: String) {
            updateAudioPlaybackStateWithCover(isPlaying, title, artist, "", "")
        }

        @JavascriptInterface
        fun updateAudioPlaybackStateWithCover(
            isPlaying: Boolean,
            title: String,
            artist: String,
            coverUrl: String,
            relPath: String
        ) {
            if (isTelevision()) return
            val svcIntent = Intent(this@MainActivity, KrakenAudioForegroundService::class.java).apply {
                action = KrakenAudioForegroundService.ACTION_UPDATE
                putExtra(KrakenAudioForegroundService.EXTRA_IS_PLAYING, isPlaying)
                putExtra(KrakenAudioForegroundService.EXTRA_TITLE, title)
                putExtra(KrakenAudioForegroundService.EXTRA_ARTIST, artist)
                putExtra(KrakenAudioForegroundService.EXTRA_COVER_URL, coverUrl)
                putExtra(KrakenAudioForegroundService.EXTRA_REL_PATH, relPath)
            }
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
                startForegroundService(svcIntent)
            } else {
                startService(svcIntent)
            }
        }

        @JavascriptInterface
        fun openSeries(seriesPath: String, title: String, id: Int) {
            runOnUiThread {
                val video = TvVideo(
                    id = id,
                    title = title,
                    path = seriesPath,
                    poster = null,
                    category = "Series",
                    year = null,
                    adult = false,
                    kind = "series"
                )
                SeriesDetailActivity.launch(this@MainActivity, video)
            }
        }

        @JavascriptInterface
        fun onAuthSuccess(token: String, email: String, username: String) {
            val server = SessionStore.server(this@MainActivity)
            val identity = email.ifBlank { username }
            if (token.isNotBlank() && server.isNotBlank()) {
                SessionStore.saveLogin(this@MainActivity, server, identity, token)
                runOnUiThread {
                    TvRadarManager.setListener(radarListener)
                }
            }
        }

        @JavascriptInterface
        fun setMasterPin(pin: String) {
            SessionStore.saveMasterPin(this@MainActivity, pin.takeIf { it.isNotBlank() })
        }

        @JavascriptInterface
        fun syncNativeQualityPrefs(videoQuality: String, audioQuality: String) {
            SessionStore.saveVideoQuality(this@MainActivity, videoQuality)
            SessionStore.saveAudioQuality(this@MainActivity, audioQuality)
        }

        @JavascriptInterface
        fun changeServer() {
            runOnUiThread {
                SessionStore.clear(this@MainActivity)
                loadedServerUrl = ""
                openLogin()
            }
        }

        @JavascriptInterface
        fun shareImageBase64(dataUrlOrBase64: String, fileName: String, title: String, text: String): Boolean {
            return runCatching {
                val b64 = dataUrlOrBase64.substringAfter("base64,", dataUrlOrBase64)
                val bytes = Base64.decode(b64, Base64.DEFAULT)
                if (bytes.isEmpty()) return false
                val dir = File(cacheDir, "shared").apply { if (!exists()) mkdirs() }
                dir.listFiles()?.sortedByDescending { it.lastModified() }?.drop(10)?.forEach { it.delete() }
                val cleanName = fileName.replace(Regex("[^A-Za-z0-9._-]"), "_").ifBlank { "kraken_story.jpg" }
                val outFile = File(dir, "${System.currentTimeMillis()}_$cleanName")
                outFile.writeBytes(bytes)
                val uri = FileProvider.getUriForFile(this@MainActivity, "${packageName}.fileprovider", outFile)
                runOnUiThread {
                    val shareIntent = Intent(Intent.ACTION_SEND).apply {
                        type = "image/jpeg"
                        putExtra(Intent.EXTRA_STREAM, uri)
                        if (title.isNotBlank()) putExtra(Intent.EXTRA_SUBJECT, title)
                        if (text.isNotBlank()) putExtra(Intent.EXTRA_TEXT, text)
                        clipData = ClipData.newRawUri(title.ifBlank { "Kraken" }, uri)
                        addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
                    }
                    startActivity(Intent.createChooser(shareIntent, title.ifBlank { "Compartir Historia" }))
                }
                true
            }.getOrDefault(false)
        }

        @JavascriptInterface
        fun shareText(title: String, text: String, url: String): Boolean {
            return runCatching {
                val body = listOf(text.trim(), url.trim()).filter { it.isNotBlank() }.joinToString(" ")
                if (body.isBlank()) return false
                runOnUiThread {
                    val shareIntent = Intent(Intent.ACTION_SEND).apply {
                        type = "text/plain"
                        if (title.isNotBlank()) putExtra(Intent.EXTRA_SUBJECT, title)
                        putExtra(Intent.EXTRA_TEXT, body)
                    }
                    startActivity(Intent.createChooser(shareIntent, title.ifBlank { "Compartir canción" }))
                }
                true
            }.getOrDefault(false)
        }

        @JavascriptInterface
        fun logout() {
            this@MainActivity.logout()
        }
    }

    override fun onKeyDown(keyCode: Int, event: KeyEvent?): Boolean {
        if (keyCode == KeyEvent.KEYCODE_BACK) {
            if (nativeHome?.handleBackPress() == true) {
                return true
            }
            val wv = webView
            if (wv != null) {
                val backScript = """
                    (function() {
                        var incWp = document.getElementById('incoming-watch-party-modal');
                        if (incWp) {
                            incWp.remove();
                            return 'HANDLED';
                        }
                        var wpModal = document.getElementById('watch-party-invite-modal');
                        if (wpModal) {
                            wpModal.remove();
                            return 'HANDLED';
                        }
                        var roomsModal = document.getElementById('cinema-rooms-modal');
                        if (roomsModal) {
                            roomsModal.remove();
                            return 'HANDLED';
                        }
                        var settingsModal = document.getElementById('kraken-settings-modal');
                        if (settingsModal && typeof closeKrakenSettingsModal === 'function') {
                            closeKrakenSettingsModal();
                            return 'HANDLED';
                        }
                        var viewPlayer = document.getElementById('view-player');
                        if (viewPlayer && !viewPlayer.classList.contains('hidden') && typeof exitVideoMode === 'function') {
                            exitVideoMode();
                            return 'HANDLED';
                        }
                        var fp = document.getElementById('fullscreen-player');
                        if (fp && !fp.classList.contains('hidden') && !fp.classList.contains('translate-y-full') && typeof closeFullScreenPlayer === 'function') {
                            closeFullScreenPlayer();
                            return 'HANDLED';
                        }
                        var qp = document.getElementById('queue-panel');
                        if (qp && !qp.classList.contains('hidden')) {
                            qp.classList.add('hidden');
                            return 'HANDLED';
                        }
                        var storyModal = document.getElementById('story-card-modal');
                        if (storyModal && !storyModal.classList.contains('hidden') && typeof closeStoryCardModal === 'function') {
                            closeStoryCardModal();
                            return 'HANDLED';
                        }
                        var shareModal = document.getElementById('share-modal');
                        if (shareModal && !shareModal.classList.contains('hidden') && typeof closeShareModal === 'function') {
                            closeShareModal();
                            return 'HANDLED';
                        }
                        var collModal = document.getElementById('collection-modal');
                        if (collModal && typeof closeCollectionModal === 'function') {
                            closeCollectionModal();
                            return 'HANDLED';
                        }
                        var trModal = document.getElementById('krk-trailer-modal');
                        if (trModal && !trModal.classList.contains('hidden') && typeof closeTrailerModal === 'function') {
                            closeTrailerModal();
                            return 'HANDLED';
                        }
                        var rModal = document.getElementById('krk-video-roulette-modal');
                        if (rModal && !rModal.classList.contains('hidden') && typeof closeVideoRouletteModal === 'function') {
                            closeVideoRouletteModal();
                            return 'HANDLED';
                        }
                        var synModal = document.getElementById('krk-video-synapse-modal');
                        if (synModal && !synModal.classList.contains('hidden')) {
                            synModal.classList.add('hidden');
                            return 'HANDLED';
                        }
                        var krkMenu = document.getElementById('kraken-menu-overlay');
                        if (krkMenu) {
                            krkMenu.remove();
                            return 'HANDLED';
                        }
                        var modal = document.getElementById('hero-info-modal');
                        if (modal && !modal.classList.contains('hidden') && typeof closeHeroInfoModal === 'function') {
                            closeHeroInfoModal();
                            return 'HANDLED';
                        }
                        var inlineHost = document.getElementById('video-info-inline-host');
                        if (inlineHost && !inlineHost.classList.contains('hidden') && typeof closeInlineVideoInfo === 'function') {
                            closeInlineVideoInfo();
                            return 'HANDLED';
                        }
                        var sb = document.getElementById('main-sidebar');
                        if (sb && !sb.classList.contains('-translate-x-full') && typeof closeSidebar === 'function') {
                            closeSidebar();
                            return 'HANDLED';
                        }
                        var openCat = document.querySelector('[data-category-menu]:not(.hidden)');
                        if (openCat && typeof hideDropdownByType === 'function') {
                            hideDropdownByType('category');
                            return 'HANDLED';
                        }
                        var openGen = document.querySelector('[data-genre-menu]:not(.hidden)');
                        if (openGen && typeof hideDropdownByType === 'function') {
                            hideDropdownByType('genre');
                            return 'HANDLED';
                        }
                        if (typeof currentView !== 'undefined' && currentView === 'artist' && typeof renderLib === 'function') {
                            currentView = 'library';
                            renderLib();
                            return 'HANDLED';
                        }
                        if (typeof window.currentPath === 'string' && window.currentPath.length > 0 && typeof navigateUp === 'function') {
                            navigateUp();
                            return 'HANDLED';
                        }
                        if (typeof currentView !== 'undefined' && currentView !== 'library' && typeof goHome === 'function') {
                            goHome();
                            return 'HANDLED';
                        }
                        return 'NONE';
                    })();
                """.trimIndent()
                wv.evaluateJavascript(backScript) { result ->
                    if (result != "\"HANDLED\"") {
                        if (wv.canGoBack()) {
                            wv.goBack()
                        } else {
                            finish()
                        }
                    }
                }
                return true
            }
        }
        return super.onKeyDown(keyCode, event)
    }

    private val mediaCmdReceiver = object : BroadcastReceiver() {
        override fun onReceive(context: Context?, intent: Intent?) {
            val cmd = intent?.getStringExtra(KrakenAudioForegroundService.EXTRA_CMD) ?: return
            val js = when (cmd) {
                "play" -> "if (typeof togglePlay === 'function' && (typeof audioElement === 'undefined' || !audioElement || audioElement.paused)) togglePlay();"
                "pause" -> "if (typeof togglePlay === 'function' && (typeof audioElement === 'undefined' || !audioElement || !audioElement.paused)) togglePlay();"
                "next" -> "if (typeof playNext === 'function') playNext();"
                "prev" -> "if (typeof playPrevious === 'function') playPrevious();"
                else -> ""
            }
            if (js.isNotBlank()) {
                webView?.evaluateJavascript(js, null)
            }
        }
    }

    override fun onResume() {
        super.onResume()
        TvRadarManager.setListener(radarListener)
        TvRadarManager.updatePlaybackState(TvPlaybackState(isPlaying = false, song = "", artist = "", mediaType = "video"))
    }

    override fun onPause() {
        super.onPause()
        TvRadarManager.clearListener(radarListener)
    }

    private val radarListener = object : RadarCommandListener {
        override fun onRoomsUpdated(rooms: List<CinemaRoom>) { nativeHome?.onRoomsUpdated(rooms) }

        override fun onRoomInvite(invite: RoomInvite) {
            if (isFinishing) return
            SidePanel(this@MainActivity, "Invitación a una sala") {
                note("${invite.sender} te invita a ver ${invite.title}.", 15f, Color.WHITE)
                option("Entrar", iconRes = R.drawable.ic_tv_rooms) { dismiss(); joinRoom(roomId = invite.roomId) }
                option("Ahora no") { dismiss() }
            }.show()
        }

        override fun onRemotePlayMedia(path: String, title: String, artist: String, type: String, id: Int) {
            runOnUiThread {
                val isVideo = type == "video" || path.matches(Regex(".*\\.(mp4|mkv|avi|webm|m4v)$", RegexOption.IGNORE_CASE))
                if (isVideo) {
                    val video = TvVideo(id = id, title = title, path = path, poster = null, category = "", year = null, adult = false)
                    play(video, 0L)
                } else {
                    Toast.makeText(this@MainActivity, "Desde tu celular: $title", Toast.LENGTH_SHORT).show()
                    val base = SessionStore.server(this@MainActivity).trimEnd('/')
                    val token = SessionStore.token(this@MainActivity).orEmpty()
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
                    playAudio(track)
                }
            }
        }

        override fun onRemoteMessage(sender: String, message: String) {
            runOnUiThread {
                Toast.makeText(this@MainActivity, "$sender: $message", Toast.LENGTH_LONG).show()
            }
        }

        override fun onRemoteEmoji(sender: String, emoji: String) {
            runOnUiThread {
                Toast.makeText(this@MainActivity, "$sender reaccionó con $emoji", Toast.LENGTH_SHORT).show()
            }
        }
    }

    fun play(video: TvVideo, startSeconds: Long = -1L, audioTrack: Int? = null, openRoom: Boolean = false) {
        val resume = if (startSeconds >= 0L) startSeconds else video.progressSeconds
        Toast.makeText(this, "Preparando ${video.title}…", Toast.LENGTH_SHORT).show()
        executor.execute {
            try {
                val quality = SessionStore.videoQuality(this)
                startVideo(video, resume, audioTrack, quality, forceHls = (audioTrack ?: 0) > 0 || quality != "original", room = null, openRoom = openRoom)
            } catch (e: Exception) {
                runOnUiThread { Toast.makeText(this, e.message ?: "No se pudo iniciar la reproducción", Toast.LENGTH_LONG).show() }
            }
        }
    }

    /** Entra a una Sala de Cine por identificador (salas visibles) o por código (privadas). */
    fun joinRoom(roomId: String = "", code: String = "") {
        Toast.makeText(this, "Entrando a la sala…", Toast.LENGTH_SHORT).show()
        executor.execute {
            var room: CinemaRoom? = null
            try {
                room = KrakenApi(this).joinRoom(roomId, code)
                RoomSession.room = room
                startVideo(room.asVideo, room.currentTime.toLong(), room.audioTrack, room.quality,
                    forceHls = room.hlsSid.isNotBlank() || room.audioTrack > 0 || room.quality != "original", room = room, openRoom = false)
            } catch (e: Exception) {
                room?.let { RoomSession.room = null; KrakenApi(this).leaveRoom(it.id) }
                runOnUiThread { Toast.makeText(this, e.message ?: "No se pudo entrar a la sala", Toast.LENGTH_LONG).show() }
            }
        }
    }

    private fun startVideo(video: TvVideo, resume: Long, audioTrack: Int?, quality: String, forceHls: Boolean, room: CinemaRoom?, openRoom: Boolean) {
        val api = KrakenApi(this)
        val sharedSid = room?.hlsSid.orEmpty()
        val playback = if (video.id > 0) {
            api.startPlayback(video, startSeconds = resume, audioTrack = audioTrack, forceHls = forceHls, quality = quality, sharedSid = sharedSid)
        } else {
            api.startPlaybackByPath(video.path, video.title, startSeconds = resume, audioTrack = audioTrack, forceHls = forceHls, quality = quality, sharedSid = sharedSid)
        }
        val intent = PlayerActivity.videoIntent(this, playback, video, resume)
            .putExtra("room_id", room?.id.orEmpty())
            .putExtra("room_paused", room?.isPlaying == false)
            .putExtra("open_room", openRoom)
        runOnUiThread { playerLauncher.launch(intent) }
    }

    fun playAudio(track: MusicTrack, queue: List<MusicTrack> = emptyList()) {
        PlayerQueue.setQueue(queue.ifEmpty { listOf(track) }, track)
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
        val intent = Intent(this, PlayerActivity::class.java)
            .putExtra("url", streamUrl)
            .putExtra("title", track.title)
            .putExtra("media_id", track.id)
            .putExtra("audio_mode", true)
            .putExtra("mime_type", track.mimeType)
            .putExtra("audio_artist", track.artist)
            .putExtra("audio_album", track.album)
            .putExtra("audio_cover", coverUrl)
            .putExtra("audio_path", track.path)
        startActivity(intent)
    }

    fun logout() {
        executor.execute {
            runCatching { KrakenApi(this).logout() }
            val savedServer = SessionStore.server(this)
            SessionStore.clear(this)
            if (savedServer.isNotBlank()) {
                SessionStore.saveServer(this, savedServer)
            }
            runOnUiThread {
                webView?.evaluateJavascript(
                    "localStorage.removeItem('kraken_auth_token'); localStorage.removeItem('kraken_user'); sessionStorage.removeItem('kraken_master_pin'); location.reload();",
                    null
                )
            }
        }
    }

    override fun onDestroy() {
        if (!isTelevision()) {
            KrakenDownloadQueue.progressListener = null
            runCatching { unregisterReceiver(mediaCmdReceiver) }
            runCatching { stopService(Intent(this, KrakenAudioForegroundService::class.java)) }
        }
        webView?.destroy()
        webView = null
        executor.shutdownNow()
        offlineDownloadExecutor.shutdownNow()
        super.onDestroy()
    }
}
