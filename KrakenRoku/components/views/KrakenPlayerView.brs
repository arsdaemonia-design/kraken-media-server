sub init()
    m.focusAnchor = m.top.findNode("focusAnchor")
    m.video = m.top.findNode("video")
    m.loadBg = m.top.findNode("loadBg")
    m.loadLbl = m.top.findNode("loadLbl")

    m.subLayer = m.top.findNode("subLayer")
    m.subBg = m.top.findNode("subBg")
    m.subShadowLbl = m.top.findNode("subShadowLbl")
    m.subTextLbl = m.top.findNode("subTextLbl")

    m.osdGroup = m.top.findNode("osdGroup")
    m.osdTitleLbl = m.top.findNode("osdTitleLbl")
    m.osdMetaLbl = m.top.findNode("osdMetaLbl")
    m.osdSeekPreviewLbl = m.top.findNode("osdSeekPreviewLbl")
    m.osdBarFocus = m.top.findNode("osdBarFocus")
    m.curTimeLbl = m.top.findNode("curTimeLbl")
    m.totTimeLbl = m.top.findNode("totTimeLbl")
    m.osdProgFill = m.top.findNode("osdProgFill")
    m.osdThumb = m.top.findNode("osdThumb")
    m.osdPlayIcon = m.top.findNode("osdPlayIcon")
    m.osdPlayLbl = m.top.findNode("osdPlayLbl")

    m.osdBtns = [
        { bg: m.top.findNode("osdRwBg"), icon: invalid, lbl: m.top.findNode("osdRwLbl") },
        { bg: m.top.findNode("osdPlayBg"), icon: m.osdPlayIcon, lbl: m.osdPlayLbl },
        { bg: m.top.findNode("osdFwBg"), icon: invalid, lbl: m.top.findNode("osdFwLbl") },
        { bg: m.top.findNode("osdSubBg"), icon: m.top.findNode("osdSubIcon"), lbl: m.top.findNode("osdSubLbl") },
        { bg: m.top.findNode("osdAudBg"), icon: m.top.findNode("osdAudIcon"), lbl: m.top.findNode("osdAudLbl") },
        { bg: m.top.findNode("osdQualBg"), icon: invalid, lbl: m.top.findNode("osdQualLbl") },
        { bg: m.top.findNode("osdExitBg"), icon: m.top.findNode("osdExitIcon"), lbl: m.top.findNode("osdExitLbl") }
    ]

    m.menuGroup = m.top.findNode("menuGroup")
    m.menuTitleLbl = m.top.findNode("menuTitleLbl")
    m.menuSubLbl = m.top.findNode("menuSubLbl")
    m.menuRows = []
    for i = 0 to 7
        m.menuRows.Push({
            bg: m.top.findNode("menuRow" + i.ToStr().Trim() + "Bg"),
            lbl: m.top.findNode("menuRow" + i.ToStr().Trim() + "Lbl")
        })
    end for

    m.progressTimer = m.top.findNode("progressTimer")
    m.osdTimer = m.top.findNode("osdTimer")
    m.subTimer = m.top.findNode("subTimer")
    m.uiTickTimer = m.top.findNode("uiTickTimer")
    m.seekTimer = m.top.findNode("seekTimer")

    m.video.observeField("state", "onVideoState")
    m.progressTimer.observeField("fire", "onProgressTick")
    m.osdTimer.observeField("fire", "onOsdTimeout")
    m.subTimer.observeField("fire", "onSubTick")
    m.uiTickTimer.observeField("fire", "onUiTick")
    m.seekTimer.observeField("fire", "onSeekTimer")

    m.playback = invalid
    m.startOffsetSec = 0
    m.requestedStartSec = 0
    m.knownDuration = 0
    m.fallbackUsed = false
    m.hasStartedPlaying = false
    m.manualAudioPicked = false
    m.selectedAudioIdx = -1
    m.selectedQuality = "original"
    m.lastKnownPos = 0
    m.closing = false
    m.isPaused = false
    m.osdRow = 1
    m.osdIdx = 1
    m.pendingSeekSec = -1
    m.seekDeltaSec = 0
    m.autoTestSub = false

    m.activeSubUrl = ""
    m.activeSubTitle = ""
    m.subCues = []
    m.lastSubText = ""
    m.subSize = "normal"
    m.subStyle = "box"
    m.subPref = ""

    m.menuActions = []
    m.menuIdx = 0
    m.menuScroll = 0
end sub

sub focusView()
    m.focusAnchor.setFocus(true)
end sub

sub onPlayTargetChanged()
    tgt = m.top.playTarget
    if tgt = invalid then return
    if tgt.video = invalid then return
    m.fallbackUsed = false
    m.hasStartedPlaying = false
    m.manualAudioPicked = false
    m.closing = false
    m.isPaused = false
    m.osdRow = 1
    m.osdIdx = 1
    m.pendingSeekSec = -1
    m.seekDeltaSec = 0
    m.seekTimer.control = "stop"
    m.osdSeekPreviewLbl.visible = false
    m.autoTestSub = boolVal(tgt.autoTestSub)
    m.activeSubUrl = ""
    m.activeSubTitle = ""
    m.subCues = []
    m.lastSubText = ""
    m.subLayer.visible = false
    m.menuGroup.visible = false
    m.osdGroup.visible = false
    startSec = intVal(tgt.startSeconds)
    m.lastKnownPos = startSec
    if tgt.audioIdx <> invalid
        m.selectedAudioIdx = intVal(tgt.audioIdx)
    else
        m.selectedAudioIdx = -1
    end if
    m.manualAudioPicked = (m.selectedAudioIdx >= 0)
    if asStr(tgt.quality) <> ""
        m.selectedQuality = LCase(asStr(tgt.quality))
    else
        m.selectedQuality = "original"
    end if
    wantHls = (m.selectedAudioIdx > 0 or m.selectedQuality <> "original")
    requestStream(intVal(tgt.video.id), cleanText(tgt.video.title), startSec, m.selectedAudioIdx, false, "", wantHls, m.selectedQuality)
end sub

sub requestStream(mediaId as integer, title as string, startSec as dynamic, audioIdx as integer, forceTranscode as boolean, customMsg = "" as string, forceHls = false as boolean, quality = "" as string)
    useQual = LCase(asStr(quality).Trim())
    if useQual = "" then useQual = m.selectedQuality
    if useQual = "" then useQual = "original"
    m.requestedStartSec = intVal(startSec)
    print "[KrakenPlayer] requestStream id="; mediaId; " start="; m.requestedStartSec; " audio="; audioIdx; " qual="; useQual; " force="; forceTranscode; " forceHls="; forceHls
    m.seekTimer.control = "stop"
    m.pendingSeekSec = -1
    m.seekDeltaSec = 0
    m.osdSeekPreviewLbl.visible = false

    m.loadBg.visible = true
    m.loadLbl.visible = true
    if customMsg <> ""
        m.loadLbl.text = customMsg
    else
        m.loadLbl.text = "Preparando """ + title + """…"
    end if

    task = CreateObject("roSGNode", "KrakenApiTask")
    task.action = "startPlayback"
    task.payload = {
        mediaId: mediaId,
        title: title,
        startSeconds: intVal(startSec),
        audioTrack: audioIdx,
        forceTranscode: forceTranscode,
        forceHls: forceHls,
        quality: useQual
    }
    task.observeField("response", "onStreamReady")
    m.streamTask = task
    task.control = "RUN"
end sub

sub applyVideoAuthHeaders(pb as object)
    tok = asStr(pb.authToken)
    pin = asStr(pb.masterPin)
    agent = CreateObject("roHttpAgent")
    if agent <> invalid
        agent.SetCertificatesFile("common:/certs/ca-bundle.crt")
        agent.InitClientCertificates()
        if tok <> "" then agent.AddHeader("Authorization", "Bearer " + tok)
        if pin <> "" then agent.AddHeader("X-Master-Pin", pin)
        m.video.setHttpAgent(agent)
        m.httpAgent = agent
    end if
end sub

sub applySubAppearance()
    subPx = 28
    if m.subSize = "large" then subPx = 38
    fText = CreateObject("roSGNode", "Font")
    fText.uri = "pkg:/fonts/Inter-Bold.ttf"
    fText.size = subPx
    fShadow = CreateObject("roSGNode", "Font")
    fShadow.uri = "pkg:/fonts/Inter-Bold.ttf"
    fShadow.size = subPx
    m.subTextLbl.font = fText
    m.subShadowLbl.font = fShadow
    if m.subStyle = "yellow"
        m.subTextLbl.color = "0xFACC15FF"
    else
        m.subTextLbl.color = "0xFFFFFFFF"
    end if
    if m.subLayer.visible
        m.subBg.visible = (m.subStyle = "box")
    else
        m.subBg.visible = false
    end if
end sub

sub positionSubtitleLayer()
    if m.osdGroup.visible
        m.subLayer.translation = [0, -162]
    else
        m.subLayer.translation = [0, 0]
    end if
end sub

function getEffectiveAudioIndex() as integer
    if m.playback = invalid then return 0
    sel = intVal(m.playback.selectedAudioTrack)
    audCnt = arrCount(m.playback.audioTracks)
    if boolVal(m.playback.direct) and not m.manualAudioPicked and audCnt > 1
        avail = m.video.availableAudioTracks
        curTrk = asStr(m.video.audioTrack)
        if curTrk <> "" and arrCount(avail) > 1
            for k = 0 to arrCount(avail) - 1
                if avail[k] <> invalid
                    if asStr(avail[k].Track) = curTrk and k < audCnt
                        return k
                    end if
                end if
            end for
        end if
    end if
    if sel < 0 then sel = 0
    return sel
end function

function qualityLabel(q as string) as string
    low = LCase(asStr(q).Trim())
    if low = "1080p" then return "1080p"
    if low = "720p" then return "720p"
    if low = "480p" then return "480p"
    if low = "360p" then return "360p"
    return "Original"
end function

sub updateOsdMeta()
    if m.playback = invalid then return
    modeTxt = "HLS"
    if boolVal(m.playback.direct) then modeTxt = "Direct Play"
    qTxt = qualityLabel(m.selectedQuality)
    if m.selectedQuality <> "original" then modeTxt = modeTxt + " · " + qTxt
    if m.osdBtns <> invalid and m.osdBtns.Count() > 5 and m.osdBtns[5].lbl <> invalid
        if m.selectedQuality <> "original"
            m.osdBtns[5].lbl.text = qTxt
        else
            m.osdBtns[5].lbl.text = "Calidad"
        end if
    end if
    subCnt = arrCount(m.playback.subtitles)
    if m.activeSubUrl <> ""
        subTxt = "Subtítulos: " + m.activeSubTitle
        if m.subCues.Count() > 0 then subTxt = subTxt + " (" + m.subCues.Count().ToStr().Trim() + ")"
    else if subCnt > 0
        subTxt = subCnt.ToStr().Trim() + " subtítulos disponibles"
    else
        subTxt = "Sin subtítulos disponibles"
    end if

    audTxt = ""
    audCnt = arrCount(m.playback.audioTracks)
    selAud = getEffectiveAudioIndex()
    if audCnt > 0 and selAud >= 0 and selAud < audCnt
        audObj = m.playback.audioTracks[selAud]
        audTxt = "  •  Audio: " + cleanText(audObj.title)
    end if
    m.osdMetaLbl.text = modeTxt + "  •  " + subTxt + audTxt
end sub

sub loadSubtitleTrack(subUrl as string, subTitle as string)
    m.activeSubUrl = subUrl
    m.activeSubTitle = subTitle
    m.subCues = []
    m.lastSubText = ""
    m.subLayer.visible = false
    if subUrl = ""
        m.subTimer.control = "stop"
        updateOsdMeta()
        return
    end if
    print "[KrakenPlayer] fetchSubtitleCues "; subTitle; " url="; subUrl
    t = CreateObject("roSGNode", "KrakenApiTask")
    t.action = "fetchSubtitleCues"
    t.payload = { url: subUrl, label: subTitle }
    t.observeField("response", "onSubCuesReady")
    m.subTask = t
    t.control = "RUN"
    updateOsdMeta()
end sub

sub onSubCuesReady(event as object)
    res = event.getData()
    if res = invalid then return
    if asStr(res.url) <> m.activeSubUrl then return
    if arrCount(res.cues) > 0
        m.subCues = res.cues
        m.lastSubText = ""
        m.subTimer.control = "start"
    else
        m.subCues = []
        m.subLayer.visible = false
        m.subTimer.control = "stop"
    end if
    updateOsdMeta()
end sub

sub onStreamReady(event as object)
    res = event.getData()
    m.loadBg.visible = false
    m.loadLbl.visible = false
    hasPlayback = false
    if res <> invalid
        if boolVal(res.ok)
            if res.playback <> invalid then hasPlayback = true
        end if
    end if
    if not hasPlayback
        err = "Error al iniciar reproducción"
        if res <> invalid
            errTxt = cleanText(res.error)
            if errTxt <> "" then err = errTxt
        end if
        print "[KrakenPlayer] onStreamReady FAIL: "; err
        m.loadBg.visible = true
        m.loadLbl.visible = true
        m.loadLbl.text = err + " (presiona Atrás)"
        return
    end if

    pb = res.playback
    m.playback = pb
    subCnt = arrCount(pb.subtitles)
    isDirect = boolVal(pb.direct)
    isVirtualVod = boolVal(pb.virtualVod)
    print "[KrakenPlayer] onStreamReady direct="; isDirect; " vvod="; isVirtualVod; " aud="; arrCount(pb.audioTracks); " selAud="; intVal(pb.selectedAudioTrack); " subs="; subCnt

    if asStr(pb.subSize) <> "" then m.subSize = asStr(pb.subSize)
    if asStr(pb.subStyle) <> "" then m.subStyle = asStr(pb.subStyle)
    m.subPref = asStr(pb.subPref)
    applySubAppearance()

    m.video.control = "stop"
    m.video.content = invalid
    m.hasStartedPlaying = false
    m.closing = false
    m.isPaused = false

    m.knownDuration = intVal(pb.duration)
    if asStr(pb.quality) <> "" then m.selectedQuality = LCase(asStr(pb.quality))
    reqStart = m.requestedStartSec

    content = CreateObject("roSGNode", "ContentNode")
    content.url = asStr(pb.url)
    content.title = cleanText(pb.title)

    if isDirect
        content.streamFormat = "mp4"
        m.startOffsetSec = 0
        if reqStart > 0 then content.playStart = reqStart
    else
        content.streamFormat = "hls"
        hlsStart = intVal(pb.startTime)
        if isVirtualVod
            m.startOffsetSec = 0
            if hlsStart > 0 then content.playStart = hlsStart
        else
            ' No fijar content.playStart en HLS stream: el segmento 0 ya inicia en hlsStart
            m.startOffsetSec = hlsStart
        end if
    end if

    applyVideoAuthHeaders(pb)
    if m.video.hasField("suppressCaptions") then m.video.suppressCaptions = true
    m.video.globalCaptionMode = "Off"
    m.video.content = content
    m.video.control = "play"
    m.focusAnchor.setFocus(true)
    m.progressTimer.control = "start"
    m.uiTickTimer.control = "start"

    m.osdTitleLbl.text = cleanText(pb.title)
    emitNowPlaying(true)
    if m.activeSubUrl <> ""
        loadSubtitleTrack(m.activeSubUrl, m.activeSubTitle)
    else if (m.subPref <> "off" or m.autoTestSub) and subCnt > 0
        pickedSub = invalid
        for each s in pb.subtitles
            if asStr(s.language) = "spa"
                pickedSub = s
                exit for
            end if
        end for
        if pickedSub = invalid and m.autoTestSub
            pickedSub = pb.subtitles[0]
        end if
        if pickedSub <> invalid
            loadSubtitleTrack(asStr(pickedSub.url), cleanText(pickedSub.title))
        else
            updateOsdMeta()
        end if
    else
        updateOsdMeta()
    end if

    showOsd(1, 1)
end sub

function fmtPlayerSec(sec as integer) as string
    if sec < 0 then sec = 0
    h = Int(sec / 3600)
    remSec = sec mod 3600
    mVal = Int(remSec / 60)
    sVal = remSec mod 60
    sTxt = sVal.ToStr().Trim()
    if Len(sTxt) = 1 then sTxt = "0" + sTxt
    if h > 0
        mTxt = mVal.ToStr().Trim()
        if Len(mTxt) = 1 then mTxt = "0" + mTxt
        return h.ToStr().Trim() + ":" + mTxt + ":" + sTxt
    end if
    return mVal.ToStr().Trim() + ":" + sTxt
end function

function realPositionSec() as integer
    posSec = intVal(m.video.position)
    return m.startOffsetSec + posSec
end function

sub onUiTick()
    if m.osdGroup.visible and m.pendingSeekSec < 0 then refreshOsdProgress()
end sub

sub refreshOsdProgress()
    posSec = realPositionSec()
    if posSec > 0 then m.lastKnownPos = posSec
    if m.pendingSeekSec >= 0 then posSec = m.pendingSeekSec

    dur = m.knownDuration
    if dur <= 0
        vidDur = intVal(m.video.duration)
        if vidDur > 0 then dur = vidDur + m.startOffsetSec
    end if
    m.curTimeLbl.text = fmtPlayerSec(posSec)
    if dur > 0
        m.totTimeLbl.text = fmtPlayerSec(dur)
        w = Int(1440 * posSec / dur)
        if w < 0 then w = 0
        if w > 1440 then w = 1440
        m.osdProgFill.width = w
        m.osdThumb.translation = [230 + w, 898]
    else
        m.totTimeLbl.text = "--:--"
        m.osdProgFill.width = 0
        m.osdThumb.translation = [230, 898]
    end if
end sub

sub updateOsdVisuals()
    inBar = (m.osdRow = 0)
    m.osdBarFocus.visible = inBar
    if inBar
        m.osdThumb.blendColor = "0x34D399FF"
        m.osdThumb.width = 24
        m.osdThumb.height = 24
    else
        m.osdThumb.blendColor = "0xFFFFFFFF"
        m.osdThumb.width = 20
        m.osdThumb.height = 20
    end if

    for i = 0 to m.osdBtns.Count() - 1
        b = m.osdBtns[i]
        if m.osdRow = 1 and i = m.osdIdx
            b.bg.blendColor = "0xFFFFFFFF"
            b.lbl.color = "0x05070BFF"
            if b.icon <> invalid then b.icon.blendColor = "0x05070BFF"
        else if i = 1
            b.bg.blendColor = "0x10B981FF"
            b.lbl.color = "0x05070BFF"
            if b.icon <> invalid then b.icon.blendColor = "0x05070BFF"
        else
            b.bg.blendColor = "0xFFFFFF1E"
            b.lbl.color = "0xFFFFFFFF"
            if b.icon <> invalid then b.icon.blendColor = "0xFFFFFFFF"
        end if
    end for
    if m.isPaused
        m.osdPlayLbl.text = "Reanudar"
        m.osdPlayIcon.uri = "pkg:/images/ic_play.png"
    else
        m.osdPlayLbl.text = "Pausar"
        m.osdPlayIcon.uri = "pkg:/images/ic_pause.png"
    end if
end sub

sub showOsd(row = -1 as integer, focusIdx = -1 as integer)
    if row >= 0 then m.osdRow = row
    if focusIdx >= 0 and focusIdx < m.osdBtns.Count() then m.osdIdx = focusIdx
    m.osdGroup.visible = true
    updateOsdVisuals()
    refreshOsdProgress()
    positionSubtitleLayer()
    m.osdTimer.control = "stop"
    if not m.isPaused and not m.menuGroup.visible
        m.osdTimer.control = "start"
    end if
end sub

sub hideOsd()
    m.osdTimer.control = "stop"
    if m.pendingSeekSec >= 0 then commitPendingSeek()
    m.osdGroup.visible = false
    positionSubtitleLayer()
end sub

sub onOsdTimeout()
    if not m.isPaused and not m.menuGroup.visible and m.pendingSeekSec < 0
        hideOsd()
    end if
end sub

sub onSubTick()
    if m.subCues.Count() = 0
        if m.subLayer.visible then m.subLayer.visible = false
        return
    end if
    curMs = Int((m.startOffsetSec + numVal(m.video.position)) * 1000)
    lo = 0
    hi = m.subCues.Count() - 1
    foundTxt = ""
    while lo <= hi
        mid = Int((lo + hi) / 2)
        c = m.subCues[mid]
        if curMs < c.s
            hi = mid - 1
        else if curMs > c.e
            lo = mid + 1
        else
            foundTxt = c.t
            exit while
        end if
    end while

    if foundTxt <> m.lastSubText
        m.lastSubText = foundTxt
        if foundTxt = ""
            m.subLayer.visible = false
            m.subBg.visible = false
        else
            m.subShadowLbl.text = foundTxt
            m.subTextLbl.text = foundTxt
            m.subLayer.visible = true
            m.subBg.visible = (m.subStyle = "box")
        end if
    end if
end sub

sub emitNowPlaying(isPlaying as boolean)
    if m.playback = invalid then return
    tgt = m.top.playTarget
    rawPath = ""
    if tgt <> invalid
        if tgt.video <> invalid then rawPath = asStr(tgt.video.path)
    end if
    dur = m.knownDuration
    if dur <= 0
        vidDur = intVal(m.video.duration)
        if vidDur > 0 then dur = vidDur + m.startOffsetSec
    end if
    m.top.nowPlaying = {
        isPlaying: isPlaying,
        title: cleanText(m.playback.title),
        artist: "Video",
        path: rawPath,
        pos: realPositionSec(),
        dur: dur,
        mediaType: "video"
    }
end sub

sub sendProgressNow(forceFinished = false as boolean)
    if m.playback = invalid then return
    midInt = intVal(m.playback.mediaId)
    if midInt <= 0 then return

    posSec = realPositionSec()
    if posSec > 0
        m.lastKnownPos = posSec
    else if m.lastKnownPos > 0
        posSec = m.lastKnownPos
    end if

    dur = m.knownDuration
    if dur <= 0
        vidDur = intVal(m.video.duration)
        if vidDur > 0 then dur = vidDur + m.startOffsetSec
    end if

    if forceFinished and dur > 0
        posSec = dur
    end if
    if posSec <= 0 and not forceFinished then return

    t = CreateObject("roSGNode", "KrakenApiTask")
    t.action = "saveProgress"
    t.payload = {
        mediaId: midInt,
        progress: posSec,
        duration: dur,
        forceFinished: forceFinished
    }
    m.progTask = t
    t.control = "RUN"
end sub

sub onProgressTick()
    if m.playback = invalid then return
    emitNowPlaying(not m.isPaused)
    sendProgressNow(false)
end sub

sub onVideoState(event as object)
    st = asStr(event.getData())
    print "[KrakenPlayer] state="; st; " pos="; intVal(m.video.position); " audioIdx="; m.selectedAudioIdx; " errCode="; intVal(m.video.errorCode); " errStr="; asStr(m.video.errorStr); " errMsg="; asStr(m.video.errorMsg)
    if st = "playing"
        m.hasStartedPlaying = true
        m.isPaused = false
        m.loadBg.visible = false
        m.loadLbl.visible = false
        posNow = realPositionSec()
        if posNow > 0 then m.lastKnownPos = posNow
        updateOsdMeta()
        if m.osdGroup.visible then updateOsdVisuals()
        emitNowPlaying(true)
    else if st = "paused"
        m.isPaused = true
        if m.osdGroup.visible then updateOsdVisuals()
        emitNowPlaying(false)
        sendProgressNow(false)
    else if st = "error"
        canFallback = (not m.fallbackUsed)
        if canFallback
            if m.playback = invalid then canFallback = false
        end if
        if canFallback
            m.fallbackUsed = true
            posSec = realPositionSec()
            if posSec <= 0 then posSec = m.lastKnownPos
            oldSid = asStr(m.playback.sessionId)
            stopStreamOnly(oldSid)
            m.video.control = "stop"
            m.video.content = invalid
            keepAudio = m.selectedAudioIdx
            if keepAudio < 0 and m.playback.selectedAudioTrack <> invalid
                keepAudio = intVal(m.playback.selectedAudioTrack)
            end if
            wantForceHls = (keepAudio > 0 or m.manualAudioPicked or m.selectedQuality <> "original" or not boolVal(m.playback.direct))
            requestStream(intVal(m.playback.mediaId), asStr(m.playback.title), posSec, keepAudio, true, "", wantForceHls, m.selectedQuality)
        else
            m.loadBg.visible = true
            m.loadLbl.visible = true
            errDet = cleanText(m.video.errorMsg)
            if errDet <> ""
                m.loadLbl.text = "Error de reproducción: " + errDet + " (Atrás)"
            else
                m.loadLbl.text = "No se pudo reproducir este archivo en Roku (presiona Atrás)"
            end if
        end if
    else if st = "finished"
        if m.hasStartedPlaying and not m.closing
            sendProgressNow(true)
            closePlayer(true)
        end if
    end if
end sub

sub stopStreamOnly(sid as dynamic)
    sVal = asStr(sid)
    if sVal = "" then return
    t = CreateObject("roSGNode", "KrakenApiTask")
    t.action = "stopPlayback"
    t.payload = { sid: sVal }
    m.stopTask = t
    t.control = "RUN"
end sub

sub closePlayer(alreadySaved = false as boolean)
    if m.closing then return
    m.closing = true
    m.progressTimer.control = "stop"
    m.osdTimer.control = "stop"
    m.subTimer.control = "stop"
    m.uiTickTimer.control = "stop"
    m.seekTimer.control = "stop"
    if not alreadySaved
        sendProgressNow(false)
    end if
    if m.playback <> invalid
        sidVal = asStr(m.playback.sessionId)
        if sidVal <> "" then stopStreamOnly(sidVal)
    end if
    m.video.control = "stop"
    m.video.content = invalid
    m.subLayer.visible = false
    m.osdGroup.visible = false
    m.menuGroup.visible = false
    m.top.nowPlaying = invalid
    m.top.closeRequested = true
end sub

sub togglePause()
    if m.isPaused
        m.isPaused = false
        m.video.control = "resume"
    else
        m.isPaused = true
        m.video.control = "pause"
    end if
    updateOsdVisuals()
end sub

sub queueSeek(deltaSec as integer)
    if m.playback = invalid then return
    basePos = realPositionSec()
    if m.pendingSeekSec >= 0 then basePos = m.pendingSeekSec
    target = basePos + deltaSec
    if target < 0 then target = 0
    dur = m.knownDuration
    if dur <= 0 then dur = intVal(m.video.duration) + m.startOffsetSec
    if dur > 8 and target > dur - 4 then target = dur - 4

    m.pendingSeekSec = target
    m.seekDeltaSec = target - realPositionSec()
    signTxt = "+"
    if m.seekDeltaSec < 0 then signTxt = ""
    m.osdSeekPreviewLbl.text = signTxt + m.seekDeltaSec.ToStr().Trim() + "s  ->  " + fmtPlayerSec(target)
    m.osdSeekPreviewLbl.visible = true

    showOsd(0, m.osdIdx)
    m.seekTimer.control = "stop"
    m.seekTimer.control = "start"
end sub

sub onSeekTimer()
    commitPendingSeek()
end sub

sub commitPendingSeek()
    if m.pendingSeekSec < 0 or m.playback = invalid then return
    target = m.pendingSeekSec
    m.pendingSeekSec = -1
    m.seekDeltaSec = 0
    m.osdSeekPreviewLbl.visible = false
    if boolVal(m.playback.direct) or boolVal(m.playback.virtualVod)
        m.video.seek = target
    else
        stopStreamOnly(m.playback.sessionId)
        m.video.control = "stop"
        m.video.content = invalid
        keepAud = m.selectedAudioIdx
        if keepAud < 0 then keepAud = intVal(m.playback.selectedAudioTrack)
        wantForceHls = (m.manualAudioPicked or keepAud > 0 or m.selectedQuality <> "original" or not boolVal(m.playback.direct))
        requestStream(intVal(m.playback.mediaId), asStr(m.playback.title), target, keepAud, false, "", wantForceHls, m.selectedQuality)
    end if
    showOsd()
end sub

sub saveSubPrefs()
    t = CreateObject("roSGNode", "KrakenApiTask")
    t.action = "saveSubPrefs"
    t.payload = { subSize: m.subSize, subStyle: m.subStyle, subPref: m.subPref }
    m.prefTask = t
    t.control = "RUN"
end sub

sub renderMenuRows()
    cnt = m.menuActions.Count()
    if cnt = 0
        for i = 0 to 7
            m.menuRows[i].bg.visible = false
            m.menuRows[i].lbl.visible = false
        end for
        return
    end if

    if m.menuIdx < 0 then m.menuIdx = 0
    if m.menuIdx >= cnt then m.menuIdx = cnt - 1
    if m.menuIdx < m.menuScroll then m.menuScroll = m.menuIdx
    if m.menuIdx >= m.menuScroll + 8 then m.menuScroll = m.menuIdx - 7
    if m.menuScroll < 0 then m.menuScroll = 0

    for i = 0 to 7
        itemIdx = m.menuScroll + i
        row = m.menuRows[i]
        if itemIdx < cnt
            act = m.menuActions[itemIdx]
            row.bg.visible = true
            row.lbl.visible = true
            row.lbl.text = asStr(act.rowText)
            if itemIdx = m.menuIdx
                row.bg.blendColor = "0xFFFFFFFF"
                row.lbl.color = "0x05070BFF"
            else if boolVal(act.active)
                row.bg.blendColor = "0x10B98128"
                row.lbl.color = "0x34D399FF"
            else
                row.bg.blendColor = "0xFFFFFF12"
                row.lbl.color = "0xE5E7EBFF"
            end if
        else
            row.bg.visible = false
            row.lbl.visible = false
        end if
    end for
end sub

sub openSubtitleMenu(keepIdx = false as boolean)
    if m.playback = invalid then return
    m.osdTimer.control = "stop"
    m.menuTitleLbl.text = "Subtítulos y Estilo"
    subCnt = arrCount(m.playback.subtitles)
    if subCnt > 0
        m.menuSubLbl.text = "Arriba/Abajo para elegir · OK para aplicar · Atrás para volver"
    else
        m.menuSubLbl.text = "Este archivo no incluye subtítulos disponibles"
    end if

    m.menuActions = []
    offActive = (m.activeSubUrl = "")
    prefix = "   "
    if offActive then prefix = "* "
    m.menuActions.Push({ kind: "sub", url: "", title: "", active: offActive, rowText: prefix + "Subtítulos: Apagados" })

    if subCnt > 0
        for each s in m.playback.subtitles
            sUrl = asStr(s.url)
            sTitle = cleanText(s.title)
            isAct = (m.activeSubUrl = sUrl)
            mk = "   "
            if isAct then mk = "* "
            m.menuActions.Push({ kind: "sub", url: sUrl, title: sTitle, active: isAct, rowText: mk + sTitle })
        end for
    else
        m.menuActions.Push({ kind: "noop", active: false, rowText: "   (Sin pistas de subtítulos en este video)" })
    end if

    szLabel = "Normal"
    if m.subSize = "large" then szLabel = "Grande"
    m.menuActions.Push({ kind: "sub_size", active: false, rowText: "   Tamaño: " + szLabel + " (cambiar)" })

    stLabel = "Caja Netflix"
    if m.subStyle = "shadow" then stLabel = "Sombra limpia"
    if m.subStyle = "yellow" then stLabel = "Texto amarillo"
    m.menuActions.Push({ kind: "sub_style", active: false, rowText: "   Estilo: " + stLabel + " (cambiar)" })

    if not keepIdx
        m.menuIdx = 0
        m.menuScroll = 0
    end if
    m.menuGroup.visible = true
    m.focusAnchor.setFocus(true)
    renderMenuRows()
end sub

sub openAudioMenu()
    if m.playback = invalid then return
    m.osdTimer.control = "stop"
    m.menuTitleLbl.text = "Pista de Audio"
    audCnt = arrCount(m.playback.audioTracks)
    selAud = getEffectiveAudioIndex()
    print "[KrakenPlayer] openAudioMenu audCnt="; audCnt; " selAud="; selAud
    if audCnt > 1
        m.menuSubLbl.text = "Arriba/Abajo para elegir · OK para cambiar audio · Atrás para volver"
    else
        m.menuSubLbl.text = "Solo hay una pista de audio en este archivo"
    end if

    m.menuActions = []
    focusRow = 0

    if audCnt > 0
        for i = 0 to audCnt - 1
            a = m.playback.audioTracks[i]
            idxInt = intVal(a.index)
            isAct = (idxInt = selAud)
            if isAct then focusRow = i
            mk = "   "
            if isAct then mk = "* "
            lbl = cleanText(a.title)
            m.menuActions.Push({ kind: "audio", index: idxInt, label: lbl, active: isAct, rowText: mk + lbl })
        end for
    else
        m.menuActions.Push({ kind: "noop", active: true, rowText: "* Audio original único" })
    end if

    m.menuIdx = focusRow
    m.menuScroll = 0
    m.menuGroup.visible = true
    m.focusAnchor.setFocus(true)
    renderMenuRows()
end sub

sub openQualityMenu()
    if m.playback = invalid then return
    m.osdTimer.control = "stop"
    m.menuTitleLbl.text = "Calidad de Video"
    m.menuSubLbl.text = "Ajusta la resolución para ahorrar datos o en redes lentas"

    opts = [
        { q: "original", l: "Original (máxima calidad)" },
        { q: "1080p", l: "1080p (6 Mbps)" },
        { q: "720p", l: "720p (3 Mbps)" },
        { q: "480p", l: "480p (Ahorro)" },
        { q: "360p", l: "360p (Red baja)" }
    ]
    m.menuActions = []
    focusRow = 0
    for i = 0 to opts.Count() - 1
        it = opts[i]
        isAct = (it.q = m.selectedQuality)
        if isAct then focusRow = i
        mk = "   "
        if isAct then mk = "* "
        m.menuActions.Push({ kind: "quality", quality: it.q, label: it.l, active: isAct, rowText: mk + it.l })
    end for

    m.menuIdx = focusRow
    m.menuScroll = 0
    m.menuGroup.visible = true
    m.focusAnchor.setFocus(true)
    renderMenuRows()
end sub

sub closeTrackMenu()
    m.menuGroup.visible = false
    m.focusAnchor.setFocus(true)
    showOsd(1, m.osdIdx)
end sub

sub confirmMenuSelection()
    if m.menuIdx < 0 or m.menuIdx >= m.menuActions.Count() then return
    act = m.menuActions[m.menuIdx]
    knd = asStr(act.kind)

    if knd = "noop"
        return
    else if knd = "sub"
        sUrl = asStr(act.url)
        if sUrl = ""
            m.subPref = "off"
            saveSubPrefs()
            loadSubtitleTrack("", "")
        else
            m.subPref = "auto"
            saveSubPrefs()
            loadSubtitleTrack(sUrl, asStr(act.title))
        end if
        closeTrackMenu()
    else if knd = "sub_size"
        if m.subSize = "large"
            m.subSize = "normal"
        else
            m.subSize = "large"
        end if
        applySubAppearance()
        saveSubPrefs()
        openSubtitleMenu(true)
    else if knd = "sub_style"
        if m.subStyle = "box"
            m.subStyle = "shadow"
        else if m.subStyle = "shadow"
            m.subStyle = "yellow"
        else
            m.subStyle = "box"
        end if
        applySubAppearance()
        saveSubPrefs()
        openSubtitleMenu(true)
    else if knd = "quality"
        wantQ = LCase(asStr(act.quality))
        m.menuGroup.visible = false
        m.osdGroup.visible = false
        m.focusAnchor.setFocus(true)
        if wantQ = m.selectedQuality
            showOsd(1, 5)
            return
        end if
        m.selectedQuality = wantQ
        m.fallbackUsed = false
        m.isPaused = false
        posSec = realPositionSec()
        if posSec <= 0 then posSec = m.lastKnownPos
        keepAud = m.selectedAudioIdx
        if keepAud < 0 then keepAud = intVal(m.playback.selectedAudioTrack)
        wantHls = (wantQ <> "original" or m.manualAudioPicked or keepAud > 0 or not boolVal(m.playback.direct))
        stopStreamOnly(m.playback.sessionId)
        m.video.control = "stop"
        m.video.content = invalid
        requestStream(intVal(m.playback.mediaId), asStr(m.playback.title), posSec, keepAud, false, "Cambiando calidad a " + qualityLabel(wantQ) + "…", wantHls, wantQ)
    else if knd = "audio"
        wantIdx = intVal(act.index)
        audCnt = arrCount(m.playback.audioTracks)
        isDirect = boolVal(m.playback.direct)
        m.menuGroup.visible = false
        m.osdGroup.visible = false
        m.focusAnchor.setFocus(true)

        if audCnt <= 1
            showOsd(1, 4)
            return
        end if

        m.manualAudioPicked = true
        m.selectedAudioIdx = wantIdx
        m.fallbackUsed = false
        m.isPaused = false

        ' Intentar cambio nativo instantáneo solo en MP4 Direct Play (calidad Original) con códec compatible
        if isDirect and m.selectedQuality = "original"
            avail = m.video.availableAudioTracks
            trkCodec = ""
            for each trkItem in m.playback.audioTracks
                if intVal(trkItem.index) = wantIdx
                    trkCodec = LCase(asStr(trkItem.codec))
                    exit for
                end if
            end for
            nativeOk = (trkCodec = "aac" or trkCodec = "mp3" or trkCodec = "")
            if nativeOk and arrCount(avail) = audCnt and wantIdx >= 0 and wantIdx < arrCount(avail)
                if avail[wantIdx] <> invalid and asStr(avail[wantIdx].Track) <> ""
                    m.video.audioTrack = asStr(avail[wantIdx].Track)
                    m.playback.selectedAudioTrack = wantIdx
                    updateOsdMeta()
                    showOsd(1, 4)
                    return
                end if
            end if
        end if

        posSec = realPositionSec()
        if posSec <= 0 then posSec = m.lastKnownPos
        print "[KrakenPlayer] switchAudio HLS index="; wantIdx; " pos="; posSec; " qual="; m.selectedQuality; " wasDirect="; isDirect
        stopStreamOnly(m.playback.sessionId)
        m.video.control = "stop"
        m.video.content = invalid
        requestStream(intVal(m.playback.mediaId), asStr(m.playback.title), posSec, wantIdx, false, "Cambiando audio a " + cleanText(act.label) + "…", true, m.selectedQuality)
    end if
end sub

sub activateOsdButton()
    if m.osdIdx = 0
        queueSeek(-15)
    else if m.osdIdx = 1
        togglePause()
        showOsd(1, 1)
    else if m.osdIdx = 2
        queueSeek(15)
    else if m.osdIdx = 3
        openSubtitleMenu()
    else if m.osdIdx = 4
        openAudioMenu()
    else if m.osdIdx = 5
        openQualityMenu()
    else if m.osdIdx = 6
        closePlayer()
    end if
end sub

function onKeyEvent(key as string, press as boolean) as boolean
    if not press then return false

    if m.menuGroup.visible
        if key = "up"
            if m.menuIdx > 0 then m.menuIdx = m.menuIdx - 1
            renderMenuRows()
            return true
        else if key = "down"
            if m.menuIdx < m.menuActions.Count() - 1 then m.menuIdx = m.menuIdx + 1
            renderMenuRows()
            return true
        else if key = "OK" or key = "play"
            print "[KrakenPlayer] menuKey="; key; " idx="; m.menuIdx
            confirmMenuSelection()
            return true
        else if key = "back" or key = "options"
            closeTrackMenu()
            return true
        end if
        return true
    end if

    if m.osdGroup.visible
        if key = "rewind" or key = "instantreplay"
            queueSeek(-15)
            return true
        else if key = "fastforward"
            queueSeek(15)
            return true
        end if

        if m.osdRow = 0
            if key = "left"
                queueSeek(-15)
                return true
            else if key = "right"
                queueSeek(15)
                return true
            else if key = "down"
                if m.pendingSeekSec >= 0 then commitPendingSeek()
                showOsd(1, m.osdIdx)
                return true
            else if key = "OK" or key = "play"
                if m.pendingSeekSec >= 0
                    commitPendingSeek()
                else
                    togglePause()
                    showOsd(0, m.osdIdx)
                end if
                return true
            else if key = "up" or key = "back"
                hideOsd()
                return true
            end if
            return true
        else
            if key = "left"
                if m.osdIdx > 0 then m.osdIdx = m.osdIdx - 1
                showOsd(1, m.osdIdx)
                return true
            else if key = "right"
                if m.osdIdx < m.osdBtns.Count() - 1 then m.osdIdx = m.osdIdx + 1
                showOsd(1, m.osdIdx)
                return true
            else if key = "up"
                showOsd(0, m.osdIdx)
                return true
            else if key = "down"
                return true
            else if key = "OK"
                activateOsdButton()
                return true
            else if key = "play"
                togglePause()
                showOsd(1, 1)
                return true
            else if key = "options"
                openSubtitleMenu()
                return true
            else if key = "back"
                hideOsd()
                return true
            end if
            return true
        end if
    end if

    if key = "back"
        closePlayer()
        return true
    else if key = "OK" or key = "play"
        togglePause()
        showOsd(1, 1)
        return true
    else if key = "up"
        showOsd(1, 1)
        return true
    else if key = "down" or key = "options"
        showOsd(1, 3)
        return true
    else if key = "left" or key = "rewind" or key = "instantreplay"
        queueSeek(-15)
        return true
    else if key = "right" or key = "fastforward"
        queueSeek(15)
        return true
    end if
    return true
end function
