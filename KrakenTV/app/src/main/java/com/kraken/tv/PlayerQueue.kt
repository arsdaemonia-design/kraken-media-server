package com.kraken.tv

object PlayerQueue {
    var tracks: List<MusicTrack> = emptyList()
    var currentIndex: Int = 0
    private val history = ArrayDeque<MusicTrack>()
    private var currentTrack: MusicTrack? = null

    fun setQueue(list: List<MusicTrack>, current: MusicTrack) {
        currentTrack?.let { prev ->
            if (prev.id != current.id && prev.path != current.path) {
                if (history.lastOrNull()?.path != prev.path) {
                    history.addLast(prev)
                    if (history.size > 50) history.removeFirst()
                }
            }
        }
        tracks = list
        val idx = list.indexOfFirst { it.id == current.id || (it.path.isNotBlank() && it.path == current.path) }
        currentIndex = if (idx >= 0) idx else 0
        currentTrack = current
    }

    fun hasNext(): Boolean = tracks.isNotEmpty() && currentIndex + 1 < tracks.size

    fun hasPrevious(): Boolean = history.isNotEmpty() || (tracks.isNotEmpty() && currentIndex - 1 >= 0)

    fun next(): MusicTrack? {
        if (hasNext()) {
            currentTrack?.let { prev ->
                if (history.lastOrNull()?.path != prev.path) {
                    history.addLast(prev)
                    if (history.size > 50) history.removeFirst()
                }
            }
            currentIndex++
            val nextTrack = tracks[currentIndex]
            currentTrack = nextTrack
            return nextTrack
        }
        return null
    }

    fun previous(): MusicTrack? {
        if (history.isNotEmpty()) {
            val prevTrack = history.removeLast()
            val idx = tracks.indexOfFirst { it.id == prevTrack.id || (it.path.isNotBlank() && it.path == prevTrack.path) }
            if (idx >= 0) {
                currentIndex = idx
            }
            currentTrack = prevTrack
            return prevTrack
        }
        if (tracks.isNotEmpty() && currentIndex - 1 >= 0) {
            currentIndex--
            val prevTrack = tracks[currentIndex]
            currentTrack = prevTrack
            return prevTrack
        }
        return null
    }
}
