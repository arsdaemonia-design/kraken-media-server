sub init()
    m.focusAnchor = m.top.findNode("focusAnchor")
    m.audio = m.top.findNode("audio")
    m.bgArt = m.top.findNode("bgArt")
    m.coverImg = m.top.findNode("coverImg")
    m.titleLbl = m.top.findNode("titleLbl")
    m.artistLbl = m.top.findNode("artistLbl")
    m.albumLbl = m.top.findNode("albumLbl")
    m.progFill = m.top.findNode("progFill")
    m.curTimeLbl = m.top.findNode("curTimeLbl")
    m.totTimeLbl = m.top.findNode("totTimeLbl")
    m.upNextLbl = m.top.findNode("upNextLbl")
    m.infoGrp = m.top.findNode("infoGrp")
    m.lyricsGrp = m.top.findNode("lyricsGrp")
    m.syncGroup = m.top.findNode("syncGroup")
    m.lyricsPlainLbl = m.top.findNode("lyricsPlainLbl")
    m.lyrRows = []
    for i = 0 to 6
        m.lyrRows.Push(m.top.findNode("lyr" + i.ToStr().Trim()))
    end for
    m.tickTimer = m.top.findNode("tickTimer")

    m.btns = []
    for each id in ["btnShuf", "btnPrev", "btnRw", "btnPlay", "btnFw", "btnNext", "btnRep"]
        m.btns.Push(m.top.findNode(id))
    end for
    m.playBtn = 3
    m.btnIdx = m.playBtn
    m.tracks = []
    m.ordered = []
    m.curIdx = 0
    m.isPaused = false
    m.shuffled = false
    m.repeatAll = false
    m.queueEnded = false
    m.failures = 0
    m.radarTickCnt = 0
    m.lrcLines = []
    m.plainLines = []
    m.plainStart = -1

    m.pendingSeek = 0
    m.audio.observeField("state", "onAudioState")
    m.coverImg.observeField("loadStatus", "onCoverLoadStatus")
    m.tickTimer.observeField("fire", "onTick")
end sub

sub onCoverLoadStatus(event as object)
    st = asStr(event.getData())
    print "[KrakenMusic] cover loadStatus="; st; " uri="; asStr(m.coverImg.uri)
end sub

sub focusView()
    m.focusAnchor.setFocus(true)
end sub

sub onQueueChanged()
    q = m.top.playQueue
    if q = invalid then return
    if arrCount(q.tracks) = 0 then return
    m.tracks = q.tracks
    m.ordered = q.tracks
    m.shuffled = false
    m.failures = 0
    m.curIdx = intVal(q.index)
    m.btnIdx = m.playBtn
    playIndex(m.curIdx)
end sub

sub applyAudioAuth()
    tok = asStr(m.top.token)
    if tok = "" then return
    agent = CreateObject("roHttpAgent")
    if agent <> invalid
        agent.SetCertificatesFile("common:/certs/ca-bundle.crt")
        agent.InitClientCertificates()
        agent.AddHeader("Authorization", "Bearer " + tok)
        m.audio.setHttpAgent(agent)
        m.httpAgent = agent
    end if
end sub

sub playIndex(idx as integer)
    if m.tracks.Count() = 0 then return
    if idx < 0 then idx = m.tracks.Count() - 1
    if idx >= m.tracks.Count() then idx = 0
    m.curIdx = idx
    m.pendingSeek = 0
    tr = m.tracks[idx]

    m.titleLbl.text = cleanText(tr.title)
    m.artistLbl.text = cleanText(tr.artist)
    alb = cleanText(tr.album)
    posTxt = "Pista " + (idx + 1).ToStr().Trim() + " de " + m.tracks.Count().ToStr().Trim()
    if alb <> ""
        m.albumLbl.text = alb + "  •  " + posTxt
    else
        m.albumLbl.text = posTxt
    end if

    tokQuery = ""
    tok = asStr(m.top.token)
    if tok <> "" then tokQuery = "token=" + tok.EncodeUriComponent()

    cov = asStr(tr.cover)
    coverUri = "pkg:/images/music_placeholder.png"
    if cov <> ""
        if Instr(1, cov, "token=") > 0
            coverUri = buildSafeUrl(m.top.serverUrl, cov)
        else
            coverUri = buildSafeUrl(m.top.serverUrl, cov, tokQuery)
        end if
    else if asStr(tr.path) <> ""
        coverUri = buildSafeUrl(m.top.serverUrl, "/api/tv/music/cover/" + asStr(tr.path), tokQuery)
    end if
    m.coverImg.uri = coverUri
    m.bgArt.uri = coverUri

    midInt = intVal(tr.id)
    streamUrl = buildSafeUrl(m.top.serverUrl, "/api/tv/music/stream/" + midInt.ToStr().Trim(), tokQuery)
    c = CreateObject("roSGNode", "ContentNode")
    c.url = streamUrl
    c.title = cleanText(tr.title)
    mime = LCase(asStr(tr.mime_type))
    if Instr(1, mime, "flac") > 0
        c.streamFormat = "flac"
    else if Instr(1, mime, "mp4") > 0 or Instr(1, mime, "aac") > 0
        c.streamFormat = "mp4"
    else
        c.streamFormat = "mp3"
    end if

    m.isPaused = false
    m.queueEnded = false
    updateUpNext()
    m.progFill.width = 0
    m.curTimeLbl.text = "0:00"
    durSec = intVal(tr.duration_seconds)
    m.totTimeLbl.text = fmtSec(durSec)

    applyAudioAuth()
    m.audio.control = "stop"
    m.audio.content = c
    m.audio.control = "play"
    m.tickTimer.control = "start"
    updateButtons()
    emitMusicNowPlaying(true)
    fetchLyrics(midInt)
end sub

sub emitMusicNowPlaying(isPlaying as boolean)
    if m.tracks.Count() = 0 or m.curIdx < 0 or m.curIdx >= m.tracks.Count() then return
    tr = m.tracks[m.curIdx]
    dur = intVal(m.audio.duration)
    if dur <= 0 then dur = intVal(tr.duration_seconds)
    m.top.nowPlaying = {
        isPlaying: isPlaying,
        title: cleanText(tr.title),
        artist: cleanText(tr.artist),
        path: asStr(tr.path),
        pos: intVal(m.audio.position),
        dur: dur,
        mediaType: "audio"
    }
end sub

sub showLyrics(kind as string)
    m.lyricsGrp.visible = (kind <> "")
    m.syncGroup.visible = (kind = "sync")
    m.lyricsPlainLbl.visible = (kind = "plain")
    if kind = "" then m.infoGrp.translation = [560, 0] else m.infoGrp.translation = [96, 0]
end sub

sub fetchLyrics(mediaId as integer)
    m.lrcLines = []
    m.plainLines = []
    m.plainStart = -1
    showLyrics("")

    task = CreateObject("roSGNode", "KrakenApiTask")
    task.action = "loadLyrics"
    task.payload = { mediaId: mediaId }
    task.observeField("response", "onLyricsLoaded")
    m.lyrTask = task
    task.control = "RUN"
end sub

sub onLyricsLoaded(event as object)
    ' Una letra que llega tarde no debe pintarse sobre otra canción.
    if m.lyrTask = invalid or not m.lyrTask.isSameNode(event.getRoSGNode()) then return
    res = event.getData()
    if res = invalid then return
    if not boolVal(res.ok) or res.data = invalid then return
    d = res.data
    if not boolVal(d.found) then return
    if boolVal(d.has_sync)
        parseLrc(asStr(d.synced_text))
        if m.lrcLines.Count() > 0
            renderLrcAt(0)
            showLyrics("sync")
            return
        end if
    end if
    for each ln in asStr(d.plain_text).Split(Chr(10))
        m.plainLines.Push(cleanText(ln))
    end for
    if Len(asStr(d.plain_text).Trim()) > 0
        renderPlainAt(0, 0)
        showLyrics("plain")
    end if
end sub

' La letra sin tiempos avanza poco a poco con la canción.
sub renderPlainAt(posSec as integer, dur as integer)
    total = m.plainLines.Count()
    window = 16
    first = 0
    if total > window and dur > 0 then first = Int((total - window) * posSec / dur)
    if first > total - window then first = total - window
    if first < 0 then first = 0
    if first = m.plainStart then return
    m.plainStart = first
    txt = ""
    for i = first to total - 1
        txt = txt + m.plainLines[i] + Chr(10)
    end for
    m.lyricsPlainLbl.text = txt
end sub

sub parseLrc(raw as string)
    m.lrcLines = []
    rx = CreateObject("roRegex", "^\[(\d{1,2}):(\d{2})(?:[.,](\d{1,3}))?\]\s*(.*)$", "")
    lines = raw.Split(Chr(10))
    for each ln in lines
        mt = rx.Match(ln.Trim())
        if mt.Count() >= 5
            mins = Val(mt[1])
            secs = Val(mt[2])
            tSec = mins * 60 + secs
            txt = cleanText(mt[4])
            if txt <> ""
                m.lrcLines.Push({ t: tSec, txt: txt })
            end if
        end if
    end for
end sub

sub renderLrcAt(curSec as integer)
    if m.lrcLines.Count() = 0 then return
    active = 0
    for i = 0 to m.lrcLines.Count() - 1
        if m.lrcLines[i].t <= curSec then active = i
    end for
    for slot = 0 to 6
        lineIdx = active + (slot - 2)
        if lineIdx >= 0 and lineIdx < m.lrcLines.Count()
            m.lyrRows[slot].text = m.lrcLines[lineIdx].txt
        else
            m.lyrRows[slot].text = ""
        end if
    end for
end sub

function fmtSec(sec as integer) as string
    if sec < 0 then sec = 0
    mVal = Int(sec / 60)
    sVal = sec mod 60
    sTxt = sVal.ToStr().Trim()
    if Len(sTxt) = 1 then sTxt = "0" + sTxt
    return mVal.ToStr().Trim() + ":" + sTxt
end function

sub onTick()
    posSec = intVal(m.audio.position)
    dur = intVal(m.audio.duration)
    if dur <= 0 and m.tracks.Count() > 0
        dur = intVal(m.tracks[m.curIdx].duration_seconds)
    end if
    m.curTimeLbl.text = fmtSec(posSec)
    if dur > 0
        m.totTimeLbl.text = fmtSec(dur)
        w = Int(1728 * posSec / dur)
        if w > 1728 then w = 1728
        m.progFill.width = w
    end if
    if m.lrcLines.Count() > 0
        renderLrcAt(posSec)
    else if m.plainLines.Count() > 0
        renderPlainAt(posSec, dur)
    end if
    m.radarTickCnt = m.radarTickCnt + 1
    if (m.radarTickCnt mod 10) = 0 then emitMusicNowPlaying(not m.isPaused)
end sub

sub onAudioState(event as object)
    st = asStr(event.getData())
    print "[KrakenMusic] state="; st; " errCode="; intVal(m.audio.errorCode); " errMsg="; asStr(m.audio.errorMsg)
    if st = "playing"
        m.failures = 0
        if m.pendingSeek > 0 then m.audio.seek = m.pendingSeek
        m.pendingSeek = 0
        emitMusicNowPlaying(true)
    else if st = "paused"
        emitMusicNowPlaying(false)
    else if st = "finished"
        if hasNextTrack()
            playIndex(m.curIdx + 1)
        else
            endOfQueue("Fin de la lista")
        end if
    else if st = "error"
        m.failures = m.failures + 1
        if m.failures < 3 and hasNextTrack()
            playIndex(m.curIdx + 1)
        else
            endOfQueue("No se pudo reproducir. Revisa la conexión con el servidor.")
        end if
    end if
end sub

function hasNextTrack() as boolean
    if m.tracks.Count() = 0 then return false
    return m.repeatAll or m.curIdx + 1 < m.tracks.Count()
end function

sub endOfQueue(message as string)
    m.tickTimer.control = "stop"
    m.isPaused = true
    m.queueEnded = true
    m.upNextLbl.text = message
    updateButtons()
    emitMusicNowPlaying(false)
end sub

sub toggleShuffle()
    if m.tracks.Count() < 2 then return
    cur = m.tracks[m.curIdx]
    m.shuffled = not m.shuffled
    if m.shuffled
        mixed = []
        rest = []
        for i = 0 to m.tracks.Count() - 1
            if i <= m.curIdx then mixed.Push(m.tracks[i]) else rest.Push(m.tracks[i])
        end for
        while rest.Count() > 0
            pick = Int(Rnd(0) * rest.Count())
            if pick >= rest.Count() then pick = rest.Count() - 1
            mixed.Push(rest[pick])
            rest.Delete(pick)
        end while
        m.tracks = mixed
    else
        m.tracks = m.ordered
        for i = 0 to m.tracks.Count() - 1
            if asStr(m.tracks[i].path) = asStr(cur.path) and intVal(m.tracks[i].id) = intVal(cur.id) then m.curIdx = i
        end for
    end if
end sub

sub updateUpNext()
    m.upNextLbl.text = ""
    if not hasNextTrack() then return
    nextIdx = m.curIdx + 1
    if nextIdx >= m.tracks.Count() then nextIdx = 0
    tr = m.tracks[nextIdx]
    txt = "A continuación: " + cleanText(tr.title)
    if asStr(tr.artist) <> "" then txt = txt + "  ·  " + cleanText(tr.artist)
    m.upNextLbl.text = txt
end sub

sub updateButtons()
    if m.isPaused
        m.btns[m.playBtn].icon = "ic_play"
        m.btns[m.playBtn].label = "Reproducir"
    else
        m.btns[m.playBtn].icon = "ic_pause"
        m.btns[m.playBtn].label = "Pausa"
    end if
    m.btns[0].accented = m.shuffled
    m.btns[6].accented = m.repeatAll
    for i = 0 to m.btns.Count() - 1
        m.btns[i].focused = (i = m.btnIdx)
    end for
end sub

sub togglePause()
    if m.queueEnded
        m.failures = 0
        playIndex(m.curIdx)
        return
    end if
    m.isPaused = not m.isPaused
    if m.isPaused then m.audio.control = "pause" else m.audio.control = "resume"
    updateButtons()
end sub

' Control remoto desde el teléfono o la web
sub onRemoteCmd()
    c = m.top.remoteCmd
    if c = invalid or m.tracks.Count() = 0 then return
    act = asStr(c.act)
    if act = "stop"
        stopAndClose()
    else if act = "play"
        if m.isPaused then togglePause()
    else if act = "pause"
        if not m.isPaused then togglePause()
    else if act = "next"
        playIndex(m.curIdx + 1)
    else if act = "prev"
        if intVal(m.audio.position) > 3 then playIndex(m.curIdx) else playIndex(m.curIdx - 1)
    else if act = "seek"
        ' Antes de que suene, el salto se perdería: se guarda para cuando arranque.
        if m.audio.state = "playing" or m.audio.state = "paused"
            m.audio.seek = intVal(c.value)
        else
            m.pendingSeek = intVal(c.value)
        end if
    else if act = "shuffle"
        toggleShuffle()
        updateUpNext()
        updateButtons()
    else if act = "loop"
        m.repeatAll = not m.repeatAll
        updateUpNext()
        updateButtons()
    else if act = "enqueue" and c.track <> invalid
        m.tracks.Push(c.track)
        updateUpNext()
    end if
end sub

sub stopAndClose()
    m.tickTimer.control = "stop"
    m.audio.control = "stop"
    m.audio.content = invalid
    m.top.nowPlaying = invalid
    m.top.closeRequested = true
end sub

function onKeyEvent(key as string, press as boolean) as boolean
    if not press then return false
    if key = "back"
        stopAndClose()
        return true
    else if key = "left"
        if m.btnIdx > 0 then m.btnIdx = m.btnIdx - 1
        updateButtons()
        return true
    else if key = "right"
        if m.btnIdx < m.btns.Count() - 1 then m.btnIdx = m.btnIdx + 1
        updateButtons()
        return true
    else if key = "play"
        togglePause()
        return true
    else if key = "rewind" or (key = "OK" and m.btnIdx = 2)
        np = intVal(m.audio.position) - 10
        if np < 0 then np = 0
        m.audio.seek = np
        return true
    else if key = "fastforward" or (key = "OK" and m.btnIdx = 4)
        m.audio.seek = intVal(m.audio.position) + 10
        return true
    else if key = "OK"
        if m.btnIdx = m.playBtn
            togglePause()
        else if m.btnIdx = 0
            toggleShuffle()
            updateUpNext()
            updateButtons()
        else if m.btnIdx = 1
            if intVal(m.audio.position) > 3 then playIndex(m.curIdx) else playIndex(m.curIdx - 1)
        else if m.btnIdx = 5
            playIndex(m.curIdx + 1)
        else if m.btnIdx = 6
            m.repeatAll = not m.repeatAll
            updateUpNext()
            updateButtons()
        end if
        return true
    end if
    return false
end function
