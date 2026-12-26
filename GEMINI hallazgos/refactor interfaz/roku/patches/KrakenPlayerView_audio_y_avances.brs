' ==============================================================================
' PROPUESTA DE PATCH — AUDIO Y GUARDADO DE AVANCES EN ROKU
' Archivos destino:
'   1) KrakenRoku/components/views/KrakenPlayerView.brs
'   2) KrakenRoku/components/tasks/KrakenApiTask.brs
'   3) KrakenRoku/components/MainScene.brs
' ==============================================================================

' ------------------------------------------------------------------------------
' PARTE 1: KrakenRoku/components/views/KrakenPlayerView.brs
' ------------------------------------------------------------------------------

' 1A) En init() agregar seguimiento de pista de audio elegida y última posición válida:
'     m.selectedAudioIdx = -1
'     m.lastKnownPos = 0
'     m.pendingCloseAfterSave = false

' 1B) En onPlayTargetChanged(): respetar audioIdx si viene preseleccionado desde MovieDetailView/SeriesDetailView
sub onPlayTargetChanged_PATCHED()
    tgt = m.top.playTarget
    if tgt = invalid then return
    m.closing = false
    m.hasStartedPlaying = false
    m.fallbackUsed = false
    m.lastKnownPos = intVal(tgt.startSec)
    if tgt.audioIdx <> invalid
        m.selectedAudioIdx = intVal(tgt.audioIdx)
    else
        m.selectedAudioIdx = -1
    end if
    ' ... resto de inicialización ...
    requestStream(intVal(tgt.mediaId), asStr(tgt.title), intVal(tgt.startSec), m.selectedAudioIdx, false)
end sub

' 1C) Helper unificado para guardar progreso (soporta forceFinished y conserva referencia viva del Task)
sub sendProgressNow(forceFinished as boolean)
    if m.playback = invalid then return
    midInt = intVal(m.playback.mediaId)
    if midInt <= 0 then return

    posSec = realPositionSec()
    if posSec > 0
        m.lastKnownPos = posSec
    else if m.lastKnownPos > 0
        ' Cuando Roku entra a "finished" o "stopped", m.video.position suele volver a 0.
        ' Usamos la última posición real conocida para no perder el avance.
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

sub onProgressTick_PATCHED()
    if m.playback = invalid then return
    emitNowPlaying(not m.isPaused)
    sendProgressNow(false)
end sub

' 1D) En onVideoState():
'   - Guardar progreso en "paused"
'   - En "error" fallback, PRESERVAR m.selectedAudioIdx (NO mandar -1!)
'   - En "finished", enviar forceFinished = true antes de cerrar
sub onVideoState_PATCHED(event as object)
    st = asStr(event.getData())
    print "[KrakenPlayer] state="; st; " pos="; intVal(m.video.position); " audioIdx="; m.selectedAudioIdx; " errCode="; intVal(m.video.errorCode); " errMsg="; asStr(m.video.errorMsg)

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
        ' FIX: guardar avance inmediatamente al pausar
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
            ' FIX CRÍTICO: conservar la pista de audio elegida en vez de resetear a -1
            keepAudio = m.selectedAudioIdx
            if keepAudio < 0 and m.playback.selectedAudioTrack <> invalid
                keepAudio = intVal(m.playback.selectedAudioTrack)
            end if
            requestStream(intVal(m.playback.mediaId), asStr(m.playback.title), posSec, keepAudio, true)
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
            ' FIX: marcar como terminado (force_finished = true) aunque position sea 0
            sendProgressNow(true)
            closePlayer(true)
        end if
    end if
end sub

' 1E) En confirmMenuSelection() -> knd = "audio":
'     Guardar m.selectedAudioIdx = wantIdx y resetear m.fallbackUsed = false
'     antes de llamar requestStream(..., wantIdx, false, true).

' 1F) En closePlayer(alreadySaved = false):
sub closePlayer_PATCHED(alreadySaved = false as boolean)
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


' ------------------------------------------------------------------------------
' PARTE 2: KrakenRoku/components/tasks/KrakenApiTask.brs -> saveProgress()
' ------------------------------------------------------------------------------
' Enviar force_finished y registrar logs si el servidor responde error (no silenciar fallos).

sub saveProgress_PATCHED(p as object)
    if p = invalid then return
    body = {
        media_id: intVal(p.mediaId),
        progress_seconds: intVal(p.progress),
        duration_seconds: intVal(p.duration),
        force_finished: boolVal(p.forceFinished)
    }
    res = httpCall("POST", "/api/progress", body, 8000)
    if res = invalid or not res.ok
        print "[KrakenApiTask] ERROR saveProgress media_id="; body.media_id; " status="; res
    else
        print "[KrakenApiTask] OK saveProgress media_id="; body.media_id; " pos="; body.progress_seconds; " finished="; body.force_finished
    end if
end sub


' ------------------------------------------------------------------------------
' PARTE 3: KrakenRoku/components/MainScene.brs -> onPlayerClosed()
' ------------------------------------------------------------------------------
' FIX: Al cerrar el reproductor, refrescar /api/tv/continue-watching (o la biblioteca)
' para que las barras de progreso y "Seguir viendo" se actualicen al instante en el Home.

sub onPlayerClosed_PATCHED()
    m.playerView.visible = false
    m.videoNowPlaying = invalid
    m.homeGroup.visible = true
    if isAudioMode()
        applyMusicView()
    else
        applyCatalogView()
        ' Disparar recarga silenciosa de avances / Seguir viendo
        reloadContinueWatchingSilent()
    end if
    restoreHomeFocus()
    sendRadarPing()
end sub

sub reloadContinueWatchingSilent()
    t = CreateObject("roSGNode", "KrakenApiTask")
    t.action = "loadHome" ' o acción dedicada "loadContinueWatching" que actualice m.continueWatching y barra de progreso
    t.observeField("result", "onContinueRefreshed")
    m.cwRefreshTask = t
    t.control = "RUN"
end sub
