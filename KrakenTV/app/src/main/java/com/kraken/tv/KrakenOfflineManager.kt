package com.kraken.tv

import android.content.Context
import android.net.Uri
import android.webkit.WebResourceResponse
import okhttp3.OkHttpClient
import okhttp3.Request
import org.json.JSONArray
import org.json.JSONObject
import java.io.BufferedInputStream
import java.io.BufferedOutputStream
import java.io.BufferedReader
import java.io.ByteArrayInputStream
import java.io.File
import java.io.FileInputStream
import java.io.InputStream
import java.io.InputStreamReader
import java.io.RandomAccessFile
import java.net.InetAddress
import java.net.ServerSocket
import java.net.Socket
import java.net.SocketException
import java.net.URLDecoder
import java.net.URLEncoder
import java.security.MessageDigest
import java.text.Normalizer
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale
import java.util.UUID
import java.util.concurrent.ExecutorService
import java.util.concurrent.Executors
import java.util.concurrent.TimeUnit
import kotlin.math.abs

object KrakenOfflineManager {
    private val lock = Any()
    private const val PREFS_NAME = "kraken_offline_prefs"
    private const val KEY_OFFLINE_ONLY = "offline_only_mode"
    @Volatile
    private var offlineOnlyCache: Boolean? = null
    private val serverLock = Any()
    @Volatile
    private var localServerPort: Int = -1
    @Volatile
    private var localServerSocket: ServerSocket? = null
    private val localServerToken: String = UUID.randomUUID().toString().replace("-", "")
    private val localServerExecutor: ExecutorService = Executors.newCachedThreadPool { r ->
        Thread(r, "KrakenLocalHttp").apply { isDaemon = true }
    }
    private val client = OkHttpClient.Builder()
        .connectTimeout(15, TimeUnit.SECONDS)
        .readTimeout(60, TimeUnit.SECONDS)
        .build()

    fun setOfflineOnly(ctx: Context, enabled: Boolean) {
        offlineOnlyCache = enabled
        runCatching {
            ctx.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
                .edit()
                .putBoolean(KEY_OFFLINE_ONLY, enabled)
                .apply()
        }
    }

    fun isOfflineOnly(ctx: Context): Boolean {
        offlineOnlyCache?.let { return it }
        val stored = runCatching {
            ctx.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
                .getBoolean(KEY_OFFLINE_ONLY, false)
        }.getOrDefault(false)
        offlineOnlyCache = stored
        return stored
    }

    fun buildOfflineBlockedResponse(): WebResourceResponse {
        val headers = mapOf(
            "Cache-Control" to "no-store",
            "Access-Control-Allow-Origin" to "*"
        )
        return WebResourceResponse(
            "text/plain",
            "utf-8",
            504,
            "Offline mode",
            headers,
            ByteArrayInputStream(ByteArray(0))
        )
    }

    private fun rootDir(ctx: Context): File {
        val base = ctx.getExternalFilesDir("offline") ?: File(ctx.filesDir, "offline")
        if (!base.exists()) base.mkdirs()
        return base
    }

    private fun mediaDir(ctx: Context): File = File(rootDir(ctx), "media").apply { if (!exists()) mkdirs() }
    private fun thumbDir(ctx: Context): File = File(rootDir(ctx), "thumbs").apply { if (!exists()) mkdirs() }
    private fun indexFile(ctx: Context): File = File(rootDir(ctx), "index.json")
    private fun errorLogFile(ctx: Context): File = File(rootDir(ctx), "offline_errors.log")
    fun batchStateFile(ctx: Context): File = File(rootDir(ctx), "offline_batches.json")

    fun appendNativeLog(ctx: Context, tag: String, message: String) {
        synchronized(lock) {
            runCatching {
                val f = errorLogFile(ctx)
                if (f.exists() && f.length() > 200_000L) {
                    val bytes = f.readBytes()
                    val tail = if (bytes.size > 120_000) bytes.copyOfRange(bytes.size - 120_000, bytes.size) else bytes
                    f.writeBytes(tail)
                }
                val ts = SimpleDateFormat("yyyy-MM-dd HH:mm:ss", Locale.US).format(Date())
                val cleanMsg = message.replace('\n', ' ').replace('\r', ' ').take(800)
                f.appendText("[$ts] [$tag] $cleanMsg\n")
            }
        }
    }

    fun readNativeLogs(ctx: Context): String {
        synchronized(lock) {
            return runCatching {
                val f = errorLogFile(ctx)
                if (!f.isFile) return@runCatching ""
                val len = f.length()
                if (len <= 150_000L) {
                    f.readText()
                } else {
                    RandomAccessFile(f, "r").use { raf ->
                        raf.seek(len - 150_000L)
                        val buf = ByteArray(150_000)
                        val n = raf.read(buf)
                        if (n > 0) String(buf, 0, n, Charsets.UTF_8) else ""
                    }
                }
            }.getOrDefault("")
        }
    }

    fun clearNativeLogs(ctx: Context): Boolean {
        synchronized(lock) {
            return runCatching {
                val f = errorLogFile(ctx)
                if (f.exists()) f.delete() else true
            }.getOrDefault(false)
        }
    }

    private fun sha1(input: String): String {
        val md = MessageDigest.getInstance("SHA-1")
        return md.digest(input.toByteArray(Charsets.UTF_8)).joinToString("") { "%02x".format(it) }.take(16)
    }

    fun extractRelPathFromUrl(rawUrl: String): String {
        val noQuery = rawUrl.substringBefore('?').substringBefore('#')
        val marker = when {
            noQuery.contains("/descargas/") -> "/descargas/"
            noQuery.contains("/caratula/") -> "/caratula/"
            else -> return noQuery.trimStart('/')
        }
        val tail = noQuery.substringAfter(marker).trimStart('/')
        return runCatching { Uri.decode(tail) }.getOrDefault(tail)
    }

    private fun normalizeRelRaw(relPath: String): String =
        relPath.replace('\\', '/').trimStart('/').trim()

    private fun normalizeRel(relPath: String): String =
        Normalizer.normalize(normalizeRelRaw(relPath), Normalizer.Form.NFC)

    private fun candidateKeys(relPath: String): List<String> {
        val raw = normalizeRelRaw(relPath)
        val nfc = Normalizer.normalize(raw, Normalizer.Form.NFC)
        val nfd = Normalizer.normalize(raw, Normalizer.Form.NFD)
        return listOf(sha1(nfc), sha1(raw), sha1(nfd)).distinct()
    }

    private fun isMp4ContainerFile(file: File): Boolean {
        val ext = file.extension.lowercase()
        if (ext in setOf("m4a", "mp4", "m4b", "m4v")) return true
        return sniffMimeFromHeader(file, false)?.endsWith("/mp4") == true
    }

    fun validateMp4Container(file: File): Pair<Boolean, String> {
        return runCatching {
            RandomAccessFile(file, "r").use { raf ->
                val len = raf.length()
                if (len < 64L) return@use false to "too-small:$len"
                var pos = 0L
                var count = 0
                var hasFtyp = false
                var hasMoov = false
                val typeBytes = ByteArray(4)
                while (pos < len && count < 64) {
                    if (pos + 8L > len) {
                        return@use false to "truncated-header@$pos/$len"
                    }
                    raf.seek(pos)
                    val size32 = raf.readInt().toLong() and 0xFFFFFFFFL
                    raf.readFully(typeBytes)
                    val validAscii = typeBytes.all {
                        val v = it.toInt() and 0xFF
                        (v in 0x20..0x7E) || v == 0xA9
                    }
                    if (!validAscii) {
                        return@use false to "invalid-box-type@$pos"
                    }
                    val typeStr = String(typeBytes, Charsets.ISO_8859_1)
                    if (pos == 0L && typeStr !in setOf("ftyp", "styp", "free", "wide", "skip", "mdat", "moov")) {
                        return@use false to "bad-first-box:$typeStr"
                    }
                    val boxSize = when (size32) {
                        1L -> {
                            if (pos + 16L > len) return@use false to "truncated-largesize@$pos/$len"
                            val large = raf.readLong()
                            if (large < 16L) return@use false to "invalid-largesize:$large"
                            large
                        }
                        0L -> len - pos
                        in 2L..7L -> return@use false to "invalid-box-size:$size32@$pos"
                        else -> size32
                    }
                    if (pos + boxSize > len) {
                        return@use false to "truncated-box:$typeStr@$pos+${boxSize}>$len"
                    }
                    if (typeStr == "ftyp" || typeStr == "styp") hasFtyp = true
                    if (typeStr == "moov" || typeStr == "moof") hasMoov = true
                    pos += boxSize
                    count++
                }
                if (!hasFtyp && !hasMoov) return@use false to "no-mp4-boxes"
                if (!hasMoov) return@use false to "missing-moov-atom(len=$len)"
                true to "ok"
            }
        }.getOrElse { e ->
            false to "mp4-io-error:${e.message}"
        }
    }

    fun getLocalMediaFile(ctx: Context, relPath: String): File? {
        val norm = normalizeRel(relPath)
        if (norm.isBlank()) return null
        val keys = candidateKeys(relPath)
        val dir = mediaDir(ctx)
        val files = dir.listFiles().orEmpty()
        for (key in keys) {
            val match = files.firstOrNull {
                it.name.startsWith("$key.") && !it.name.endsWith(".tmp") && it.isFile && it.length() >= 4096L
            } ?: continue
            if (isMp4ContainerFile(match)) {
                val (mp4Ok, mp4Reason) = validateMp4Container(match)
                if (!mp4Ok) {
                    appendNativeLog(ctx, "CORRUPT_M4A_PURGED", "rel=$norm size=${match.length()} reason=$mp4Reason")
                    runCatching { match.delete() }
                    removeIndexEntry(ctx, norm)
                    continue
                }
            }
            return match
        }
        return null
    }

    fun getLocalThumbFile(ctx: Context, relPath: String): File? {
        val norm = normalizeRel(relPath)
        if (norm.isBlank()) return null
        val dir = thumbDir(ctx)
        for (key in candidateKeys(relPath)) {
            val f = File(dir, "$key.img")
            if (f.isFile && f.length() > 0L) return f
        }
        return null
    }

    fun downloadByUrls(ctx: Context, mediaUrl: String, coverUrl: String, expectedBytes: Long = -1L): Boolean {
        val fullMediaUrl = resolveUrl(ctx, mediaUrl) ?: return false
        val relPath = normalizeRel(extractRelPathFromUrl(mediaUrl))
        if (relPath.isBlank()) return false

        val ext = relPath.substringAfterLast('.', "").lowercase().takeIf { it.isNotBlank() && it.length <= 6 } ?: "bin"
        val dest = File(mediaDir(ctx), "${sha1(relPath)}.$ext")
        if (dest.isFile && dest.length() > 0L) {
            val sizeMismatch = expectedBytes > 0L && abs(dest.length() - expectedBytes) > 65536L
            if (!sizeMismatch && isExistingMediaFileValid(dest, ext, isThumb = false)) {
                if (coverUrl.isNotBlank()) downloadCoverQuiet(ctx, relPath, coverUrl)
                return true
            }
            // La copia anterior se conserva hasta tener la nueva: downloadToFile baja a .tmp y reemplaza al terminar
            appendNativeLog(
                ctx,
                "DL_REPLACE_EXISTING",
                "rel=$relPath localSize=${dest.length()} expected=$expectedBytes"
            )
        }

        val ok = downloadToFile(ctx, fullMediaUrl, dest, ext, isThumb = false)
        if (ok) {
            if (coverUrl.isNotBlank()) downloadCoverQuiet(ctx, relPath, coverUrl)
            upsertIndexEntry(ctx, relPath, dest.name, dest.length())
        }
        return ok
    }

    private fun sniffMimeFromHeader(file: File, isThumb: Boolean): String? {
        return runCatching {
            val buf = ByteArray(16)
            val n = file.inputStream().use { it.read(buf) }
            if (n <= 0) return@runCatching null
            if (isThumb) {
                if (n >= 3 && (buf[0].toInt() and 0xFF) == 0xFF && (buf[1].toInt() and 0xFF) == 0xD8 && (buf[2].toInt() and 0xFF) == 0xFF) {
                    return@runCatching "image/jpeg"
                }
                if (n >= 4 && (buf[0].toInt() and 0xFF) == 0x89 && buf[1] == 0x50.toByte() && buf[2] == 0x4E.toByte() && buf[3] == 0x47.toByte()) {
                    return@runCatching "image/png"
                }
                if (n >= 12 && buf[0] == 'R'.code.toByte() && buf[1] == 'I'.code.toByte() && buf[2] == 'F'.code.toByte() && buf[3] == 'F'.code.toByte()
                    && buf[8] == 'W'.code.toByte() && buf[9] == 'E'.code.toByte() && buf[10] == 'B'.code.toByte() && buf[11] == 'P'.code.toByte()
                ) {
                    return@runCatching "image/webp"
                }
                val txt = String(buf, 0, n, Charsets.UTF_8).trimStart().lowercase()
                if (txt.startsWith("<svg")) return@runCatching "image/svg+xml"
                return@runCatching null
            }

            val ext = file.extension.lowercase()
            if (n >= 8 && (
                    (buf[4] == 'f'.code.toByte() && buf[5] == 't'.code.toByte() && buf[6] == 'y'.code.toByte() && buf[7] == 'p'.code.toByte()) ||
                    (buf[4] == 's'.code.toByte() && buf[5] == 't'.code.toByte() && buf[6] == 'y'.code.toByte() && buf[7] == 'p'.code.toByte()) ||
                    (buf[4] == 'f'.code.toByte() && buf[5] == 'r'.code.toByte() && buf[6] == 'e'.code.toByte() && buf[7] == 'e'.code.toByte()) ||
                    (buf[4] == 'w'.code.toByte() && buf[5] == 'i'.code.toByte() && buf[6] == 'd'.code.toByte() && buf[7] == 'e'.code.toByte())
                )) {
                return@runCatching if (ext == "mp4" || ext == "m4v") "video/mp4" else "audio/mp4"
            }
            if (n >= 3 && buf[0] == 'I'.code.toByte() && buf[1] == 'D'.code.toByte() && buf[2] == '3'.code.toByte()) {
                return@runCatching "audio/mpeg"
            }
            if (n >= 2 && (buf[0].toInt() and 0xFF) == 0xFF && (buf[1].toInt() and 0xF6) == 0xF0) {
                return@runCatching "audio/aac"
            }
            if (n >= 2 && (buf[0].toInt() and 0xFF) == 0xFF && (buf[1].toInt() and 0xE0) == 0xE0) {
                return@runCatching "audio/mpeg"
            }
            if (n >= 4 && buf[0] == 'f'.code.toByte() && buf[1] == 'L'.code.toByte() && buf[2] == 'a'.code.toByte() && buf[3] == 'C'.code.toByte()) {
                return@runCatching "audio/flac"
            }
            if (n >= 4 && buf[0] == 'O'.code.toByte() && buf[1] == 'g'.code.toByte() && buf[2] == 'g'.code.toByte() && buf[3] == 'S'.code.toByte()) {
                return@runCatching "audio/ogg"
            }
            if (n >= 4 && (buf[0].toInt() and 0xFF) == 0x1A && (buf[1].toInt() and 0xFF) == 0x45 && (buf[2].toInt() and 0xFF) == 0xDF && (buf[3].toInt() and 0xFF) == 0xA3) {
                return@runCatching if (ext == "mkv" || ext == "webm") "video/webm" else "audio/webm"
            }
            if (n >= 12 && buf[0] == 'R'.code.toByte() && buf[1] == 'I'.code.toByte() && buf[2] == 'F'.code.toByte() && buf[3] == 'F'.code.toByte()
                && buf[8] == 'W'.code.toByte() && buf[9] == 'A'.code.toByte() && buf[10] == 'V'.code.toByte() && buf[11] == 'E'.code.toByte()
            ) {
                return@runCatching "audio/wav"
            }
            null
        }.getOrNull()
    }

    private fun resolveMime(file: File, isThumb: Boolean): String {
        return sniffMimeFromHeader(file, isThumb) ?: guessMime(file.name, isThumb)
    }

    private fun corsHeaders(mime: String, extra: Map<String, String> = emptyMap()): Map<String, String> {
        val out = linkedMapOf(
            "Content-Type" to mime,
            "Cache-Control" to "no-store",
            "Access-Control-Allow-Origin" to "*",
            "Access-Control-Allow-Methods" to "GET, HEAD, OPTIONS",
            "Access-Control-Allow-Headers" to "Range, Authorization, Content-Type, X-Kraken-Offline-Only",
            "Access-Control-Expose-Headers" to "Content-Range, Accept-Ranges, Content-Length",
            "X-Kraken-Native-Offline" to "1"
        )
        out.putAll(extra)
        return out
    }

    private fun isExistingMediaFileValid(file: File, ext: String, isThumb: Boolean = false): Boolean {
        val minSize = if (isThumb) 128L else 4096L
        if (file.length() < minSize) return false
        var hasBinaryBytes = false
        val textOk = runCatching {
            file.inputStream().use { input ->
                val prefix = ByteArray(512)
                val count = input.read(prefix)
                if (count <= 0) return@use false
                for (i in 0 until count) {
                    val v = prefix[i].toInt() and 0xFF
                    if (v == 0 || (v < 0x09) || (v in 0x0E..0x1F) || v >= 0x80) {
                        hasBinaryBytes = true
                        break
                    }
                }
                val text = String(prefix, 0, count, Charsets.UTF_8)
                    .removePrefix("\uFEFF")
                    .trimStart()
                    .lowercase()
                !(text.startsWith("<html") || text.startsWith("<!doc") || text.startsWith("<?xml") || text.startsWith("{") || text.startsWith("[") || text.startsWith("error code:"))
            }
        }.getOrDefault(false)
        if (!textOk) return false
        if (!isThumb && (ext in setOf("m4a", "mp4", "m4b", "m4v") || sniffMimeFromHeader(file, false)?.endsWith("/mp4") == true)) {
            return validateMp4Container(file).first
        }
        if (sniffMimeFromHeader(file, isThumb) != null) return true
        return !isThumb && hasBinaryBytes
    }

    fun inspectTrack(ctx: Context, rawUrlOrPath: String): String {
        val relPath = normalizeRel(extractRelPathFromUrl(rawUrlOrPath))
        val obj = JSONObject().put("rel_path", relPath)
        if (relPath.isBlank()) return obj.put("exists", false).toString()
        val keys = candidateKeys(relPath)
        val dir = mediaDir(ctx)
        val match = dir.listFiles().orEmpty().firstOrNull { f ->
            f.isFile && !f.name.endsWith(".tmp") && keys.any { k -> f.name.startsWith("$k.") }
        }
        if (match == null) {
            return obj.put("exists", false).toString()
        }
        val mime = resolveMime(match, false)
        val mp4Check = if (isMp4ContainerFile(match)) validateMp4Container(match) else (true to "non-mp4")
        obj.put("exists", true)
            .put("file_name", match.name)
            .put("size_bytes", match.length())
            .put("mime", mime)
            .put("mp4_valid", mp4Check.first)
            .put("mp4_reason", mp4Check.second)
        return obj.toString()
    }

    fun verifyAndPurgeCorrupt(ctx: Context): String {
        var checked = 0
        var removed = 0
        val removedPaths = JSONArray()
        val dir = mediaDir(ctx)
        val filesByName = dir.listFiles().orEmpty().associateBy { it.name }.toMutableMap()

        val indexEntries = synchronized(lock) {
            val f = indexFile(ctx)
            if (f.isFile) runCatching { JSONArray(f.readText()) }.getOrDefault(JSONArray()) else JSONArray()
        }
        val keptEntries = JSONArray()
        val seenFileNames = mutableSetOf<String>()

        for (i in 0 until indexEntries.length()) {
            val entry = indexEntries.optJSONObject(i) ?: continue
            val rel = entry.optString("rel_path")
            val fname = entry.optString("local_file")
            val file = filesByName[fname] ?: candidateKeys(rel).firstNotNullOfOrNull { k ->
                filesByName.values.firstOrNull { it.name.startsWith("$k.") && !it.name.endsWith(".tmp") }
            }
            if (file == null || !file.isFile) {
                removed++
                if (rel.isNotBlank()) removedPaths.put(rel)
                appendNativeLog(ctx, "VERIFY_MISSING", "rel=$rel fname=$fname")
                continue
            }
            seenFileNames.add(file.name)
            checked++
            val ext = file.extension.lowercase()
            if (!isExistingMediaFileValid(file, ext, isThumb = false)) {
                val reason = if (isMp4ContainerFile(file)) validateMp4Container(file).second else "invalid-media"
                appendNativeLog(ctx, "VERIFY_PURGED", "rel=$rel size=${file.length()} reason=$reason")
                runCatching { file.delete() }
                filesByName.remove(file.name)
                removed++
                if (rel.isNotBlank()) removedPaths.put(rel)
            } else {
                keptEntries.put(entry)
            }
        }

        // Revisar archivos huérfanos no presentes en index.json
        for ((fname, file) in filesByName.toMap()) {
            if (fname in seenFileNames || fname.endsWith(".tmp")) {
                // Un .tmp reciente es una descarga en curso; solo se limpia el abandonado
                val idleMs = System.currentTimeMillis() - file.lastModified()
                if (fname.endsWith(".tmp") && idleMs > 30 * 60 * 1000L) runCatching { file.delete() }
                continue
            }
            checked++
            val ext = file.extension.lowercase()
            if (!isExistingMediaFileValid(file, ext, isThumb = false)) {
                val reason = if (isMp4ContainerFile(file)) validateMp4Container(file).second else "invalid-orphan"
                appendNativeLog(ctx, "VERIFY_ORPHAN_PURGED", "fname=$fname size=${file.length()} reason=$reason")
                runCatching { file.delete() }
                removed++
            }
        }

        synchronized(lock) {
            runCatching { indexFile(ctx).writeText(keptEntries.toString()) }
        }
        return JSONObject()
            .put("checked", checked)
            .put("removed", removed)
            .put("removed_paths", removedPaths)
            .toString()
    }

    fun removeByUrlOrPath(ctx: Context, rawUrlOrPath: String): Boolean {
        val relPath = normalizeRel(extractRelPathFromUrl(rawUrlOrPath))
        if (relPath.isBlank()) return false
        val keys = (candidateKeys(relPath) + candidateKeys(extractRelPathFromUrl(rawUrlOrPath))).distinct()
        mediaDir(ctx).listFiles().orEmpty().forEach { f ->
            if (keys.any { k -> f.name.startsWith("$k.") }) runCatching { f.delete() }
        }
        val tDir = thumbDir(ctx)
        keys.forEach { k ->
            val tf = File(tDir, "$k.img")
            if (tf.exists()) runCatching { tf.delete() }
        }
        removeIndexEntry(ctx, relPath)
        return true
    }

    fun clearAllOffline(ctx: Context): Boolean {
        synchronized(lock) {
            return runCatching {
                mediaDir(ctx).listFiles()?.forEach { it.delete() }
                thumbDir(ctx).listFiles()?.forEach { it.delete() }
                val idx = indexFile(ctx)
                if (idx.exists()) idx.delete()
                true
            }.getOrDefault(false)
        }
    }

    fun listIndexJson(ctx: Context): String {
        synchronized(lock) {
            val f = indexFile(ctx)
            return if (f.isFile) runCatching { f.readText() }.getOrDefault("[]") else "[]"
        }
    }

    fun buildWebResourceResponse(
        ctx: Context,
        urlPath: String,
        rangeHeader: String?,
        method: String = "GET"
    ): WebResourceResponse? {
        val isThumb = urlPath.contains("/caratula/")
        val relPath = normalizeRel(extractRelPathFromUrl(urlPath))
        if (relPath.isBlank()) return null

        val file = if (isThumb) getLocalThumbFile(ctx, relPath) else getLocalMediaFile(ctx, relPath)
        if (file == null || !file.isFile) {
            if (!isThumb && isOfflineOnly(ctx)) {
                appendNativeLog(ctx, "OFFLINE_FILE_MISSING", "rel=$relPath range=$rangeHeader")
            }
            return null
        }

        val mime = resolveMime(file, isThumb)
        val totalLen = file.length()

        if (method.equals("HEAD", ignoreCase = true)) {
            val headHeaders = corsHeaders(
                mime,
                mapOf(
                    "Accept-Ranges" to "bytes",
                    "Content-Length" to totalLen.toString()
                )
            )
            return WebResourceResponse(mime, null, 200, "OK", headHeaders, ByteArrayInputStream(ByteArray(0)))
        }

        // Respaldo: devolver 200 OK con stream en offset 0 para que AndroidStreamReaderURLLoader
        // haga un único skip(start) si alguna petición llega por shouldInterceptRequest.
        val headers = corsHeaders(
            mime,
            mapOf(
                "Accept-Ranges" to "bytes",
                "Content-Length" to totalLen.toString()
            )
        )
        val fis = try {
            FileInputStream(file)
        } catch (_: Exception) {
            return null
        }
        return WebResourceResponse(mime, null, 200, "OK", headers, fis)
    }

    fun getLocalPlaybackUrl(ctx: Context, rawUrlOrPath: String): String {
        val relPath = normalizeRel(extractRelPathFromUrl(rawUrlOrPath))
        if (relPath.isBlank()) return ""
        val file = getLocalMediaFile(ctx, relPath) ?: return ""
        if (!file.isFile || file.length() <= 0L) return ""
        val port = ensureLocalServer(ctx.applicationContext)
        if (port <= 0) return ""
        val encodedRel = runCatching { URLEncoder.encode(relPath, "UTF-8").replace("+", "%20") }.getOrDefault("")
        if (encodedRel.isBlank()) return ""
        return "http://127.0.0.1:$port/offline/$localServerToken?rel=$encodedRel"
    }

    private fun ensureLocalServer(appCtx: Context): Int {
        if (localServerPort > 0 && localServerSocket?.isClosed == false) {
            return localServerPort
        }
        synchronized(serverLock) {
            if (localServerPort > 0 && localServerSocket?.isClosed == false) {
                return localServerPort
            }
            return runCatching {
                val ss = ServerSocket(0, 32, InetAddress.getByName("127.0.0.1"))
                localServerSocket = ss
                localServerPort = ss.localPort
                val acceptThread = Thread({
                    while (!ss.isClosed) {
                        try {
                            val sock = ss.accept()
                            localServerExecutor.execute { handleLocalHttpClient(appCtx, sock) }
                        } catch (_: Exception) {
                            if (ss.isClosed) break
                        }
                    }
                }, "KrakenLocalHttpAccept").apply { isDaemon = true }
                acceptThread.start()
                localServerPort
            }.getOrElse {
                appendNativeLog(appCtx, "LOCAL_HTTP_INIT_ERR", it.message ?: "error")
                -1
            }
        }
    }

    private fun handleLocalHttpClient(ctx: Context, socket: Socket) {
        try {
            socket.soTimeout = 30_000
            val reader = BufferedReader(InputStreamReader(BufferedInputStream(socket.getInputStream()), Charsets.US_ASCII))
            val requestLine = reader.readLine() ?: return
            val parts = requestLine.split(' ')
            if (parts.size < 2) return
            val method = parts[0].uppercase(Locale.US)
            val rawTarget = parts[1]

            val reqHeaders = HashMap<String, String>()
            while (true) {
                val line = reader.readLine() ?: break
                if (line.isEmpty()) break
                val colon = line.indexOf(':')
                if (colon > 0) {
                    reqHeaders[line.substring(0, colon).trim().lowercase(Locale.US)] =
                        line.substring(colon + 1).trim()
                }
            }

            val out = BufferedOutputStream(socket.getOutputStream(), 65536)

            fun writeSimpleResponse(statusLine: String, contentType: String = "text/plain; charset=utf-8", body: ByteArray = ByteArray(0), extraHeaders: Map<String, String> = emptyMap()) {
                val sb = StringBuilder()
                sb.append("HTTP/1.1 ").append(statusLine).append("\r\n")
                sb.append("Content-Type: ").append(contentType).append("\r\n")
                sb.append("Content-Length: ").append(body.size).append("\r\n")
                sb.append("Cache-Control: no-store\r\n")
                sb.append("Access-Control-Allow-Origin: *\r\n")
                sb.append("Access-Control-Allow-Methods: GET, HEAD, OPTIONS\r\n")
                sb.append("Access-Control-Allow-Headers: Range, Origin, Accept\r\n")
                sb.append("Access-Control-Expose-Headers: Content-Range, Accept-Ranges, Content-Length\r\n")
                for ((k, v) in extraHeaders) {
                    sb.append(k).append(": ").append(v).append("\r\n")
                }
                sb.append("Connection: close\r\n\r\n")
                out.write(sb.toString().toByteArray(Charsets.US_ASCII))
                if (body.isNotEmpty() && method != "HEAD") {
                    out.write(body)
                }
                out.flush()
            }

            if (method == "OPTIONS") {
                writeSimpleResponse("204 No Content")
                return
            }
            if (method != "GET" && method != "HEAD") {
                writeSimpleResponse("405 Method Not Allowed")
                return
            }

            val uri = Uri.parse("http://127.0.0.1$rawTarget")
            val path = uri.path.orEmpty()
            val expectedPrefix = "/offline/$localServerToken"
            if (path != expectedPrefix) {
                writeSimpleResponse("403 Forbidden")
                return
            }

            val relParam = uri.getQueryParameter("rel").orEmpty()
            val relPath = normalizeRel(relParam)
            if (relPath.isBlank()) {
                writeSimpleResponse("404 Not Found")
                return
            }
            val file = getLocalMediaFile(ctx, relPath)
            if (file == null || !file.isFile) {
                writeSimpleResponse("404 Not Found")
                return
            }

            val mime = resolveMime(file, false)
            val totalLen = file.length()
            val rangeHeader = reqHeaders["range"]

            var start = 0L
            var end = (totalLen - 1L).coerceAtLeast(0L)
            var isPartial = false

            if (!rangeHeader.isNullOrBlank() && rangeHeader.startsWith("bytes=", ignoreCase = true) && !rangeHeader.substringAfter('=').contains(',')) {
                val spec = rangeHeader.substringAfter('=').substringBefore(',').trim()
                val startStr = spec.substringBefore('-').trim()
                val endStr = spec.substringAfter('-', "").trim()
                if (startStr.isEmpty() && endStr.isNotEmpty()) {
                    val suffixLen = endStr.toLongOrNull() ?: 0L
                    if (suffixLen <= 0L || totalLen <= 0L) {
                        writeSimpleResponse("416 Range Not Satisfiable", extraHeaders = mapOf("Content-Range" to "bytes */$totalLen"))
                        return
                    }
                    start = (totalLen - suffixLen).coerceAtLeast(0L)
                    end = totalLen - 1L
                    isPartial = true
                } else {
                    val parsedStart = startStr.toLongOrNull()
                    val parsedEnd = if (endStr.isEmpty()) totalLen - 1L else endStr.toLongOrNull()
                    if (parsedStart == null || parsedEnd == null || totalLen <= 0L || parsedStart < 0L || parsedStart >= totalLen || parsedStart > parsedEnd) {
                        writeSimpleResponse("416 Range Not Satisfiable", extraHeaders = mapOf("Content-Range" to "bytes */$totalLen"))
                        return
                    }
                    start = parsedStart
                    end = parsedEnd.coerceAtMost(totalLen - 1L)
                    isPartial = true
                }
            }

            val sliceLen = if (totalLen <= 0L) 0L else (end - start + 1L)
            val sb = StringBuilder()
            sb.append(if (isPartial) "HTTP/1.1 206 Partial Content\r\n" else "HTTP/1.1 200 OK\r\n")
            sb.append("Content-Type: ").append(mime).append("\r\n")
            sb.append("Accept-Ranges: bytes\r\n")
            if (isPartial) {
                sb.append("Content-Range: bytes ").append(start).append("-").append(end).append("/").append(totalLen).append("\r\n")
            }
            sb.append("Content-Length: ").append(sliceLen).append("\r\n")
            sb.append("Cache-Control: no-store\r\n")
            sb.append("Access-Control-Allow-Origin: *\r\n")
            sb.append("Access-Control-Allow-Methods: GET, HEAD, OPTIONS\r\n")
            sb.append("Access-Control-Allow-Headers: Range, Origin, Accept\r\n")
            sb.append("Access-Control-Expose-Headers: Content-Range, Accept-Ranges, Content-Length\r\n")
            sb.append("Connection: close\r\n\r\n")
            out.write(sb.toString().toByteArray(Charsets.US_ASCII))

            if (method != "HEAD" && sliceLen > 0L) {
                FileInputStream(file).use { fis ->
                    fis.channel.position(start)
                    val buf = ByteArray(65536)
                    var remaining = sliceLen
                    while (remaining > 0L) {
                        val toRead = minOf(buf.size.toLong(), remaining).toInt()
                        val n = fis.read(buf, 0, toRead)
                        if (n <= 0) break
                        out.write(buf, 0, n)
                        remaining -= n
                    }
                }
            }
            out.flush()
        } catch (e: SocketException) {
            // Desconexión normal del reproductor al cancelar rango
        } catch (e: Exception) {
            val msg = e.message.orEmpty()
            if (!msg.contains("Broken pipe", ignoreCase = true) && !msg.contains("Connection reset", ignoreCase = true)) {
                appendNativeLog(ctx, "LOCAL_HTTP_ERR", msg)
            }
        } finally {
            runCatching { socket.close() }
        }
    }

    private fun downloadCoverQuiet(ctx: Context, relPath: String, coverUrl: String) {
        val fullCover = resolveUrl(ctx, coverUrl) ?: return
        val dest = File(thumbDir(ctx), "${sha1(relPath)}.img")
        val isStale = !dest.isFile || dest.length() == 0L || (System.currentTimeMillis() - dest.lastModified() > 86_400_000L)
        if (isStale) {
            downloadToFile(ctx, fullCover, dest, "", isThumb = true)
        }
    }

    private fun resolveUrl(ctx: Context, rawUrl: String): String? {
        val trimmed = rawUrl.trim()
        if (trimmed.isBlank()) return null
        if (trimmed.startsWith("http://") || trimmed.startsWith("https://")) return trimmed
        val base = SessionStore.server(ctx).trimEnd('/')
        if (base.isBlank()) return null
        return if (trimmed.startsWith("/")) "$base$trimmed" else "$base/$trimmed"
    }

    private fun parseTotalFromContentRange(contentRange: String?): Long {
        if (contentRange.isNullOrBlank()) return -1L
        val slash = contentRange.substringAfter('/', "").trim()
        return slash.toLongOrNull()?.takeIf { it > 0L } ?: -1L
    }

    private fun downloadToFile(ctx: Context, url: String, dest: File, ext: String = "", isThumb: Boolean = false): Boolean {
        val tok = SessionStore.token(ctx).orEmpty()
        for (attempt in 1..2) {
            try {
                val reqBuilder = Request.Builder()
                    .url(url)
                    .header("Accept-Encoding", "identity")
                if (!isThumb) {
                    reqBuilder.header("Range", "bytes=0-")
                }
                if (tok.isNotBlank()) reqBuilder.addHeader("Authorization", "Bearer $tok")
                client.newCall(reqBuilder.build()).execute().use { resp ->
                    if (!resp.isSuccessful) {
                        if (!isThumb) {
                            appendNativeLog(ctx, "DL_HTTP_ERR", "attempt=$attempt status=${resp.code} url=$url")
                        }
                        if (resp.code in 400..499 && resp.code != 408 && resp.code != 429) return false
                        return@use
                    }
                    val ctype = (resp.header("Content-Type") ?: "").lowercase().substringBefore(';').trim()
                    val validContentType = if (isThumb) {
                        ctype.startsWith("image/") || ctype == "application/octet-stream"
                    } else {
                        ctype.startsWith("audio/") || ctype == "application/octet-stream"
                    }
                    if (!validContentType) {
                        appendNativeLog(ctx, "DL_BAD_MIME", "attempt=$attempt ctype=$ctype url=$url")
                        return false
                    }
                    val crTotal = parseTotalFromContentRange(resp.header("Content-Range"))
                    val clen = resp.body?.contentLength() ?: -1L
                    val authoritativeSize = if (crTotal > 0L) crTotal else clen
                    val body = resp.body ?: return@use
                    val tmp = File(dest.parentFile, "${dest.name}.tmp")
                    tmp.outputStream().use { out ->
                        body.byteStream().copyTo(out)
                    }
                    val got = tmp.length()
                    if (got <= 0L || (authoritativeSize > 0L && got != authoritativeSize)) {
                        appendNativeLog(ctx, "DL_TRUNCATED", "attempt=$attempt got=$got expected=$authoritativeSize url=$url")
                        tmp.delete()
                        return@use
                    }
                    if (!isExistingMediaFileValid(tmp, ext, isThumb = isThumb)) {
                        val mp4Info = if (!isThumb && (ext in setOf("m4a", "mp4", "m4b", "m4v") || sniffMimeFromHeader(tmp, false)?.endsWith("/mp4") == true)) {
                            validateMp4Container(tmp).second
                        } else {
                            "invalid-magic"
                        }
                        appendNativeLog(ctx, "DL_INVALID_MEDIA", "attempt=$attempt ctype=$ctype size=$got detail=$mp4Info url=$url")
                        tmp.delete()
                        return@use
                    }
                    if (tmp.renameTo(dest)) return true
                    if (dest.exists()) dest.delete()
                    if (tmp.renameTo(dest)) return true
                    tmp.delete()
                }
            } catch (e: Exception) {
                if (!isThumb) {
                    appendNativeLog(ctx, "DL_EXCEPTION", "attempt=$attempt ex=${e.javaClass.simpleName}:${e.message} url=$url")
                }
            }
        }
        return false
    }

    private fun upsertIndexEntry(ctx: Context, relPath: String, localName: String, sizeBytes: Long) {
        synchronized(lock) {
            val f = indexFile(ctx)
            val arr = if (f.isFile) runCatching { JSONArray(f.readText()) }.getOrDefault(JSONArray()) else JSONArray()
            val out = JSONArray()
            for (i in 0 until arr.length()) {
                val obj = arr.optJSONObject(i) ?: continue
                if (obj.optString("rel_path") != relPath) out.put(obj)
            }
            out.put(JSONObject().apply {
                put("rel_path", relPath)
                put("local_file", localName)
                put("size_bytes", sizeBytes)
                put("saved_at", System.currentTimeMillis())
            })
            runCatching { f.writeText(out.toString()) }
        }
    }

    private fun removeIndexEntry(ctx: Context, relPath: String) {
        synchronized(lock) {
            val f = indexFile(ctx)
            if (!f.isFile) return
            val arr = runCatching { JSONArray(f.readText()) }.getOrDefault(JSONArray())
            val out = JSONArray()
            for (i in 0 until arr.length()) {
                val obj = arr.optJSONObject(i) ?: continue
                if (obj.optString("rel_path") != relPath) out.put(obj)
            }
            runCatching { f.writeText(out.toString()) }
        }
    }

    private fun guessMime(filename: String, isThumb: Boolean): String {
        if (isThumb) return "image/jpeg"
        return when (filename.substringAfterLast('.', "").lowercase()) {
            "mp3" -> "audio/mpeg"
            "flac" -> "audio/flac"
            "m4a" -> "audio/mp4"
            "aac" -> "audio/aac"
            "ogg", "opus" -> "audio/ogg"
            "wav" -> "audio/wav"
            "mp4", "m4v" -> "video/mp4"
            "mkv" -> "video/x-matroska"
            "webm" -> "video/webm"
            else -> "application/octet-stream"
        }
    }
}
