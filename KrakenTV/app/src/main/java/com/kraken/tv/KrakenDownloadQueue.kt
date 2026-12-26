package com.kraken.tv

import android.content.Context
import org.json.JSONArray
import org.json.JSONObject
import java.util.concurrent.Executors
import java.util.concurrent.TimeUnit

/**
 * Cola nativa de descargas Offline por lotes (playlists).
 * Corre en hilos propios (independiente del WebView) y reporta progreso
 * a la UI y a la notificación del servicio en primer plano.
 */
object KrakenDownloadQueue {
    class Track(
        val path: String,
        val mediaUrl: String,
        val coverUrl: String,
        val size: Long,
        val title: String,
        val artist: String,
        val album: String,
        val duration: String
    )

    class Batch(val id: String, val label: String, val tracks: List<Track>) {
        var done = 0
        var failed = 0
        var current = ""
        var cancelled = false
        var finished = false
        val finishedPaths = mutableListOf<String>()
        val failedPaths = mutableListOf<String>()
    }

    class Snapshot(
        val label: String,
        val total: Int,
        val done: Int,
        val failed: Int,
        val current: String,
        val queued: Int
    )

    private val lock = Any()
    private val batches = LinkedHashMap<String, Batch>()
    @Volatile private var runner: Thread? = null
    @Volatile private var restored = false
    @Volatile private var lastEmit = 0L
    private var persistCounter = 0

    @Volatile var progressListener: ((String) -> Unit)? = null
    @Volatile var notificationListener: ((Snapshot) -> Unit)? = null
    @Volatile var idleListener: (() -> Unit)? = null
    @Volatile var lastSummary: String = ""

    private fun parseTracks(arr: JSONArray): List<Track> {
        val out = mutableListOf<Track>()
        for (i in 0 until arr.length()) {
            val o = arr.optJSONObject(i) ?: continue
            val path = o.optString("path")
            val media = o.optString("media_url")
            if (path.isBlank() || media.isBlank()) continue
            out.add(
                Track(
                    path = path,
                    mediaUrl = media,
                    coverUrl = o.optString("cover_url"),
                    size = o.optLong("size", -1L),
                    title = o.optString("title"),
                    artist = o.optString("artist"),
                    album = o.optString("album"),
                    duration = o.optString("duration")
                )
            )
        }
        return out
    }

    fun enqueue(ctx: Context, id: String, label: String, tracksJson: String): Boolean {
        val tracks = runCatching { parseTracks(JSONArray(tracksJson)) }.getOrDefault(emptyList())
        if (id.isBlank() || tracks.isEmpty()) return false
        ensureRestored(ctx)
        synchronized(lock) {
            val existing = batches[id]
            if (existing != null && !existing.finished) return true
            batches[id] = Batch(id, label.ifBlank { "Playlist" }, tracks)
            persistLocked(ctx)
        }
        ensureRunner(ctx)
        emit(ctx, true)
        return true
    }

    /** Restaura lotes pendientes si el proceso fue reiniciado. */
    fun ensureRestored(ctx: Context) {
        if (restored) return
        synchronized(lock) {
            if (restored) return
            restored = true
            runCatching {
                val f = KrakenOfflineManager.batchStateFile(ctx)
                if (!f.isFile) return@runCatching
                val root = JSONObject(f.readText())
                val arr = root.optJSONArray("batches") ?: return@runCatching
                for (i in 0 until arr.length()) {
                    val o = arr.optJSONObject(i) ?: continue
                    val id = o.optString("id")
                    if (id.isBlank() || batches.containsKey(id)) continue
                    val tracks = parseTracks(o.optJSONArray("tracks") ?: JSONArray())
                    val b = Batch(id, o.optString("label", "Playlist"), tracks)
                    b.cancelled = o.optBoolean("cancelled", false)
                    b.finished = o.optBoolean("finished", false)
                    if (b.finished) {
                        b.done = o.optInt("done")
                        b.failed = o.optInt("failed")
                        o.optJSONArray("finished_paths")?.let { a -> for (k in 0 until a.length()) b.finishedPaths.add(a.optString(k)) }
                        o.optJSONArray("failed_paths")?.let { a -> for (k in 0 until a.length()) b.failedPaths.add(a.optString(k)) }
                    }
                    batches[id] = b
                }
            }
        }
    }

    /** Reanuda trabajos pendientes (llamado por el servicio al reiniciarse). */
    fun resumePending(ctx: Context) {
        ensureRestored(ctx)
        val hasPending = synchronized(lock) { batches.values.any { !it.finished && !it.cancelled } }
        if (hasPending) ensureRunner(ctx)
    }

    fun hasActive(): Boolean = synchronized(lock) { batches.values.any { !it.finished && !it.cancelled } }

    private fun ensureRunner(ctx: Context) {
        synchronized(lock) {
            if (runner?.isAlive == true) return
            val appCtx = ctx.applicationContext
            runner = Thread({ runLoop(appCtx) }, "kraken-dl-runner").also {
                it.isDaemon = true
                it.start()
            }
        }
    }

    private fun runLoop(ctx: Context) {
        while (true) {
            val next = synchronized(lock) {
                val n = batches.values.firstOrNull { !it.finished && !it.cancelled }
                if (n == null) runner = null
                n
            }
            if (next == null) break
            runBatch(ctx, next)
        }
        emit(ctx, true)
        idleListener?.invoke()
    }

    private fun runBatch(ctx: Context, batch: Batch) {
        val pool = Executors.newFixedThreadPool(2)
        for (t in batch.tracks) {
            pool.execute {
                if (batch.cancelled) return@execute
                synchronized(lock) { batch.current = t.title.ifBlank { t.path.substringAfterLast('/') } }
                emit(ctx, false)
                val ok = try {
                    KrakenOfflineManager.downloadByUrls(ctx, t.mediaUrl, t.coverUrl, t.size)
                } catch (e: Exception) {
                    false
                }
                synchronized(lock) {
                    if (ok) batch.finishedPaths.add(t.path) else batch.failedPaths.add(t.path)
                    if (!ok) batch.failed++
                    batch.done++
                    persistCounter++
                    if (persistCounter % 5 == 0) persistLocked(ctx)
                }
                if (!ok) {
                    KrakenOfflineManager.appendNativeLog(ctx, "BATCH_TRACK_FAIL", "batch=${batch.id} path=${t.path}")
                }
                emit(ctx, false)
            }
        }
        pool.shutdown()
        runCatching { pool.awaitTermination(6, TimeUnit.HOURS) }
        synchronized(lock) {
            batch.finished = true
            batch.current = ""
            val okCount = batch.finishedPaths.size
            val total = batch.tracks.size
            lastSummary = when {
                batch.cancelled -> "${batch.label}: cancelada ($okCount/$total)"
                batch.failed > 0 -> "${batch.label}: $okCount/$total (${batch.failed} fallaron)"
                else -> "${batch.label}: $okCount/$total listas"
            }
            persistLocked(ctx)
        }
        emit(ctx, true)
    }

    fun cancel(ctx: Context, id: String) {
        ensureRestored(ctx)
        synchronized(lock) {
            batches.values.forEach { b ->
                if (!b.finished && (id == "*" || b.id == id)) {
                    b.cancelled = true
                }
            }
            // Lotes que no empezaron se cierran de inmediato
            val running = runner?.isAlive == true
            batches.values.forEach { b ->
                if (b.cancelled && !b.finished && (!running || b.done == 0 && b.current.isEmpty())) {
                    b.finished = true
                }
            }
            persistLocked(ctx)
        }
        emit(ctx, true)
    }

    fun ack(ctx: Context, id: String) {
        ensureRestored(ctx)
        synchronized(lock) {
            val b = batches[id]
            if (b != null && b.finished) batches.remove(id)
            persistLocked(ctx)
        }
        emit(ctx, true)
    }

    private fun batchToJson(b: Batch, full: Boolean, withTracks: Boolean): JSONObject {
        val o = JSONObject()
            .put("id", b.id)
            .put("label", b.label)
            .put("total", b.tracks.size)
            .put("done", b.done)
            .put("failed", b.failed)
            .put("current", b.current)
            .put("cancelled", b.cancelled)
            .put("finished", b.finished)
        if (full) {
            o.put("finished_paths", JSONArray(b.finishedPaths))
            o.put("failed_paths", JSONArray(b.failedPaths))
            val meta = JSONArray()
            val okSet = b.finishedPaths.toHashSet()
            for (t in b.tracks) {
                if (t.path in okSet) {
                    meta.put(
                        JSONObject()
                            .put("path", t.path)
                            .put("title", t.title)
                            .put("artist", t.artist)
                            .put("album", t.album)
                            .put("duration", t.duration)
                    )
                }
            }
            o.put("finished_tracks", meta)
        }
        if (withTracks) {
            val arr = JSONArray()
            for (t in b.tracks) {
                arr.put(
                    JSONObject()
                        .put("path", t.path)
                        .put("media_url", t.mediaUrl)
                        .put("cover_url", t.coverUrl)
                        .put("size", t.size)
                        .put("title", t.title)
                        .put("artist", t.artist)
                        .put("album", t.album)
                        .put("duration", t.duration)
                )
            }
            o.put("tracks", arr)
        }
        return o
    }

    fun stateJson(ctx: Context, full: Boolean): String {
        ensureRestored(ctx)
        synchronized(lock) {
            val arr = JSONArray()
            batches.values.forEach { arr.put(batchToJson(it, full, false)) }
            return JSONObject().put("batches", arr).put("active", hasActive()).toString()
        }
    }

    private fun persistLocked(ctx: Context) {
        runCatching {
            val arr = JSONArray()
            batches.values.forEach { arr.put(batchToJson(it, true, true)) }
            KrakenOfflineManager.batchStateFile(ctx).writeText(JSONObject().put("batches", arr).toString())
        }
    }

    private fun emit(ctx: Context, force: Boolean) {
        val now = System.currentTimeMillis()
        if (!force && now - lastEmit < 400L) return
        lastEmit = now
        val json: String
        val snap: Snapshot
        synchronized(lock) {
            val arr = JSONArray()
            batches.values.forEach { arr.put(batchToJson(it, false, false)) }
            json = JSONObject().put("batches", arr).put("active", hasActive()).toString()
            val active = batches.values.firstOrNull { !it.finished && !it.cancelled }
            val queued = batches.values.count { !it.finished && !it.cancelled }
            snap = if (active != null) {
                Snapshot(active.label, active.tracks.size, active.done, active.failed, active.current, queued)
            } else {
                Snapshot("", 0, 0, 0, "", 0)
            }
        }
        runCatching { progressListener?.invoke(json) }
        runCatching { notificationListener?.invoke(snap) }
    }
}
