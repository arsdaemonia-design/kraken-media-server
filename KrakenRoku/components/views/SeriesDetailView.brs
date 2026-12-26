sub init()
    m.focusAnchor = m.top.findNode("focusAnchor")
    m.backdrop = m.top.findNode("backdrop")
    m.poster = m.top.findNode("poster")
    m.titleLbl = m.top.findNode("titleLbl")
    m.detPill0Bg = m.top.findNode("detPill0Bg")
    m.detPill0Lbl = m.top.findNode("detPill0Lbl")
    m.detPill1Bg = m.top.findNode("detPill1Bg")
    m.detPill1Lbl = m.top.findNode("detPill1Lbl")
    m.seriesCountLbl = m.top.findNode("seriesCountLbl")
    m.metaLbl = m.top.findNode("metaLbl")
    m.overviewLbl = m.top.findNode("overviewLbl")
    m.btnContBg = m.top.findNode("btnContBg")
    m.btnContIcon = m.top.findNode("btnContIcon")
    m.btnContLbl = m.top.findNode("btnContLbl")
    m.btnAudioBg = m.top.findNode("btnAudioBg")
    m.btnAudioIcon = m.top.findNode("btnAudioIcon")
    m.btnAudioLbl = m.top.findNode("btnAudioLbl")
    m.btnWlBg = m.top.findNode("btnWlBg")
    m.btnWlLbl = m.top.findNode("btnWlLbl")
    m.btnCloseBg = m.top.findNode("btnCloseBg")
    m.btnCloseLbl = m.top.findNode("btnCloseLbl")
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
    m.poster.uri = ""
    clearSeasonShelf()
    m.epGrid.content = invalid
end sub

sub updateSeriesPills(s as object, sCnt as integer, eCnt as integer)
    if numVal(s.vote_average) > 0
        m.detPill0Bg.visible = true
        m.detPill0Lbl.visible = true
        m.detPill0Lbl.text = "★ " + Left(asStr(s.vote_average), 3)
    else
        m.detPill0Bg.visible = false
        m.detPill0Lbl.visible = false
    end if
    yr = asStr(s.year)
    if yr <> ""
        m.detPill1Bg.visible = true
        m.detPill1Lbl.visible = true
        m.detPill1Lbl.text = yr
        if m.detPill0Bg.visible
            m.detPill1Bg.translation = [458, 166]
            m.detPill1Lbl.translation = [464, 166]
            m.seriesCountLbl.translation = [608, 166]
        else
            m.detPill1Bg.translation = [312, 166]
            m.detPill1Lbl.translation = [318, 166]
            m.seriesCountLbl.translation = [462, 166]
        end if
    else
        m.detPill1Bg.visible = false
        m.detPill1Lbl.visible = false
        if m.detPill0Bg.visible
            m.seriesCountLbl.translation = [462, 166]
        else
            m.seriesCountLbl.translation = [312, 166]
        end if
    end if

    if sCnt > 1 and eCnt > 0
        m.seriesCountLbl.text = sCnt.ToStr().Trim() + " temporadas  •  " + eCnt.ToStr().Trim() + " episodios"
    else if eCnt > 0
        m.seriesCountLbl.text = eCnt.ToStr().Trim() + " episodios"
    else
        m.seriesCountLbl.text = ""
    end if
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
    if m.btnAudioLbl <> invalid then m.btnAudioLbl.text = "Audio: Auto"
    if m.top.visible then m.focusAnchor.setFocus(true)
    m.titleLbl.text = cleanText(s.title)

    updateSeriesPills(s, intVal(s.season_count), intVal(s.episode_count))

    parts = []
    if asStr(s.country) <> "" then parts.Push(asStr(s.country).Split(",")[0].Trim())
    if arrCount(s.genres) > 0 then parts.Push(cleanText(s.genres.Join(" · ")))
    m.metaLbl.text = parts.Join("  •  ")
    ov = asStr(s.overview)
    if ov <> ""
        m.overviewLbl.text = cleanText(ov)
    else
        m.overviewLbl.text = "Cargando sinopsis…"
    end if

    p = asStr(s.poster)
    if p = "" then p = asStr(s.path)
    if p <> ""
        m.poster.uri = buildSafeUrl(m.top.serverUrl, "/api/tv/poster/" + p, "hd=1")
    else
        m.poster.uri = "pkg:/images/poster_placeholder.png"
    end if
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
            m.backdrop.uri = m.poster.uri
        end if
    end if

    onWatchlistStateChanged()
    m.loadingLbl.visible = true
    clearSeasonShelf()
    m.epGrid.content = invalid
    updateButtons()

    task = CreateObject("roSGNode", "KrakenApiTask")
    task.action = "episodes"
    task.payload = { path: asStr(s.path), tmdbId: intVal(s.tmdb_id) }
    task.observeField("response", "onEpisodesLoaded")
    m.epTask = task
    task.control = "RUN"
end sub

sub onEpisodesLoaded(event as object)
    m.loadingLbl.visible = false
    res = event.getData()
    if res = invalid then return
    if not boolVal(res.ok) then return
    if res.data = invalid then return
    d = res.data
    if asStr(d.overview) <> "" then m.overviewLbl.text = cleanText(d.overview)
    bdUrl = asStr(d.backdrop_url)
    if bdUrl <> ""
        m.backdrop.uri = buildSafeUrl(m.top.serverUrl, bdUrl)
    end if

    m.seasonsMap = {}
    m.seasonNames = []
    items = d.items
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
        updateSeriesPills(sObj, sCnt, eCnt)
    end if

    m.resumeEp = d.resume_episode
    if m.resumeEp = invalid
        if arrCount(items) > 0 then m.resumeEp = items[0]
    end if
    if m.resumeEp <> invalid
        if intVal(m.resumeEp.progress_seconds) > 0
            m.btnContLbl.text = "Reanudar: " + cleanText(m.resumeEp.title)
        else
            m.btnContLbl.text = "Ver: " + cleanText(m.resumeEp.title)
        end if
        epMid = intVal(m.resumeEp.id)
        if epMid > 0
            m.tracksMediaId = epMid
            tTask = CreateObject("roSGNode", "KrakenApiTask")
            tTask.action = "mediaTracks"
            tTask.payload = { mediaId: epMid }
            tTask.observeField("response", "onTracksLoaded")
            m.tracksTask = tTask
            tTask.control = "RUN"
        end if
    end if

    m.seasonIdx = 0
    renderSeasons(0)
    if m.seasonNames.Count() > 0 then renderEpisodes(m.seasonNames[0])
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
    if m.btnAudioLbl = invalid then return
    cnt = m.audioTracks.Count()
    if m.audioPos < 0 or m.audioPos >= cnt
        m.selectedAudioIdx = -1
        if cnt > 1
            m.btnAudioLbl.text = "Audio: Auto (" + cnt.ToStr().Trim() + ")"
        else
            m.btnAudioLbl.text = "Audio: Auto"
        end if
    else
        trk = m.audioTracks[m.audioPos]
        m.selectedAudioIdx = intVal(trk.index)
        lbl = cleanText(trk.title)
        if Len(lbl) > 20 then lbl = Left(lbl, 19) + "…"
        m.btnAudioLbl.text = lbl
    end if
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
    if m.btnWlLbl = invalid then return
    if boolVal(m.top.inWatchlist)
        m.btnWlLbl.text = "En Por ver"
    else
        m.btnWlLbl.text = "+ Por ver"
    end if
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
    task.payload = { itemKey: p, mediaPath: p }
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
            node.hdposterurl = m.poster.uri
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
    m.top.playRequest = { video: ep, startSeconds: startSec, audioIdx: m.selectedAudioIdx }
end sub

sub updateButtons()
    if m.focusArea = 0 and m.btnIdx = 0
        m.btnContBg.blendColor = "0xFFFFFFFF"
    else
        m.btnContBg.blendColor = "0x10B981FF"
    end if
    m.btnContLbl.color = "0x05070BFF"
    m.btnContIcon.blendColor = "0x05070BFF"

    if m.focusArea = 0 and m.btnIdx = 1
        m.btnAudioBg.blendColor = "0xFFFFFFFF"
        m.btnAudioLbl.color = "0x05070BFF"
        m.btnAudioIcon.blendColor = "0x05070BFF"
    else
        m.btnAudioBg.blendColor = "0x1E293BD8"
        m.btnAudioLbl.color = "0xFFFFFFFF"
        m.btnAudioIcon.blendColor = "0x34D399FF"
    end if

    if m.focusArea = 0 and m.btnIdx = 2
        m.btnWlBg.blendColor = "0xFFFFFFFF"
        m.btnWlLbl.color = "0x05070BFF"
    else if boolVal(m.top.inWatchlist)
        m.btnWlBg.blendColor = "0xF59E0B55"
        m.btnWlLbl.color = "0xFDE68AFF"
    else
        m.btnWlBg.blendColor = "0x1E293BD8"
        m.btnWlLbl.color = "0xFFFFFFFF"
    end if

    if m.focusArea = 0 and m.btnIdx = 3
        m.btnCloseBg.blendColor = "0xFFFFFFFF"
        m.btnCloseLbl.color = "0x05070BFF"
    else
        m.btnCloseBg.blendColor = "0x1E293BD8"
        m.btnCloseLbl.color = "0xFFFFFFFF"
    end if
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
            if m.btnIdx < 3 then m.btnIdx = m.btnIdx + 1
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
                m.top.playRequest = { video: m.resumeEp, startSeconds: intVal(m.resumeEp.progress_seconds), audioIdx: m.selectedAudioIdx }
            end if
            return true
        else if key = "OK"
            if m.btnIdx = 0
                if m.resumeEp <> invalid
                    m.top.playRequest = { video: m.resumeEp, startSeconds: intVal(m.resumeEp.progress_seconds), audioIdx: m.selectedAudioIdx }
                end if
            else if m.btnIdx = 1
                cycleAudioSelection()
            else if m.btnIdx = 2
                triggerToggleWatchlist()
            else if m.btnIdx = 3
                m.top.closeRequested = true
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
