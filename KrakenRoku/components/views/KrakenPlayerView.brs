sub init()
    m.focusAnchor = m.top.findNode("focusAnchor")
    m.video = m.top.findNode("video")
    m.loadView = m.top.findNode("loadView")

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
    m.osdClockLbl = m.top.findNode("osdClockLbl")
    m.osdEndLbl = m.top.findNode("osdEndLbl")
    m.osdBtnRow = m.top.findNode("osdBtnRow")
    m.nextCard = m.top.findNode("nextCard")
    m.nextTitleLbl = m.top.findNode("nextTitleLbl")
    m.osdBtns = []
    m.queue = []
    m.room = invalid
    m.roomMisses = 0
    m.nextDismissed = false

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
    m.chatTimer = m.top.findNode("chatTimer")
    m.seekTimer = m.top.findNode("seekTimer")
    m.holdTimer = m.top.findNode("holdTimer")
    m.seekGuard = m.top.findNode("seekGuard")

    m.video.observeField("state", "onVideoState")
    m.progressTimer.observeField("fire", "onProgressTick")
    m.osdTimer.observeField("fire", "onOsdTimeout")
    m.subTimer.observeField("fire", "onSubTick")
    m.uiTickTimer.observeField("fire", "onUiTick")
    m.chatTimer.observeField("fire", "onChatTimeout")
    m.seekTimer.observeField("fire", "onSeekTimer")
    m.video.observeField("position", "onVideoPosition")
    m.holdTimer.observeField("fire", "onHoldTick")
    m.seekGuard.observeField("fire", "onSeekGuard")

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
    m.streamLoading = false
    m.startFix = 0
    m.playClock = invalid
    m.furthestPos = 0
    m.nativeSeekTo = -1
    m.holdDir = 0
    m.holdTicks = 0
    m.autoTestSub = false
    buildOsdButtons()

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
    m.remoteSeekSec = -1
end sub

sub focusView()
    m.focusAnchor.setFocus(true)
end sub

sub onPlayTargetChanged()
    tgt = m.top.playTarget
    if tgt = invalid then return
    if tgt.video = invalid then return
    ' Lo que hubiera del video anterior se cierra aquí: su avance no debe caer en el nuevo.
    if m.playback <> invalid then stopStreamOnly(m.playback.sessionId)
    m.playback = invalid
    m.streamTask = invalid
    m.progressTimer.control = "stop"
    m.subTimer.control = "stop"
    m.video.control = "stop"
    m.video.content = invalid
    m.knownDuration = 0
    m.startOffsetSec = 0
    m.curVideo = tgt.video
    m.room = tgt.room
    m.roomMisses = 0
    m.nextDismissed = false
    m.nextCard.visible = false
    if arrCount(tgt.queue) > 0
        m.queue = tgt.queue
    else
        m.queue = []
        if m.room = invalid then loadQueueFor(tgt.video)
    end if
    buildOsdButtons()
    m.fallbackUsed = false
    m.hasStartedPlaying = false
    m.manualAudioPicked = false
    m.closing = false
    m.isPaused = false
    m.finishedAll = false
    m.osdRow = 1
    m.osdIdx = 1
    m.pendingSeekSec = -1
    m.remoteSeekSec = -1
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
    m.streamLoading = true
    m.startFix = 0
    m.playClock = invalid
    m.furthestPos = 0
    m.nativeSeekTo = -1
    m.seekGuard.control = "stop"
    print "[KrakenPlayer] requestStream id="; mediaId; " start="; m.requestedStartSec; " audio="; audioIdx; " qual="; useQual; " force="; forceTranscode; " forceHls="; forceHls
    m.seekTimer.control = "stop"
    m.pendingSeekSec = -1
    m.seekDeltaSec = 0
    m.osdSeekPreviewLbl.visible = false

    m.loadView.failed = false
    m.loadView.visible = true
    if customMsg <> ""
        m.loadView.text = customMsg
    else
        m.loadView.text = "Preparando """ + title + """…"
    end if

    sharedSid = ""
    if m.room <> invalid then sharedSid = asStr(m.room.hlsSid)
    task = CreateObject("roSGNode", "KrakenApiTask")
    task.action = "startPlayback"
    task.payload = {
        mediaId: mediaId,
        title: title,
        startSeconds: intVal(startSec),
        audioTrack: audioIdx,
        forceTranscode: forceTranscode,
        forceHls: forceHls,
        quality: useQual,
        sharedSid: sharedSid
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
    qi = osdIndexOf("quality")
    if qi >= 0
        m.osdBtns[qi].node.label = "Calidad"
        if m.selectedQuality <> "original" then m.osdBtns[qi].node.label = qTxt
    end if
    if m.room <> invalid
        m.osdMetaLbl.text = "Sala " + asStr(m.room.code) + "  •  " + asStr(m.room.count) + " en la sala"
        if boolVal(m.room.hostOnly) then m.osdMetaLbl.text = m.osdMetaLbl.text + "  •  Controla " + cleanText(m.room.hostName)
        return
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
    stale = (m.closing or m.streamTask = invalid)
    if not stale then stale = (not m.streamTask.isSameNode(event.getRoSGNode()))
    if stale
        ' Se salió o se eligió otro video mientras cargaba: no debe sonar oculto.
        if res <> invalid
            if res.playback <> invalid then stopStreamOnly(res.playback.sessionId)
        end if
        return
    end if
    m.loadView.visible = false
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
        m.loadView.failed = true
        m.loadView.visible = true
        m.loadView.text = err + " (presiona Atrás)"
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
            ' El segmento 0 ya inicia en hlsStart. Como la lista sigue creciendo, Roku la toma por
            ' un directo y entra cerca del final: al empezar a sonar se vuelve al segundo 0.
            m.startOffsetSec = hlsStart
            if not boolVal(pb.shared) then m.startFix = 1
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
    if m.activeSubUrl <> "" and m.subCues.Count() > 0
        ' Mismo video tras un salto o cambio de audio: los textos ya están cargados.
        m.lastSubText = ""
        m.subTimer.control = "start"
        updateOsdMeta()
    else if m.activeSubUrl <> ""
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
    ' Mientras carga, video.position vale 0: la posición real es la que se pidió.
    if m.streamLoading then return m.requestedStartSec
    if m.nativeSeekTo >= 0 then return m.nativeSeekTo
    posSec = intVal(m.video.position)
    return m.startOffsetSec + posSec
end function

' La primera posición real dice dónde entró Roku; startFix: 1 por comprobar, 2 volviendo al inicio.
sub onVideoPosition()
    if not m.streamLoading or m.playClock = invalid then return
    p = numVal(m.video.position)
    if p <= 0 then return
    secs = m.playClock.TotalMilliseconds() / 1000
    if m.startFix = 1
        print "[KrakenPlayer] primera posición "; p; " tras "; secs; " s"
        if p > secs + 2.5
            m.startFix = 2
            m.playClock.Mark()
            m.video.seek = 0
            return
        end if
    else if m.startFix = 2
        if p > secs + 2.5 and secs < 8 then return
    end if
    m.startFix = 0
    m.streamLoading = false
end sub

sub onUiTick()
    ' Salto pedido desde el teléfono mientras el video todavía cargaba.
    if m.remoteSeekSec >= 0 and m.hasStartedPlaying and not m.streamLoading
        remoteSeek(m.remoteSeekSec)
    end if
    if not m.streamLoading
        p = intVal(m.video.position)
        if m.nativeSeekTo >= 0
            if asStr(m.video.state) = "playing" and Abs(m.startOffsetSec + p - m.nativeSeekTo) <= 6
                m.nativeSeekTo = -1
                m.seekGuard.control = "stop"
            end if
        else if p > m.furthestPos
            m.furthestPos = p
        end if
    end if
    if m.osdGroup.visible and m.pendingSeekSec < 0 then refreshOsdProgress()
    updateNextCard()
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
        m.osdEndLbl.text = "Termina a las " + clockText(dur - posSec)
        w = Int(1728 * posSec / dur)
        if w < 0 then w = 0
        if w > 1728 then w = 1728
        m.osdProgFill.width = w
        m.osdThumb.translation = [86 + w, 871]
    else
        m.totTimeLbl.text = "--:--"
        m.osdProgFill.width = 0
        m.osdThumb.translation = [86, 871]
    end if
end sub

sub updateOsdVisuals()
    inBar = (m.osdRow = 0)
    m.osdBarFocus.visible = inBar
    if inBar then m.osdThumb.blendColor = "0x34D399FF" else m.osdThumb.blendColor = "0xFFFFFFFF"
    for i = 0 to m.osdBtns.Count() - 1
        b = m.osdBtns[i]
        b.node.focused = (m.osdRow = 1 and i = m.osdIdx)
        if b.k = "play"
            if m.isPaused
                b.node.icon = "ic_play"
                b.node.label = "Reanudar"
            else
                b.node.icon = "ic_pause"
                b.node.label = "Pausar"
            end if
        end if
    end for
    m.osdClockLbl.text = clockText(0)
end sub

function clockText(plusSec as integer) as string
    dt = CreateObject("roDateTime")
    dt.FromSeconds(dt.AsSeconds() + plusSec)
    dt.ToLocalTime()
    mins = dt.GetMinutes().ToStr().Trim()
    if Len(mins) = 1 then mins = "0" + mins
    return dt.GetHours().ToStr().Trim() + ":" + mins
end function

sub buildOsdButtons()
    defs = [
        { k: "rw", i: "ic_rewind", l: "-15 s" },
        { k: "play", i: "ic_pause", l: "Pausar" },
        { k: "fw", i: "ic_forward", l: "+15 s" }
    ]
    if nextInQueue() <> invalid then defs.Push({ k: "skip", i: "ic_next", l: "Siguiente" })
    defs.Push({ k: "subs", i: "ic_cc", l: "Subtítulos" })
    if m.room = invalid
        defs.Push({ k: "audio", i: "ic_audio", l: "Audio" })
        defs.Push({ k: "quality", i: "ic_quality", l: "Calidad" })
    end if
    cnt = m.osdBtnRow.getChildCount()
    if cnt > 0 then m.osdBtnRow.removeChildrenIndex(cnt, 0)
    m.osdBtns = []
    x0 = 960 - Int((defs.Count() * 64 + (defs.Count() - 1) * 56) / 2)
    for i = 0 to defs.Count() - 1
        node = m.osdBtnRow.createChild("RoundButton")
        node.translation = [x0 + i * 120, 924]
        node.icon = defs[i].i
        node.label = defs[i].l
        m.osdBtns.Push({ k: defs[i].k, node: node })
    end for
    if m.osdIdx >= m.osdBtns.Count() then m.osdIdx = 1
end sub

function osdIndexOf(k as string) as integer
    for i = 0 to m.osdBtns.Count() - 1
        if m.osdBtns[i].k = k then return i
    end for
    return -1
end function

' ---- siguiente episodio
function nextInQueue() as object
    if m.curVideo = invalid or m.room <> invalid then return invalid
    for i = 0 to m.queue.Count() - 2
        if intVal(m.queue[i].id) = intVal(m.curVideo.id) then return m.queue[i + 1]
    end for
    return invalid
end function

sub loadQueueFor(v as object)
    p = trimPath(v.path)
    if p = "" then return
    rx = CreateObject("roRegex", "(s\d{1,2}[ ._-]*e\d{1,3})|(\b\d{1,2}x\d{2,3}\b)|(/(temporada|season|temp|ova|especial|special)[^/]*/)", "i")
    if not rx.IsMatch(p) then return
    ' La carpeta de la serie es la que contiene a la de temporada.
    segs = p.Split("/")
    rs = CreateObject("roRegex", "^((temporadas?|seasons?|temp(orada)?|s|t)[ ._-]*\d{0,2}|ovas?|oads?|onas?|especiales|specials?)$", "i")
    root = []
    for i = 0 to segs.Count() - 2
        if i > 0 and rs.IsMatch(segs[i].Trim()) then exit for
        if segs[i] <> "" then root.Push(segs[i])
    end for
    if root.Count() < 2 then return
    t = CreateObject("roSGNode", "KrakenApiTask")
    t.action = "episodes"
    t.payload = { path: root.Join("/"), tmdbId: 0 }
    t.observeField("response", "onQueueLoaded")
    m.queueTask = t
    t.control = "RUN"
end sub

sub onQueueLoaded(event as object)
    if m.queueTask = invalid then return
    if not m.queueTask.isSameNode(event.getRoSGNode()) then return
    res = event.getData()
    if res = invalid or not boolVal(res.ok) or res.data = invalid then return
    if arrCount(res.data.items) = 0 then return
    m.queue = res.data.items
    keep = "play"
    if m.osdIdx < m.osdBtns.Count() then keep = m.osdBtns[m.osdIdx].k
    buildOsdButtons()
    m.osdIdx = osdIndexOf(keep)
    if m.osdIdx < 0 then m.osdIdx = 1
    updateOsdVisuals()
end sub

sub updateNextCard()
    nx = nextInQueue()
    show = false
    if nx <> invalid and m.hasStartedPlaying and not m.nextDismissed and m.pendingSeekSec < 0 and m.knownDuration > 120
        rest = m.knownDuration - realPositionSec()
        show = (rest > 0 and rest <= 25)
        if show then m.nextTitleLbl.text = cleanText(nx.title)
    end if
    m.nextCard.visible = (show and not m.osdGroup.visible and not m.menuGroup.visible)
end sub

sub playNextEpisode(finished as boolean)
    nx = nextInQueue()
    if nx = invalid then return
    sendProgressNow(finished)
    m.top.playTarget = { video: nx, startSeconds: 0, audioIdx: m.selectedAudioIdx, quality: m.selectedQuality, queue: m.queue }
    focusView()
end sub

' ---- Sala de Cine: Roku entra como participante
function roomLocked() as boolean
    if m.room = invalid then return false
    if not boolVal(m.room.hostOnly) then return false
    m.osdMetaLbl.text = "En esta sala controla " + cleanText(m.room.hostName)
    return true
end function

sub tellRoom(act as string, t as integer)
    if m.room <> invalid and not boolVal(m.room.hostOnly) then m.top.roomSync = { act: act, time: t }
end sub

sub onRoomState()
    st = m.top.roomState
    if st = invalid or m.room = invalid or m.closing then return
    r = st.room
    if r = invalid
        ' Dos consultas seguidas sin la sala: se cerró o el organizador nos sacó.
        m.roomMisses = m.roomMisses + 1
        if m.roomMisses >= 2 then roomEnded()
        return
    end if
    m.roomMisses = 0
    old = m.room
    m.room = r
    if intVal(r.mediaId) <> intVal(old.mediaId) and intVal(r.mediaId) > 0
        m.top.playTarget = { video: { id: intVal(r.mediaId), title: asStr(r.title), path: asStr(r.path), kind: "movie" }, startSeconds: intVal(r.time), audioIdx: intVal(r.audio), quality: asStr(r.quality), room: r }
        return
    end if
    if asStr(r.hlsSid) <> asStr(old.hlsSid) or intVal(r.audio) <> intVal(old.audio) or asStr(r.quality) <> asStr(old.quality)
        m.selectedQuality = asStr(r.quality)
        m.selectedAudioIdx = intVal(r.audio)
        m.video.control = "stop"
        requestStream(intVal(r.mediaId), cleanText(r.title), intVal(r.time), m.selectedAudioIdx, false, "La sala cambió el stream…", (asStr(r.hlsSid) <> "" or m.selectedAudioIdx > 0), m.selectedQuality)
        return
    end if
    updateOsdMeta()
    if m.playback = invalid or not m.hasStartedPlaying then return
    if arrCount(st.syncs) > 0
        s = st.syncs[st.syncs.Count() - 1]
        if asStr(s.roomId) = asStr(r.id)
            if Abs(realPositionSec() - intVal(s.time)) > 3 then seekRoomTo(intVal(s.time))
        end if
    else if boolVal(r.playing) and Abs(realPositionSec() - intVal(r.time)) > 12
        ' El minuto publicado puede tener unos segundos: solo se corrige un desfase claro.
        seekRoomTo(intVal(r.time))
    end if
    if boolVal(r.playing) and m.isPaused
        m.isPaused = false
        m.video.control = "resume"
    else if not boolVal(r.playing) and not m.isPaused
        m.isPaused = true
        m.video.control = "pause"
    end if
end sub

sub seekRoomTo(t as integer)
    if m.streamLoading then return
    rel = t - m.startOffsetSec
    if rel < 0
        ' El organizador volvió a antes de donde empieza lo que tenemos: se pide desde ahí.
        restartStreamAt(t)
        return
    end if
    m.video.seek = rel
end sub

sub roomEnded()
    wasShared = false
    if m.playback <> invalid then wasShared = boolVal(m.playback.shared)
    m.room = invalid
    m.top.roomLeft = true
    buildOsdButtons()
    if wasShared
        ' El stream era del organizador: seguir por cuenta propia desde el mismo minuto.
        at = realPositionSec()
        m.video.control = "stop"
        requestStream(intVal(m.playback.mediaId), asStr(m.playback.title), at, m.selectedAudioIdx, false, "La sala terminó. Sigues por tu cuenta…", true, m.selectedQuality)
    else
        updateOsdMeta()
        m.osdMetaLbl.text = "La sala terminó"
        showOsd()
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
    rawPath = ""
    if m.curVideo <> invalid then rawPath = asStr(m.curVideo.path)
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
        mediaType: "video",
        mediaId: intVal(m.playback.mediaId)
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
        if m.playClock = invalid
            m.playClock = CreateObject("roTimespan")
            m.playClock.Mark()
        end if
        m.hasStartedPlaying = true
        m.isPaused = false
        m.loadView.visible = false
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
            m.loadView.failed = true
            m.loadView.visible = true
            errDet = cleanText(m.video.errorMsg)
            if errDet <> ""
                m.loadView.text = "Error de reproducción: " + errDet + " (Atrás)"
            else
                m.loadView.text = "No se pudo reproducir este archivo en Roku (presiona Atrás)"
            end if
        end if
    else if st = "finished"
        if m.hasStartedPlaying and not m.closing
            if nextInQueue() <> invalid
                playNextEpisode(true)
            else
                m.finishedAll = true
                sendProgressNow(true)
                closePlayer(true)
            end if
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
    m.chatTimer.control = "stop"
    onChatTimeout()
    m.seekTimer.control = "stop"
    m.seekGuard.control = "stop"
    stopHold()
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
    m.playback = invalid
    m.streamTask = invalid
    m.queueTask = invalid
    m.nextCard.visible = false
    if m.room <> invalid
        m.room = invalid
        m.top.roomLeft = true
    end if
    m.top.nowPlaying = invalid
    m.top.closeRequested = true
end sub

sub togglePause()
    if m.playback = invalid or roomLocked() then return
    if m.isPaused
        m.isPaused = false
        m.video.control = "resume"
        tellRoom("play", realPositionSec())
    else
        m.isPaused = true
        m.video.control = "pause"
        tellRoom("pause", realPositionSec())
    end if
    updateOsdVisuals()
end sub

sub queueSeek(deltaSec as integer)
    if m.playback = invalid then return
    if roomLocked()
        showOsd(1, m.osdIdx)
        roomLocked()
        return
    end if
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
    tellRoom("seek", target)
    if boolVal(m.playback.shared)
        seekRoomTo(target)
    else if boolVal(m.playback.direct) or boolVal(m.playback.virtualVod)
        m.video.seek = target
    else
        ' Lo ya reproducido sigue en el servidor: ahí el salto es inmediato, sin otra conversión.
        rel = target - m.startOffsetSec
        ready = intVal(m.video.duration) - 10
        if ready < m.furthestPos then ready = m.furthestPos
        if not m.streamLoading and rel >= 0 and rel <= ready
            print "[KrakenPlayer] salto directo a "; target
            m.nativeSeekTo = target
            m.video.seek = rel
            m.seekGuard.control = "stop"
            m.seekGuard.control = "start"
        else
            restartStreamAt(target)
        end if
    end if
    showOsd()
end sub

sub restartStreamAt(target as integer)
    stopStreamOnly(m.playback.sessionId)
    m.isPaused = false
    m.video.control = "stop"
    m.video.content = invalid
    keepAud = m.selectedAudioIdx
    if keepAud < 0 then keepAud = intVal(m.playback.selectedAudioTrack)
    requestStream(intVal(m.playback.mediaId), asStr(m.playback.title), target, keepAud, false, "Saltando a " + fmtPlayerSec(target) + "…", true, m.selectedQuality)
end sub

' El salto directo no llegó a su sitio: se pide el video desde ese minuto.
sub onSeekGuard()
    if m.closing or m.playback = invalid or m.nativeSeekTo < 0 or m.isPaused then return
    target = m.nativeSeekTo
    m.nativeSeekTo = -1
    restartStreamAt(target)
end sub

sub onChatTimeout()
    m.top.findNode("chatGroup").visible = false
end sub

' ---- control remoto desde el teléfono o la web
sub onRemoteCmd()
    c = m.top.remoteCmd
    if c = invalid or m.closing then return
    act = asStr(c.act)
    if act = "stop"
        closePlayer()
        return
    else if act = "seek"
        remoteSeek(intVal(c.value))
        return
    else if act = "chat"
        m.top.findNode("chatFromLbl").text = asStr(c.from)
        m.top.findNode("chatTextLbl").text = asStr(c.text)
        m.top.findNode("chatGroup").visible = true
        m.chatTimer.control = "stop"
        m.chatTimer.control = "start"
        return
    end if
    if m.playback = invalid then return
    if act = "play"
        if m.isPaused then togglePause()
        showOsd()
    else if act = "pause"
        if not m.isPaused then togglePause()
        showOsd()
    else if act = "next"
        if not roomLocked() then playNextEpisode(false)
    else if act = "prev"
        if roomLocked() then return
        pv = invalid
        for i = 1 to m.queue.Count() - 1
            if m.curVideo <> invalid and intVal(m.queue[i].id) = intVal(m.curVideo.id) then pv = m.queue[i - 1]
        end for
        ' Como en un reproductor de música: pasado el principio, "anterior" vuelve a empezar.
        if pv = invalid or realPositionSec() > 10
            remoteSeek(0)
        else
            sendProgressNow(false)
            m.top.playTarget = { video: pv, startSeconds: 0, audioIdx: m.selectedAudioIdx, quality: m.selectedQuality, queue: m.queue }
            focusView()
        end if
    else if act = "mute"
        m.video.mute = not m.video.mute
    else if act = "audio"
        if roomLocked() then return
        idx = intVal(c.value)
        if idx < 0 or idx >= arrCount(m.playback.audioTracks) then return
        m.menuActions = [{ kind: "audio", index: idx, label: cleanText(m.playback.audioTracks[idx].title) }]
        m.menuIdx = 0
        confirmMenuSelection()
    else if act = "sub"
        idx = intVal(c.value)
        pick = { kind: "sub", url: "", title: "" }
        if idx >= 0
            if idx >= arrCount(m.playback.subtitles) then return
            pick.url = asStr(m.playback.subtitles[idx].url)
            pick.title = cleanText(m.playback.subtitles[idx].title)
        end if
        m.menuActions = [pick]
        m.menuIdx = 0
        confirmMenuSelection()
    end if
end sub

sub remoteSeek(target as integer)
    if m.playback = invalid or m.streamLoading or not m.hasStartedPlaying
        m.remoteSeekSec = target
        return
    end if
    m.remoteSeekSec = -1
    if roomLocked() then return
    if target < 0 then target = 0
    if m.knownDuration > 8 and target > m.knownDuration - 4 then target = m.knownDuration - 4
    if Abs(realPositionSec() - target) < 2 then return
    m.seekTimer.control = "stop"
    m.pendingSeekSec = target
    commitPendingSeek()
end sub

' ---- mantener pulsado para avanzar o retroceder
sub startHold(dir as integer)
    queueSeek(15 * dir)
    if m.pendingSeekSec < 0 then return
    m.holdDir = dir
    m.holdTicks = 0
    m.holdTimer.control = "start"
end sub

sub stopHold()
    m.holdDir = 0
    m.holdTimer.control = "stop"
end sub

sub onHoldTick()
    m.holdTicks = m.holdTicks + 1
    if m.holdDir = 0 or m.closing or m.playback = invalid or m.menuGroup.visible or m.holdTicks > 200
        stopHold()
        return
    end if
    if m.holdTicks < 2
        ' Aún no se sabe si es una pulsación larga: se retrasa el salto pendiente.
        m.seekTimer.control = "stop"
        m.seekTimer.control = "start"
        return
    end if
    stp = 15
    if m.holdTicks > 8 then stp = 30
    if m.holdTicks > 20 then stp = 60
    queueSeek(stp * m.holdDir)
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
        m.menuSubLbl.text = "OK para aplicar, Atrás para volver"
    else
        m.menuSubLbl.text = "Este archivo no incluye subtítulos disponibles"
    end if

    m.menuActions = []
    offActive = (m.activeSubUrl = "")
    prefix = "   "
    if offActive then prefix = "•  "
    m.menuActions.Push({ kind: "sub", url: "", title: "", active: offActive, rowText: prefix + "Subtítulos: Apagados" })

    if subCnt > 0
        for each s in m.playback.subtitles
            sUrl = asStr(s.url)
            sTitle = cleanText(s.title)
            isAct = (m.activeSubUrl = sUrl)
            mk = "   "
            if isAct then mk = "•  "
            m.menuActions.Push({ kind: "sub", url: sUrl, title: sTitle, active: isAct, rowText: mk + sTitle })
        end for
    else
        m.menuActions.Push({ kind: "noop", active: false, rowText: "   (Sin pistas de subtítulos en este video)" })
    end if

    szLabel = "Normal"
    if m.subSize = "large" then szLabel = "Grande"
    m.menuActions.Push({ kind: "sub_size", active: false, rowText: "   Tamaño: " + szLabel + "" })

    stLabel = "Con fondo"
    if m.subStyle = "shadow" then stLabel = "Sombra limpia"
    if m.subStyle = "yellow" then stLabel = "Texto amarillo"
    m.menuActions.Push({ kind: "sub_style", active: false, rowText: "   Estilo: " + stLabel + "" })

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
        m.menuSubLbl.text = "OK para cambiar, Atrás para volver"
    else
        m.menuSubLbl.text = "Solo hay una pista de audio en este archivo"
    end if

    m.menuActions = []
    focusRow = 0

    if audCnt > 0
        for i = 0 to audCnt - 1
            a = m.playback.audioTracks[i]
            idxInt = i
            isAct = (idxInt = selAud)
            if isAct then focusRow = i
            mk = "   "
            if isAct then mk = "•  "
            lbl = cleanText(a.title)
            m.menuActions.Push({ kind: "audio", index: idxInt, label: lbl, active: isAct, rowText: mk + lbl })
        end for
    else
        m.menuActions.Push({ kind: "noop", active: true, rowText: "•  Audio original único" })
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
        if isAct then mk = "•  "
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
            showOsd(1, osdIndexOf("quality"))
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
            showOsd(1, osdIndexOf("audio"))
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
            if wantIdx >= 0 and wantIdx < audCnt then trkCodec = LCase(asStr(m.playback.audioTracks[wantIdx].codec))
            nativeOk = (trkCodec = "aac" or trkCodec = "mp3" or trkCodec = "")
            if nativeOk and arrCount(avail) = audCnt and wantIdx >= 0 and wantIdx < arrCount(avail)
                if avail[wantIdx] <> invalid and asStr(avail[wantIdx].Track) <> ""
                    m.video.audioTrack = asStr(avail[wantIdx].Track)
                    m.playback.selectedAudioTrack = wantIdx
                    updateOsdMeta()
                    showOsd(1, osdIndexOf("audio"))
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
    if m.osdIdx < 0 or m.osdIdx >= m.osdBtns.Count() then return
    k = m.osdBtns[m.osdIdx].k
    if k = "rw"
        queueSeek(-15)
    else if k = "play"
        togglePause()
        showOsd(1, 1)
        roomLocked()
    else if k = "fw"
        queueSeek(15)
    else if k = "skip"
        playNextEpisode(false)
    else if k = "subs"
        openSubtitleMenu()
    else if k = "audio"
        openAudioMenu()
    else if k = "quality"
        openQualityMenu()
    end if
end sub

function onKeyEvent(key as string, press as boolean) as boolean
    if not press
        if m.holdDir <> 0 then stopHold()
        return false
    end if
    stopHold()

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
        if key = "instantreplay"
            queueSeek(-15)
            return true
        else if key = "rewind"
            startHold(-1)
            return true
        else if key = "fastforward"
            startHold(1)
            return true
        end if

        if m.osdRow = 0
            if key = "left"
                startHold(-1)
                return true
            else if key = "right"
                startHold(1)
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

    if m.nextCard.visible
        if key = "OK"
            playNextEpisode(true)
            return true
        else if key = "back"
            m.nextDismissed = true
            m.nextCard.visible = false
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
        showOsd(1, osdIndexOf("subs"))
        return true
    else if key = "instantreplay"
        queueSeek(-15)
        return true
    else if key = "left" or key = "rewind"
        startHold(-1)
        return true
    else if key = "right" or key = "fastforward"
        startHold(1)
        return true
    end if
    return true
end function
