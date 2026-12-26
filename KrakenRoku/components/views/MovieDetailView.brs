sub init()
    m.focusAnchor = m.top.findNode("focusAnchor")
    m.backdrop = m.top.findNode("backdrop")
    m.poster = m.top.findNode("poster")
    m.eyebrowLbl = m.top.findNode("eyebrowLbl")
    m.titleLbl = m.top.findNode("titleLbl")
    m.metaLbl = m.top.findNode("metaLbl")
    m.overviewLbl = m.top.findNode("overviewLbl")
    m.creditsLbl = m.top.findNode("creditsLbl")
    m.btnPlayBg = m.top.findNode("btnPlayBg")
    m.btnPlayIcon = m.top.findNode("btnPlayIcon")
    m.btnPlayLbl = m.top.findNode("btnPlayLbl")
    m.btnAudioBg = m.top.findNode("btnAudioBg")
    m.btnAudioIcon = m.top.findNode("btnAudioIcon")
    m.btnAudioLbl = m.top.findNode("btnAudioLbl")
    m.btnWlBg = m.top.findNode("btnWlBg")
    m.btnWlLbl = m.top.findNode("btnWlLbl")
    m.btnRestartBg = m.top.findNode("btnRestartBg")
    m.btnRestartLbl = m.top.findNode("btnRestartLbl")
    m.btnCloseBg = m.top.findNode("btnCloseBg")
    m.btnCloseLbl = m.top.findNode("btnCloseLbl")
    m.simTitleLbl = m.top.findNode("simTitleLbl")
    m.simClip = m.top.findNode("simClip")
    m.simTrack = m.top.findNode("simTrack")
    m.detPills = []
    for i = 0 to 3
        m.detPills.Push({
            bg: m.top.findNode("detPill" + i.ToStr().Trim() + "Bg"),
            lbl: m.top.findNode("detPill" + i.ToStr().Trim() + "Lbl")
        })
    end for

    m.btnIdx = 0
    m.hasResume = false
    m.audioTracks = []
    m.audioPos = -1
    m.selectedAudioIdx = -1
    m.inSimGrid = false
    m.simItems = []
    m.simNodes = []
    m.simIdx = 0
    m.simScrollX = 0
    m.simPickClock = invalid
end sub

function posterUrl(v as object) as string
    if v = invalid then return "pkg:/images/poster_placeholder.png"
    hd = asStr(v.poster_hd_url)
    if hd <> "" then return hd
    pu = asStr(v.poster_url)
    if pu <> "" then return pu
    p = asStr(v.poster)
    if p = "" then p = asStr(v.path)
    if p = "" then return "pkg:/images/poster_placeholder.png"
    return buildSafeUrl(m.top.serverUrl, "/api/tv/poster/" + p, "hd=1")
end function

sub clearSimShelf()
    if m.simTrack <> invalid
        cnt = m.simTrack.getChildCount()
        if cnt > 0 then m.simTrack.removeChildrenIndex(cnt, 0)
        m.simTrack.translation = [0, 0]
    end if
    m.simNodes = []
    m.simItems = []
    m.simIdx = 0
    m.simScrollX = 0
end sub

sub focusView()
    m.focusAnchor.setFocus(true)
end sub

sub clearTextures()
    m.backdrop.uri = ""
    m.poster.uri = ""
    clearSimShelf()
end sub

sub onVideoChanged()
    v = m.top.videoData
    if v = invalid then return
    print "[KrakenDetail] opened "; asStr(v.title)
    m.inSimGrid = false
    m.btnIdx = 0
    m.hasResume = (intVal(v.progress_seconds) > 0)
    m.audioTracks = []
    m.audioPos = -1
    m.selectedAudioIdx = -1
    if m.btnAudioLbl <> invalid then m.btnAudioLbl.text = "Audio: Auto"

    col = asStr(v.collection_name)
    if col <> ""
        m.eyebrowLbl.text = UCase(cleanText(col))
    else
        m.eyebrowLbl.text = "PELÍCULA"
    end if
    m.titleLbl.text = cleanText(v.title)

    pills = []
    if numVal(v.vote_average) > 0
        pills.Push({ txt: "★ " + Left(asStr(v.vote_average), 3), tone: "gold" })
    end if
    yr = asStr(v.year)
    if yr <> "" then pills.Push({ txt: yr, tone: "cyan" })
    resStr = asStr(v.resolution)
    if resStr <> "" then pills.Push({ txt: UCase(resStr), tone: "emerald" })
    durSec = intVal(v.duration_seconds)
    if durSec > 60
        mins = Int(durSec / 60)
        if mins >= 60
            pills.Push({ txt: Int(mins / 60).ToStr().Trim() + "h " + (mins mod 60).ToStr().Trim() + "m", tone: "slate" })
        else
            pills.Push({ txt: mins.ToStr().Trim() + "m", tone: "slate" })
        end if
    else if asStr(v.country) <> ""
        pills.Push({ txt: asStr(v.country).Split(",")[0].Trim(), tone: "cyan" })
    end if

    for i = 0 to m.detPills.Count() - 1
        slot = m.detPills[i]
        if i < pills.Count()
            slot.bg.visible = true
            slot.lbl.visible = true
            slot.lbl.text = pills[i].txt
            tone = pills[i].tone
            if tone = "gold"
                slot.bg.blendColor = "0xF59E0B78"
                slot.lbl.color = "0xFDE68AFF"
            else if tone = "emerald"
                slot.bg.blendColor = "0x10B98178"
                slot.lbl.color = "0x6EE7B7FF"
            else if tone = "cyan"
                slot.bg.blendColor = "0x06B6D46E"
                slot.lbl.color = "0x67E8F9FF"
            else
                slot.bg.blendColor = "0x1E293BD8"
                slot.lbl.color = "0xF1F5F9FF"
            end if
        else
            slot.bg.visible = false
            slot.lbl.visible = false
        end if
    end for

    parts = []
    ctry = asStr(v.country)
    if durSec > 60 and ctry <> ""
        parts.Push(ctry.Split(",")[0].Trim())
    end if
    gCnt = arrCount(v.genres)
    if gCnt > 0
        gList = []
        for i = 0 to gCnt - 1
            if i >= 4 then exit for
            gList.Push(cleanText(v.genres[i]))
        end for
        parts.Push(gList.Join(" · "))
    end if
    m.metaLbl.text = parts.Join("  •  ")

    ov = asStr(v.overview)
    if ov <> ""
        m.overviewLbl.text = cleanText(ov)
    else
        m.overviewLbl.text = "Sin sinopsis disponible para este título."
    end if

    cred = []
    dirStr = asStr(v.director)
    if dirStr <> "" then cred.Push("Dirección: " + cleanText(dirStr))
    castStr = asStr(v.cast)
    if castStr <> "" then cred.Push("Reparto: " + cleanText(castStr))
    m.creditsLbl.text = cred.Join("   |   ")

    m.poster.uri = posterUrl(v)
    bdu = asStr(v.backdrop_url)
    if bdu <> ""
        m.backdrop.uri = bdu
    else
        bd = asStr(v.backdrop)
        if Left(bd, 4) = "http"
            m.backdrop.uri = buildSafeUrl(m.top.serverUrl, bd)
        else if Left(bd, 1) = "/"
            m.backdrop.uri = "https://image.tmdb.org/t/p/w780" + bd
        else
            m.backdrop.uri = posterUrl(v)
        end if
    end if

    if m.hasResume
        m.btnPlayLbl.text = "Reanudar"
        m.btnRestartBg.visible = true
        m.btnRestartLbl.visible = true
        m.btnCloseBg.translation = [1260, 312]
        m.btnCloseLbl.translation = [1260, 312]
    else
        m.btnPlayLbl.text = "Reproducir"
        m.btnRestartBg.visible = false
        m.btnRestartLbl.visible = false
        m.btnCloseBg.translation = [1024, 312]
        m.btnCloseLbl.translation = [1024, 312]
    end if
    onWatchlistStateChanged()

    clearSimShelf()
    m.simTitleLbl.visible = false
    m.simClip.visible = false
    updateButtons()

    tTask = CreateObject("roSGNode", "KrakenApiTask")
    tTask.action = "mediaTracks"
    tTask.payload = { mediaId: intVal(v.id) }
    tTask.observeField("response", "onTracksLoaded")
    m.tracksTask = tTask
    tTask.control = "RUN"

    task = CreateObject("roSGNode", "KrakenApiTask")
    task.action = "similar"
    task.payload = { mediaId: intVal(v.id), kidMode: m.top.kidMode }
    task.observeField("response", "onSimilarLoaded")
    m.simTask = task
    task.control = "RUN"
end sub

sub onSimilarLoaded(event as object)
    res = event.getData()
    if res = invalid then return
    if not boolVal(res.ok) then return
    rawCnt = arrCount(res.items)
    if rawCnt = 0 then return

    clearSimShelf()
    for i = 0 to rawCnt - 1
        if i >= 12 then exit for
        it = res.items[i]
        m.simItems.Push(it)

        card = CreateObject("roSGNode", "PosterItem")
        card.translation = [i * 276, 0]
        node = CreateObject("roSGNode", "ContentNode")
        node.title = cleanText(it.title)
        node.hdposterurl = posterUrl(it)
        if asStr(it.kind) = "series"
            node.shortdescriptionline1 = "SERIE"
        else if numVal(it.vote_average) > 0
            node.shortdescriptionline1 = "★ " + Left(asStr(it.vote_average), 3)
        end if
        if asStr(it.year) <> "" then node.shortdescriptionline2 = asStr(it.year)
        card.itemContent = node
        m.simTrack.appendChild(card)
        m.simNodes.Push(card)
    end for

    hasSims = (m.simNodes.Count() > 0)
    m.simTitleLbl.visible = hasSims
    m.simClip.visible = hasSims
    updateSimVisuals()
end sub

sub updateSimVisuals()
    cnt = m.simNodes.Count()
    for i = 0 to cnt - 1
        if m.inSimGrid and i = m.simIdx
            m.simNodes[i].focusPercent = 1.0
        else
            m.simNodes[i].focusPercent = 0.0
        end if
    end for

    if cnt = 0
        m.simScrollX = 0
        m.simTrack.translation = [0, 0]
        return
    end if

    totalW = (cnt * 276) - 30
    maxScroll = totalW - 1744
    if maxScroll < 0 then maxScroll = 0

    targetX = m.simIdx * 276
    if targetX < m.simScrollX
        m.simScrollX = targetX
    else if targetX + 246 > m.simScrollX + 1744
        m.simScrollX = targetX + 246 - 1744
    end if
    if m.simScrollX < 0 then m.simScrollX = 0
    if m.simScrollX > maxScroll then m.simScrollX = maxScroll
    m.simTrack.translation = [-m.simScrollX, 0]
end sub

sub pickSimilarAt(idx as integer)
    if idx < 0 or idx >= m.simItems.Count() then return
    picked = m.simItems[idx]
    m.inSimGrid = false
    m.simPickClock = CreateObject("roTimespan")
    if asStr(picked.kind) = "series"
        m.top.openSeries = picked
    else
        m.top.videoData = picked
        m.focusAnchor.setFocus(true)
        updateButtons()
    end if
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
    v = m.top.videoData
    if v = invalid then return
    p = asStr(v.path).Replace("\", "/").Trim()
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

sub onTracksLoaded(event as object)
    res = event.getData()
    if res = invalid or not boolVal(res.ok) then return
    v = m.top.videoData
    if v = invalid or intVal(res.mediaId) <> intVal(v.id) then return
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

sub updateButtons()
    focusedPlay = (not m.inSimGrid and m.btnIdx = 0)
    focusedAudio = (not m.inSimGrid and m.btnIdx = 1)
    focusedWl = (not m.inSimGrid and m.btnIdx = 2)
    focusedRestart = (not m.inSimGrid and m.hasResume and m.btnIdx = 3)
    closeIdx = 3
    if m.hasResume then closeIdx = 4
    focusedClose = (not m.inSimGrid and m.btnIdx = closeIdx)

    if focusedPlay
        m.btnPlayBg.blendColor = "0x34D399FF"
    else
        m.btnPlayBg.blendColor = "0x10B981FF"
    end if

    if focusedAudio
        m.btnAudioBg.blendColor = "0xFFFFFFFF"
        m.btnAudioLbl.color = "0x05070BFF"
        m.btnAudioIcon.blendColor = "0x05070BFF"
    else
        m.btnAudioBg.blendColor = "0x1E293BD8"
        m.btnAudioLbl.color = "0xFFFFFFFF"
        m.btnAudioIcon.blendColor = "0x34D399FF"
    end if

    if focusedWl
        m.btnWlBg.blendColor = "0xFFFFFFFF"
        m.btnWlLbl.color = "0x05070BFF"
    else if boolVal(m.top.inWatchlist)
        m.btnWlBg.blendColor = "0xF59E0B55"
        m.btnWlLbl.color = "0xFDE68AFF"
    else
        m.btnWlBg.blendColor = "0x1E293BD8"
        m.btnWlLbl.color = "0xFFFFFFFF"
    end if

    if focusedRestart
        m.btnRestartBg.blendColor = "0xFFFFFFFF"
        m.btnRestartLbl.color = "0x05070BFF"
    else
        m.btnRestartBg.blendColor = "0x1E293BD8"
        m.btnRestartLbl.color = "0xFFFFFFFF"
    end if

    if focusedClose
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

    if m.inSimGrid
        if key = "up"
            m.inSimGrid = false
            updateSimVisuals()
            updateButtons()
            return true
        else if key = "down"
            return true
        else if key = "left"
            if m.simIdx > 0
                m.simIdx = m.simIdx - 1
                updateSimVisuals()
            end if
            return true
        else if key = "right"
            if m.simIdx < m.simNodes.Count() - 1
                m.simIdx = m.simIdx + 1
                updateSimVisuals()
            end if
            return true
        else if key = "OK"
            pickSimilarAt(m.simIdx)
            return true
        else if key = "play"
            if m.simIdx >= 0 and m.simIdx < m.simItems.Count()
                picked = m.simItems[m.simIdx]
                if asStr(picked.kind) = "series"
                    m.top.openSeries = picked
                else
                    m.top.playRequest = { video: picked, startSeconds: intVal(picked.progress_seconds) }
                end if
            end if
            return true
        end if
        return true
    end if

    maxBtn = 3
    if m.hasResume then maxBtn = 4

    if key = "left"
        if m.btnIdx > 0 then m.btnIdx = m.btnIdx - 1
        updateButtons()
        return true
    else if key = "right"
        if m.btnIdx < maxBtn then m.btnIdx = m.btnIdx + 1
        updateButtons()
        return true
    else if key = "up"
        updateButtons()
        return true
    else if key = "down"
        if m.simClip.visible and m.simNodes.Count() > 0
            m.inSimGrid = true
            updateButtons()
            updateSimVisuals()
        end if
        return true
    else if key = "play"
        v = m.top.videoData
        if v <> invalid
            m.top.playRequest = { video: v, startSeconds: intVal(v.progress_seconds), audioIdx: m.selectedAudioIdx }
        end if
        return true
    else if key = "OK"
        if m.simPickClock <> invalid
            if m.simPickClock.TotalMilliseconds() < 300 then return true
        end if
        v = m.top.videoData
        if v = invalid then return true
        if m.btnIdx = 0
            startSec = intVal(v.progress_seconds)
            m.top.playRequest = { video: v, startSeconds: startSec, audioIdx: m.selectedAudioIdx }
        else if m.btnIdx = 1
            cycleAudioSelection()
        else if m.btnIdx = 2
            triggerToggleWatchlist()
        else if m.hasResume
            if m.btnIdx = 3
                m.top.playRequest = { video: v, startSeconds: 0, audioIdx: m.selectedAudioIdx }
            else
                m.top.closeRequested = true
            end if
        else
            m.top.closeRequested = true
        end if
        return true
    end if
    return true
end function
