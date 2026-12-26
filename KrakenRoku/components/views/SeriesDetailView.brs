sub init()
    m.focusAnchor = m.top.findNode("focusAnchor")
    m.backdrop = m.top.findNode("backdrop")
    m.titleLbl = m.top.findNode("titleLbl")
    m.metaLbl = m.top.findNode("metaLbl")
    m.overviewLbl = m.top.findNode("overviewLbl")
    m.btnContBg = m.top.findNode("btnContBg")
    m.btnContIcon = m.top.findNode("btnContIcon")
    m.btnContLbl = m.top.findNode("btnContLbl")
    m.btnAudio = m.top.findNode("btnAudio")
    m.btnWl = m.top.findNode("btnWl")
    m.seasonClip = m.top.findNode("seasonClip")
    m.seasonTrack = m.top.findNode("seasonTrack")
    m.epGrid = m.top.findNode("epGrid")
    m.loadingLbl = m.top.findNode("loadingLbl")

    m.epGrid.observeField("itemSelected", "onEpSelected")

    m.focusArea = 0
    m.btnIdx = 0
    m.seasonNames = []
    m.seasonNodes = []
    m.seasonIdx = 0
    m.activeSeasonIdx = 0
    m.seasonScrollX = 0
    m.seasonsMap = {}
    m.currentEps = []
    m.resumeEp = invalid
    m.allEps = []
    m.keepPlace = false
    m.posterUri = ""
    m.audioTracks = []
    m.audioPos = -1
    m.selectedAudioIdx = -1
    m.tracksMediaId = 0
end sub

sub clearSeasonShelf()
    if m.seasonTrack <> invalid
        cnt = m.seasonTrack.getChildCount()
        if cnt > 0 then m.seasonTrack.removeChildrenIndex(cnt, 0)
        m.seasonTrack.translation = [0, 0]
    end if
    m.seasonNodes = []
    m.seasonIdx = 0
    m.activeSeasonIdx = 0
    m.seasonScrollX = 0
end sub

sub focusView()
    if m.focusArea = 2 and m.currentEps.Count() > 0
        m.epGrid.setFocus(true)
    else
        m.focusAnchor.setFocus(true)
    end if
end sub

sub clearTextures()
    m.backdrop.uri = ""
    clearSeasonShelf()
    m.epGrid.content = invalid
end sub

sub updateSeriesMeta(s as object, sCnt as integer, eCnt as integer)
    m.metaLbl.text = metaLineFor({ kind: "series", vote_average: s.vote_average, year: s.year, genres: s.genres, season_count: sCnt, episode_count: eCnt })
end sub

sub onSeriesChanged()
    s = m.top.seriesData
    if s = invalid then return
    m.focusArea = 0
    m.btnIdx = 0
    m.audioTracks = []
    m.audioPos = -1
    m.selectedAudioIdx = -1
    m.tracksMediaId = 0
    m.btnAudio.label = "Audio"
    m.btnAudio.accented = false
    m.keepPlace = false
    if m.top.visible then m.focusAnchor.setFocus(true)
    m.titleLbl.text = cleanText(s.title)

    updateSeriesMeta(s, intVal(s.season_count), intVal(s.episode_count))

    ov = asStr(s.overview)
    if ov <> ""
        m.overviewLbl.text = cleanText(ov)
    else
        m.overviewLbl.text = "Cargando sinopsis…"
    end if

    p = asStr(s.poster)
    if p = "" then p = asStr(s.path)
    m.posterUri = "pkg:/images/poster_placeholder.png"
    if p <> "" then m.posterUri = buildSafeUrl(m.top.serverUrl, "/api/tv/poster/" + p, "hd=1")
    bdu = asStr(s.backdrop_url)
    if bdu <> ""
        m.backdrop.uri = bdu
    else
        bd = asStr(s.backdrop)
        if Left(bd, 4) = "http"
            m.backdrop.uri = buildSafeUrl(m.top.serverUrl, bd)
        else if Left(bd, 1) = "/"
            m.backdrop.uri = "https://image.tmdb.org/t/p/w1280" + bd
        else
            m.backdrop.uri = m.posterUri
        end if
    end if

    onWatchlistStateChanged()
    m.loadingLbl.text = "Cargando episodios…"
    m.loadingLbl.visible = true
    clearSeasonShelf()
    m.epGrid.content = invalid
    updateButtons()

    requestEpisodes()
end sub

sub refreshAfterPlayback()
    m.keepPlace = true
    requestEpisodes()
end sub

sub requestEpisodes()
    s = m.top.seriesData
    if s = invalid then return
    task = CreateObject("roSGNode", "KrakenApiTask")
    task.action = "episodes"
    task.payload = { path: asStr(s.path), tmdbId: intVal(s.tmdb_id) }
    task.observeField("response", "onEpisodesLoaded")
    m.epTask = task
    task.control = "RUN"
end sub

sub onEpisodesLoaded(event as object)
    if m.epTask = invalid then return
    if not m.epTask.isSameNode(event.getRoSGNode()) then return
    m.loadingLbl.visible = false
    res = event.getData()
    if res = invalid then return
    if not boolVal(res.ok) or res.data = invalid
        if not m.keepPlace
            m.loadingLbl.text = "No se pudieron cargar los episodios: " + cleanText(res.error)
            m.loadingLbl.visible = true
        end if
        return
    end if
    d = res.data
    if asStr(d.overview) <> "" then m.overviewLbl.text = cleanText(d.overview)
    bdUrl = asStr(d.backdrop_url)
    if bdUrl <> ""
        m.backdrop.uri = buildSafeUrl(m.top.serverUrl, bdUrl)
    end if

    m.seasonsMap = {}
    m.seasonNames = []
    items = d.items
    m.allEps = []
    if arrCount(items) > 0 then m.allEps = items
    if arrCount(items) > 0
        for each ep in items
            sn = "Episodios"
            if asStr(ep.season) <> "" then sn = cleanText(ep.season)
            if m.seasonsMap[sn] = invalid
                m.seasonsMap[sn] = []
                m.seasonNames.Push(sn)
            end if
            m.seasonsMap[sn].Push(ep)
        end for
    end if

    sObj = m.top.seriesData
    if sObj <> invalid
        sCnt = m.seasonNames.Count()
        eCnt = arrCount(items)
        if intVal(d.season_count) > sCnt then sCnt = intVal(d.season_count)
        updateSeriesMeta(sObj, sCnt, eCnt)
    end if

    m.resumeEp = d.resume_episode
    if m.resumeEp = invalid
        if arrCount(items) > 0 then m.resumeEp = items[0]
    end if
    if m.resumeEp <> invalid
        if intVal(m.resumeEp.progress_seconds) > 0
            m.btnContLbl.text = "Reanudar · " + cleanText(m.resumeEp.title)
        else
            m.btnContLbl.text = cleanText(m.resumeEp.title)
        end if
        epMid = intVal(m.resumeEp.id)
        if epMid > 0 and not m.keepPlace
            m.tracksMediaId = epMid
            tTask = CreateObject("roSGNode", "KrakenApiTask")
            tTask.action = "mediaTracks"
            tTask.payload = { mediaId: epMid }
            tTask.observeField("response", "onTracksLoaded")
            m.tracksTask = tTask
            tTask.control = "RUN"
        end if
    end if

    if m.keepPlace
        ' De vuelta de un episodio: misma temporada y mismo episodio.
        m.keepPlace = false
        if m.activeSeasonIdx >= m.seasonNames.Count() then m.activeSeasonIdx = 0
        at = intVal(m.epGrid.itemFocused)
        renderSeasons(m.activeSeasonIdx)
        if m.seasonNames.Count() > 0 then renderEpisodes(m.seasonNames[m.activeSeasonIdx])
        if at > 0 and at < m.currentEps.Count() then m.epGrid.jumpToItem = at
        return
    end if

    ' Se abre en la temporada donde te quedaste.
    m.seasonIdx = 0
    if m.resumeEp <> invalid
        for i = 0 to m.seasonNames.Count() - 1
            for each ep in m.seasonsMap[m.seasonNames[i]]
                if intVal(ep.id) = intVal(m.resumeEp.id) then m.seasonIdx = i
            end for
        end for
    end if
    renderSeasons(m.seasonIdx)
    if m.seasonNames.Count() > 0 then renderEpisodes(m.seasonNames[m.seasonIdx])
end sub

sub onTracksLoaded(event as object)
    res = event.getData()
    if res = invalid or not boolVal(res.ok) then return
    if intVal(res.mediaId) <> m.tracksMediaId then return
    if arrCount(res.audioTracks) > 0
        m.audioTracks = res.audioTracks
        m.audioPos = -1
        m.selectedAudioIdx = -1
        updateAudioButtonText()
    end if
end sub

sub updateAudioButtonText()
    if m.audioPos < 0 or m.audioPos >= m.audioTracks.Count()
        m.selectedAudioIdx = -1
        m.btnAudio.label = "Audio"
    else
        trk = m.audioTracks[m.audioPos]
        m.selectedAudioIdx = m.audioPos
        lbl = cleanText(trk.language)
        if lbl = "" then lbl = cleanText(trk.title)
        m.btnAudio.label = lbl
    end if
    m.btnAudio.accented = (m.selectedAudioIdx >= 0)
end sub

sub cycleAudioSelection()
    if m.audioTracks.Count() = 0 then return
    m.audioPos = m.audioPos + 1
    if m.audioPos >= m.audioTracks.Count()
        m.audioPos = -1
    end if
    updateAudioButtonText()
end sub

sub onWatchlistStateChanged()
    inList = boolVal(m.top.inWatchlist)
    m.btnWl.accented = inList
    if inList then m.btnWl.icon = "ic_check" else m.btnWl.icon = "ic_plus"
    updateButtons()
end sub

sub triggerToggleWatchlist()
    s = m.top.seriesData
    if s = invalid then return
    p = asStr(s.path).Replace("\", "/").Trim()
    while Right(p, 1) = "/"
        p = Left(p, Len(p) - 1)
    end while
    if p = "" then return
    task = CreateObject("roSGNode", "KrakenApiTask")
    task.action = "toggleWatchlist"
    task.payload = { itemKey: watchlistKeyFor({ kind: "series", path: p }), mediaPath: p }
    task.observeField("response", "onWatchlistToggled")
    m.wlTask = task
    task.control = "RUN"
end sub

sub onWatchlistToggled(event as object)
    res = event.getData()
    if res = invalid or not boolVal(res.ok) then return
    m.top.inWatchlist = boolVal(res.in_watchlist)
    m.top.watchlistChanged = { item_key: asStr(res.item_key), in_watchlist: boolVal(res.in_watchlist) }
end sub

sub renderSeasons(activeIdx as integer)
    m.activeSeasonIdx = activeIdx
    cnt = m.seasonTrack.getChildCount()
    if cnt > 0 then m.seasonTrack.removeChildrenIndex(cnt, 0)
    m.seasonNodes = []

    for i = 0 to m.seasonNames.Count() - 1
        chip = CreateObject("roSGNode", "ChipItem")
        chip.translation = [i * 182, 0]
        node = CreateObject("roSGNode", "ContentNode")
        node.title = m.seasonNames[i]
        if i = activeIdx then node.shortdescriptionline1 = "active"
        chip.itemContent = node
        m.seasonTrack.appendChild(chip)
        m.seasonNodes.Push(chip)
    end for
    updateSeasonVisuals()
end sub

sub updateSeasonVisuals()
    inSeasons = (m.focusArea = 1)
    cnt = m.seasonNodes.Count()
    for i = 0 to cnt - 1
        if inSeasons and i = m.seasonIdx
            m.seasonNodes[i].focusPercent = 1.0
        else
            m.seasonNodes[i].focusPercent = 0.0
        end if
    end for

    if cnt = 0
        m.seasonScrollX = 0
        m.seasonTrack.translation = [0, 0]
        return
    end if

    totalW = (cnt * 182) - 14
    maxScroll = totalW - 1736
    if maxScroll < 0 then maxScroll = 0

    targetX = m.seasonIdx * 182
    if targetX < m.seasonScrollX
        m.seasonScrollX = targetX
    else if targetX + 168 > m.seasonScrollX + 1736
        m.seasonScrollX = targetX + 168 - 1736
    end if
    if m.seasonScrollX < 0 then m.seasonScrollX = 0
    if m.seasonScrollX > maxScroll then m.seasonScrollX = maxScroll
    m.seasonTrack.translation = [-m.seasonScrollX, 0]
end sub

sub renderEpisodes(seasonName as string)
    m.currentEps = m.seasonsMap[seasonName]
    if m.currentEps = invalid then m.currentEps = []
    root = CreateObject("roSGNode", "ContentNode")
    for each ep in m.currentEps
        node = root.createChild("ContentNode")
        node.title = cleanText(ep.title)
        thumb = asStr(ep.thumbnail)
        if thumb = "" then thumb = asStr(ep.poster)
        if thumb <> ""
            if Left(thumb, 1) = "/"
                node.hdposterurl = buildSafeUrl(m.top.serverUrl, thumb)
            else
                node.hdposterurl = buildSafeUrl(m.top.serverUrl, "/api/tv/poster/" + thumb, "hd=1")
            end if
        else
            node.hdposterurl = m.posterUri
        end if
        durTxt = ""
        durSec = intVal(ep.duration_seconds)
        if durSec > 60
            durTxt = Int(durSec / 60).ToStr().Trim() + " min"
        end if
        node.shortdescriptionline1 = durTxt
        pct = 0
        progSec = intVal(ep.progress_seconds)
        if progSec > 0
            if durSec > 0
                pct = Int((progSec * 100) / durSec)
                if pct < 5 then pct = 5
                if pct > 100 then pct = 100
            end if
        end if
        node.bookmarkposition = pct
    end for
    m.epGrid.content = root
end sub

sub onEpSelected(event as object)
    idx = intVal(event.getData())
    if idx < 0 or idx >= m.currentEps.Count() then return
    ep = m.currentEps[idx]
    startSec = intVal(ep.progress_seconds)
    epDur = intVal(ep.duration_seconds)
    if epDur > 60 and startSec >= epDur * 0.93 then startSec = 0
    m.top.playRequest = { video: ep, startSeconds: startSec, audioIdx: m.selectedAudioIdx, queue: m.allEps }
end sub

sub updateButtons()
    f = -1
    if m.focusArea = 0 then f = m.btnIdx
    if f = 0 then m.btnContBg.blendColor = "0xFFFFFFFF" else m.btnContBg.blendColor = "0x34D399FF"
    m.btnAudio.focused = (f = 1)
    m.btnWl.focused = (f = 2)
end sub

function onKeyEvent(key as string, press as boolean) as boolean
    if not press then return false
    if key = "back"
        m.top.closeRequested = true
        return true
    end if

    if m.focusArea = 0
        if key = "left"
            if m.btnIdx > 0 then m.btnIdx = m.btnIdx - 1
            updateButtons()
            return true
        else if key = "right"
            if m.btnIdx < 2 then m.btnIdx = m.btnIdx + 1
            updateButtons()
            return true
        else if key = "up"
            return true
        else if key = "down"
            if m.seasonNodes.Count() > 0
                m.focusArea = 1
                updateButtons()
                updateSeasonVisuals()
            else if m.currentEps.Count() > 0
                m.focusArea = 2
                updateButtons()
                m.epGrid.jumpToItem = 0
                m.epGrid.setFocus(true)
            end if
            return true
        else if key = "play"
            if m.resumeEp <> invalid
                m.top.playRequest = { video: m.resumeEp, startSeconds: intVal(m.resumeEp.progress_seconds), audioIdx: m.selectedAudioIdx, queue: m.allEps }
            end if
            return true
        else if key = "OK"
            if m.btnIdx = 0
                if m.resumeEp <> invalid
                    m.top.playRequest = { video: m.resumeEp, startSeconds: intVal(m.resumeEp.progress_seconds), audioIdx: m.selectedAudioIdx, queue: m.allEps }
                end if
            else if m.btnIdx = 1
                cycleAudioSelection()
            else if m.btnIdx = 2
                triggerToggleWatchlist()
            end if
            return true
        end if
        return true
    else if m.focusArea = 1
        if key = "up"
            m.focusArea = 0
            m.focusAnchor.setFocus(true)
            updateSeasonVisuals()
            updateButtons()
            return true
        else if key = "down" or key = "OK"
            if m.seasonIdx <> m.activeSeasonIdx and m.seasonIdx >= 0 and m.seasonIdx < m.seasonNames.Count()
                renderSeasons(m.seasonIdx)
                renderEpisodes(m.seasonNames[m.seasonIdx])
            end if
            if m.currentEps.Count() > 0
                m.focusArea = 2
                updateSeasonVisuals()
                m.epGrid.jumpToItem = 0
                m.epGrid.setFocus(true)
            end if
            return true
        else if key = "left"
            if m.seasonIdx > 0
                m.seasonIdx = m.seasonIdx - 1
                renderSeasons(m.seasonIdx)
                renderEpisodes(m.seasonNames[m.seasonIdx])
            end if
            return true
        else if key = "right"
            if m.seasonIdx < m.seasonNodes.Count() - 1
                m.seasonIdx = m.seasonIdx + 1
                renderSeasons(m.seasonIdx)
                renderEpisodes(m.seasonNames[m.seasonIdx])
            end if
            return true
        end if
        return true
    else if m.focusArea = 2
        eIdx = intVal(m.epGrid.itemFocused)
        if key = "up"
            if eIdx <= 0
                if m.seasonNodes.Count() > 0
                    m.focusArea = 1
                    m.focusAnchor.setFocus(true)
                    updateSeasonVisuals()
                else
                    m.focusArea = 0
                    m.focusAnchor.setFocus(true)
                    updateButtons()
                end if
                return true
            end if
            return false
        else if key = "down"
            if eIdx >= m.currentEps.Count() - 1 then return true
            return false
        else if key = "left" or key = "right"
            return true
        end if
    end if
    return false
end function
