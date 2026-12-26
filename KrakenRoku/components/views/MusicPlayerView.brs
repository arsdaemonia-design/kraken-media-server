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
    m.actionHintLbl = m.top.findNode("actionHintLbl")
    m.lyricsHdrLbl = m.top.findNode("lyricsHdrLbl")
    m.syncGroup = m.top.findNode("syncGroup")
    m.lyricsPlainLbl = m.top.findNode("lyricsPlainLbl")
    m.lyrRows = [
        m.top.findNode("lyr0"),
        m.top.findNode("lyr1"),
        m.top.findNode("lyr2"),
        m.top.findNode("lyr3"),
        m.top.findNode("lyr4"),
        m.top.findNode("lyr5"),
        m.top.findNode("lyr6")
    ]
    m.tickTimer = m.top.findNode("tickTimer")

    m.btnPlayBg = m.top.findNode("btnPlayBg")
    m.btnPlayIcon = m.top.findNode("btnPlayIcon")
    m.btnPlayLbl = m.top.findNode("btnPlayLbl")
    m.btns = [
        { bg: m.top.findNode("btnPrevBg"), icon: m.top.findNode("btnPrevIcon"), lbl: invalid, hint: "Pista anterior" },
        { bg: m.top.findNode("btnRwBg"), icon: invalid, lbl: m.top.findNode("btnRwLbl"), hint: "Retroceder 10 segundos" },
        { bg: m.btnPlayBg, icon: m.btnPlayIcon, lbl: m.btnPlayLbl, hint: "Pausar o reanudar reproducción" },
        { bg: m.top.findNode("btnFwBg"), icon: invalid, lbl: m.top.findNode("btnFwLbl"), hint: "Adelantar 10 segundos" },
        { bg: m.top.findNode("btnNextBg"), icon: m.top.findNode("btnNextIcon"), lbl: invalid, hint: "Siguiente pista" },
        { bg: m.top.findNode("btnShufBg"), icon: m.top.findNode("btnShufIcon"), lbl: invalid, hint: "Siguiente canción aleatoria" }
    ]
    m.btnIdx = 2
    m.tracks = []
    m.curIdx = 0
    m.isPaused = false
    m.radarTickCnt = 0
    m.lrcLines = []
    m.plainLyrics = ""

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
    m.curIdx = intVal(q.index)
    m.btnIdx = 2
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
    m.btnPlayLbl.text = "Pausar"
    m.btnPlayIcon.uri = "pkg:/images/ic_pause.png"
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

sub fetchLyrics(mediaId as integer)
    m.lrcLines = []
    m.plainLyrics = ""
    m.lyricsHdrLbl.text = "LETRA"
    m.syncGroup.visible = false
    m.lyricsPlainLbl.visible = true
    m.lyricsPlainLbl.text = "Buscando letra…"

    task = CreateObject("roSGNode", "KrakenApiTask")
    task.action = "loadLyrics"
    task.payload = { mediaId: mediaId }
    task.observeField("response", "onLyricsLoaded")
    m.lyrTask = task
    task.control = "RUN"
end sub

sub onLyricsLoaded(event as object)
    res = event.getData()
    foundOk = false
    if res <> invalid
        if boolVal(res.ok)
            if res.data <> invalid
                if boolVal(res.data.found) then foundOk = true
            end if
        end if
    end if
    if not foundOk
        m.lyricsHdrLbl.text = "LETRA"
        m.syncGroup.visible = false
        m.lyricsPlainLbl.visible = true
        m.lyricsPlainLbl.text = "Letra no disponible para esta canción."
        return
    end if
    d = res.data
    syncedTxt = asStr(d.synced_text)
    plainTxt = asStr(d.plain_text)
    if boolVal(d.has_sync) and syncedTxt <> ""
        parseLrc(syncedTxt)
        if m.lrcLines.Count() > 0
            m.lyricsHdrLbl.text = "KARAOKE SINCRONIZADO"
            m.lyricsPlainLbl.visible = false
            m.syncGroup.visible = true
            renderLrcAt(0)
            return
        end if
    end if
    if plainTxt <> ""
        m.lyricsHdrLbl.text = "LETRA"
        m.syncGroup.visible = false
        m.lyricsPlainLbl.visible = true
        m.lyricsPlainLbl.text = cleanText(plainTxt)
    else
        m.lyricsHdrLbl.text = "LETRA"
        m.syncGroup.visible = false
        m.lyricsPlainLbl.visible = true
        m.lyricsPlainLbl.text = "Letra no disponible para esta canción."
    end if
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
        w = Int(840 * posSec / dur)
        if w > 840 then w = 840
        m.progFill.width = w
    end if
    if m.lrcLines.Count() > 0 then renderLrcAt(posSec)
    m.radarTickCnt = m.radarTickCnt + 1
    if (m.radarTickCnt mod 5) = 0 then emitMusicNowPlaying(not m.isPaused)
end sub

sub onAudioState(event as object)
    st = asStr(event.getData())
    print "[KrakenMusic] state="; st; " errCode="; intVal(m.audio.errorCode); " errMsg="; asStr(m.audio.errorMsg)
    if st = "playing"
        emitMusicNowPlaying(true)
    else if st = "paused"
        emitMusicNowPlaying(false)
    else if st = "finished"
        playIndex(m.curIdx + 1)
    else if st = "error"
        m.syncGroup.visible = false
        m.lyricsPlainLbl.visible = true
        m.lyricsPlainLbl.text = "No se pudo reproducir esta pista; pasando a la siguiente…"
        playIndex(m.curIdx + 1)
    end if
end sub

sub updateButtons()
    for i = 0 to m.btns.Count() - 1
        b = m.btns[i]
        if i = m.btnIdx
            b.bg.blendColor = "0xFFFFFFFF"
            if b.lbl <> invalid then b.lbl.color = "0x05070BFF"
            if b.icon <> invalid then b.icon.blendColor = "0x05070BFF"
        else if i = 2
            b.bg.blendColor = "0x10B981FF"
            if b.lbl <> invalid then b.lbl.color = "0x05070BFF"
            if b.icon <> invalid then b.icon.blendColor = "0x05070BFF"
        else
            b.bg.blendColor = "0xFFFFFF1E"
            if b.lbl <> invalid then b.lbl.color = "0xFFFFFFFF"
            if b.icon <> invalid then b.icon.blendColor = "0xFFFFFFFF"
        end if
    end for
    if m.btnIdx >= 0 and m.btnIdx < m.btns.Count()
        m.actionHintLbl.text = m.btns[m.btnIdx].hint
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
    else if key = "OK" or key = "play"
        if key = "play" or m.btnIdx = 2
            m.isPaused = not m.isPaused
            if m.isPaused
                m.audio.control = "pause"
                m.btnPlayLbl.text = "Reanudar"
                m.btnPlayIcon.uri = "pkg:/images/ic_play.png"
            else
                m.audio.control = "resume"
                m.btnPlayLbl.text = "Pausar"
                m.btnPlayIcon.uri = "pkg:/images/ic_pause.png"
            end if
        else if m.btnIdx = 0
            playIndex(m.curIdx - 1)
        else if m.btnIdx = 1
            np = intVal(m.audio.position) - 10
            if np < 0 then np = 0
            m.audio.seek = np
        else if m.btnIdx = 3
            np = 10 + intVal(m.audio.position)
            m.audio.seek = np
        else if m.btnIdx = 4
            playIndex(m.curIdx + 1)
        else if m.btnIdx = 5 and m.tracks.Count() > 1
            rndIdx = Int(Rnd(0) * m.tracks.Count())
            playIndex(rndIdx)
        end if
        return true
    end if
    return false
end function
