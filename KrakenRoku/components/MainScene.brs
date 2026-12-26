sub init()
    for each id in ["focusAnchor", "homeGroup", "heroBackdropA", "heroBackdropB", "heroFadeInA", "heroFadeInB", "sectionDim", "heroGroup", "heroTitle", "heroMeta", "heroOverview", "heroPlayBg", "heroPlayIcon", "heroPlayLbl", "heroInfoBg", "heroInfoIcon", "heroInfoLbl", "heroWlBg", "heroWlLbl", "heroRandBg", "heroRandLbl", "sectionGroup", "gridTitleLbl", "gridInfoLbl", "filterClip", "filterTrack", "catalogGrid", "musicGrid", "emptyLbl", "homeRows", "navTrack", "navFocusLbl", "clockLbl", "loginView", "movieDetailView", "seriesDetailView", "searchView", "synapseView", "playerView", "musicPlayerView", "pickerModal", "pickerTitleLbl", "pickerSubLbl", "busyView", "radarTimer", "heroSpotTimer", "clockTimer"]
        m[id] = m.top.findNode(id)
    end for
    m.pickerRows = []
    for i = 0 to 7
        n = i.ToStr().Trim()
        m.pickerRows.Push({ bg: m.top.findNode("pRow" + n + "Bg"), lbl: m.top.findNode("pRow" + n + "Lbl") })
    end for

    m.catalogGrid.observeField("itemSelected", "onCatalogSelected")
    m.catalogGrid.observeField("itemFocused", "onCatalogFocused")
    m.musicGrid.observeField("itemSelected", "onMusicSelected")
    m.musicGrid.observeField("itemFocused", "onMusicFocused")
    m.homeRows.observeField("rowItemSelected", "onHomeRowSelected")
    m.homeRows.observeField("rowItemFocused", "onHomeRowFocused")
    m.radarTimer.observeField("fire", "sendRadarPing")
    m.heroSpotTimer.observeField("fire", "onHeroSpotTick")
    m.clockTimer.observeField("fire", "updateClock")
    m.heroBackdropA.observeField("loadStatus", "onHeroBackdropStatusA")
    m.heroBackdropB.observeField("loadStatus", "onHeroBackdropStatusB")

    m.loginView.observeField("authenticated", "onLoggedIn")
    m.movieDetailView.observeField("playRequest", "onMoviePlayRequest")
    m.movieDetailView.observeField("openSeries", "onOpenSeriesFromDetail")
    m.movieDetailView.observeField("watchlistChanged", "onWatchlistChanged")
    m.movieDetailView.observeField("closeRequested", "onDetailClosed")
    m.seriesDetailView.observeField("playRequest", "onSeriesPlayRequest")
    m.seriesDetailView.observeField("watchlistChanged", "onWatchlistChanged")
    m.seriesDetailView.observeField("closeRequested", "onDetailClosed")
    m.searchView.observeField("itemPicked", "onSearchPicked")
    m.searchView.observeField("musicPicked", "onSearchMusicPicked")
    m.searchView.observeField("closeRequested", "showHome")
    m.synapseView.observeField("itemPicked", "onSynapsePicked")
    m.synapseView.observeField("closeRequested", "showHome")
    m.playerView.observeField("closeRequested", "onPlayerClosed")
    m.playerView.observeField("nowPlaying", "onPlayerNowPlaying")
    m.playerView.observeField("roomLeft", "onRoomLeft")
    m.playerView.observeField("roomSync", "onRoomSyncOut")
    m.musicPlayerView.observeField("closeRequested", "onMusicPlayerClosed")
    m.musicPlayerView.observeField("nowPlaying", "onMusicNowPlaying")

    m.serverUrl = "http://192.168.68.61:7777"
    m.authToken = ""
    m.apiTasks = {}
    m.pingTasks = []
    m.autoLaunchHandled = false
    m.musicAutoPlayed = false
    m.radarLogged = false
    m.catalogFailed = false
    m.videoNowPlaying = invalid
    m.lastVideoState = invalid
    m.musicNowPlaying = invalid
    m.playedIds = {}

    ' Identificador fijo de Kraken en esta Roku: así conserva su sitio y su nombre en la lista de dispositivos.
    chan = CreateObject("roDeviceInfo").GetChannelClientId()
    m.radarSid = "rokutv_" + LCase(chan.Replace("-", ""))
    mdl = cleanText(CreateObject("roDeviceInfo").GetModelDisplayName())
    m.deviceName = "Roku TV"
    if mdl <> "" then m.deviceName = "Roku TV · " + mdl

    m.allVideos = []
    m.seenVideoIds = {}
    m.catalogTotal = 0
    m.continueWatching = []
    m.genres = []
    m.countries = []
    m.filteredVideos = []
    m.homeRowData = []
    m.heroVideo = invalid
    m.pendingHero = invalid
    m.activeHeroSlot = 0
    m.pendingHeroSlot = -1
    m.lastHeroBackdropUri = ""

    m.musicLoaded = false
    m.loadedMusicSection = ""
    m.allTracks = []
    m.musicGenres = []
    m.musicPlaylists = []
    m.musicTotal = 0
    m.nextMusicOffset = invalid
    m.musicLoadingMore = false
    m.activeMusicGenre = ""
    m.activePlaylistName = ""
    m.filteredTracks = []

    m.rooms = []
    m.room = invalid

    m.activeNav = "home"
    m.collectionGroups = []
    m.activeCollection = invalid
    m.pendingCollection = invalid
    m.quickKidMode = false
    m.watchlistKeys = {}
    m.activeGenre = ""
    m.activeCountry = ""
    m.activeSort = "title"
    m.filterChips = []
    m.filterNodes = []
    m.filterIdx = 0
    m.filterScrollX = 0
    m.focusArea = "nav"
    m.heroBtnIdx = 0
    m.detailFrom = "home"
    m.playerFrom = "home"
    m.musicFrom = "home"
    m.pickerMode = ""
    m.pickerLabels = []
    m.pickerKeys = []
    m.pickerIdx = 0
    m.pickerScroll = 0
    m.textDialog = invalid
    m.dialogMode = ""
    m.dialogText = invalid

    palette = CreateObject("roSGNode", "RSGPalette")
    palette.colors = {
        DialogBackgroundColor: "0x090D16FF",
        DialogItemColor: "0xE5E7EBFF",
        DialogTextColor: "0xFFFFFFFF",
        DialogFocusColor: "0x10B981FF",
        DialogFocusItemColor: "0x05070BFF",
        DialogSecondaryTextColor: "0x9CA3AFFF",
        DialogSecondaryItemColor: "0x9CA3AFFF",
        DialogFootprintColor: "0x9CA3AFFF"
    }
    m.top.palette = palette

    buildNav()
    updateClock()
    m.clockTimer.control = "start"
    runApi("loadSession", {})
end sub

sub runApi(action as string, payload as object)
    task = CreateObject("roSGNode", "KrakenApiTask")
    task.action = action
    task.payload = payload
    task.observeField("response", "onApiResponse")
    m.apiTasks[action] = task
    task.control = "RUN"
end sub

' Lo que siga en camino deja de tener dueño y su respuesta se descarta.
sub cancelApi(action as string)
    m.apiTasks.Delete(action)
end sub

' ---------------------------------------------------------------- barra superior
sub buildNav()
    m.navItems = [
        { k: "account", i: "ic_user", l: "Cuenta" },
        { k: "search", i: "ic_search", l: "Buscar" },
        { k: "home", i: "ic_home", l: "Inicio" },
        { k: "movies", i: "ic_movies", l: "Películas" },
        { k: "series", i: "ic_series", l: "Series" },
        { k: "watchlist", i: "ic_bookmark", l: "Por ver" },
        { k: "synapse", i: "ic_sparkles", l: "Sinapsis" },
        { k: "rooms", i: "ic_rooms", l: "Salas" },
        { k: "music", i: "ic_music", l: "Música" },
        { k: "ost", i: "ic_headphones", l: "OST Nerd" },
        { k: "playlists", i: "ic_playlists", l: "Playlists" },
        { k: "kids", i: "ic_kids", l: "Niños" },
        { k: "pin", i: "ic_lock", l: "Bóveda +18" }
    ]
    m.navIdx = 2
    m.navNodes = []
    for i = 0 to m.navItems.Count() - 1
        x = 576 + (i - 1) * 64
        if i = 0 then x = 104
        bg = m.navTrack.createChild("Poster")
        bg.uri = "pkg:/images/btn_circle_56.png"
        bg.width = 56
        bg.height = 56
        bg.translation = [x + 4, 26]
        ic = m.navTrack.createChild("Poster")
        ic.uri = "pkg:/images/" + m.navItems[i].i + ".png"
        ic.width = 26
        ic.height = 26
        ic.translation = [x + 19, 41]
        m.navNodes.Push({ bg: bg, ic: ic, x: x })
    end for
    m.roomsDot = m.navTrack.createChild("Poster")
    m.roomsDot.uri = "pkg:/images/btn_circle_56.png"
    m.roomsDot.width = 12
    m.roomsDot.height = 12
    m.roomsDot.blendColor = "0x34D399FF"
    m.roomsDot.translation = [576 + 6 * 64 + 44, 32]
    m.roomsDot.visible = false
    updateNav()
end sub

sub updateNav()
    inNav = (m.focusArea = "nav")
    for i = 0 to m.navNodes.Count() - 1
        n = m.navNodes[i]
        k = m.navItems[i].k
        isActive = (k = m.activeNav or (k = "kids" and m.quickKidMode))
        if inNav and i = m.navIdx
            n.bg.blendColor = "0xFFFFFFFF"
            n.ic.blendColor = "0x05070BFF"
        else if isActive
            n.bg.blendColor = "0x10B98138"
            n.ic.blendColor = "0x34D399FF"
        else
            n.bg.blendColor = "0xFFFFFF00"
            if k = "account" then n.bg.blendColor = "0x0F172AD8"
            n.ic.blendColor = "0xCBD5E1FF"
        end if
    end for
    m.navFocusLbl.visible = inNav
    if inNav
        txt = m.navItems[m.navIdx].l
        if m.navItems[m.navIdx].k = "kids"
            if m.quickKidMode then txt = "Niños: activado" else txt = "Niños: desactivado"
        end if
        m.navFocusLbl.text = txt
        m.navFocusLbl.translation = [m.navNodes[m.navIdx].x + 32 - 120, 88]
    end if
end sub

function navIndexOf(k as string) as integer
    for i = 0 to m.navItems.Count() - 1
        if m.navItems[i].k = k then return i
    end for
    return 2
end function

sub updateClock()
    dt = CreateObject("roDateTime")
    dt.ToLocalTime()
    mins = dt.GetMinutes().ToStr().Trim()
    if Len(mins) = 1 then mins = "0" + mins
    m.clockLbl.text = dt.GetHours().ToStr().Trim() + ":" + mins
end sub

sub activateNav(k as string)
    if k = "search"
        m.homeGroup.visible = false
        m.searchView.serverUrl = m.serverUrl
        m.searchView.token = m.authToken
        m.searchView.kidMode = m.quickKidMode
        m.searchView.catalogTotal = m.catalogTotal
        m.searchView.catalogItems = m.allVideos
        m.searchView.visible = true
        m.searchView.callFunc("resetAndOpen")
    else if k = "synapse"
        m.homeGroup.visible = false
        m.synapseView.serverUrl = m.serverUrl
        m.synapseView.kidMode = m.quickKidMode
        m.synapseView.visible = true
        m.synapseView.callFunc("resetWizard")
    else if k = "rooms"
        openRoomsPicker()
    else if k = "kids"
        m.quickKidMode = not m.quickKidMode
        m.activeNav = "home"
        m.heroVideo = invalid
        loadCatalogFirstPage()
    else if k = "pin"
        openTextDialog("pin", "Bóveda +18 (PIN, vacío para bloquear)", "Aplicar", true)
    else if k = "account"
        openAccountDialog()
    else
        openSection(k)
    end if
end sub

sub openSection(k as string)
    cancelApi("loadMusic")
    cancelApi("loadPlaylist")
    m.musicLoadingMore = false
    m.activeNav = k
    m.activeGenre = ""
    m.activeCountry = ""
    m.activeSort = "title"
    m.activeMusicGenre = ""
    m.activePlaylistName = ""
    m.filterIdx = 0
    m.filterScrollX = 0
    m.pendingHero = invalid
    if isAudioMode()
        need = "music"
        if k = "ost" then need = "nerd"
        ' Las playlists llegan con cualquier página de música.
        if m.musicLoaded and (k = "playlists" or (m.loadedMusicSection = need and m.loadedMusicGenre = ""))
            renderSection()
            focusContent()
        else
            loadMusicCatalog()
        end if
    else
        renderSection()
        focusContent()
    end if
    sendRadarPing()
end sub

sub renderSection()
    isHome = (m.activeNav = "home")
    m.heroGroup.visible = isHome
    m.homeRows.visible = isHome
    m.sectionGroup.visible = not isHome
    m.sectionDim.visible = not isHome
    m.emptyLbl.visible = false
    m.gridInfoLbl.text = ""
    buildFilterBar()
    if isHome
        renderHomeRows()
    else if isAudioMode()
        renderMusicView()
    else
        renderCatalogGrid()
    end if
    updateNav()
end sub

' ---------------------------------------------------------------- foco
sub setFocusArea(area as string)
    m.focusArea = area
    if area = "grid"
        if m.activeNav = "home"
            m.homeRows.setFocus(true)
        else
            activeGrid().setFocus(true)
        end if
    else
        m.focusAnchor.setFocus(true)
    end if
    updateNav()
    updateFilterBarVisuals()
    updateHeroButtons()
end sub

sub focusContent()
    if contentCount() > 0
        setFocusArea("grid")
    else if m.filterClip.visible
        setFocusArea("filter")
    else
        focusNav()
    end if
end sub

sub focusNav()
    m.navIdx = navIndexOf(m.activeNav)
    setFocusArea("nav")
end sub

sub restoreHomeFocus()
    area = m.focusArea
    if area = "grid" and contentCount() = 0 then area = "nav"
    setFocusArea(area)
end sub

function activeGrid() as object
    if isAudioMode() then return m.musicGrid
    return m.catalogGrid
end function

function showingPlaylistList() as boolean
    return (m.activeNav = "playlists" and m.activePlaylistName = "")
end function

function contentCount() as integer
    if m.activeNav = "home" then return m.homeRowData.Count()
    if showingPlaylistList() then return m.musicPlaylists.Count()
    if isAudioMode() then return m.filteredTracks.Count()
    return m.filteredVideos.Count()
end function

' ---------------------------------------------------------------- radar y salas
sub sendRadarPing()
    if m.authToken = "" then return
    np = invalid
    mType = "browse"
    libMode = "video"
    if isAudioMode() then libMode = "music"
    if m.playerView.visible and m.videoNowPlaying <> invalid
        np = m.videoNowPlaying
        mType = "video"
        libMode = "video"
    else if m.musicPlayerView.visible and m.musicNowPlaying <> invalid
        np = m.musicNowPlaying
        mType = "audio"
        libMode = "music"
    end if
    if np = invalid then np = {}
    task = CreateObject("roSGNode", "KrakenApiTask")
    task.action = "radarPing"
    task.payload = {
        sid: m.radarSid,
        deviceName: m.deviceName,
        isPlaying: boolVal(np.isPlaying),
        song: asStr(np.title),
        artist: asStr(np.artist),
        path: asStr(np.path),
        timeSec: intVal(np.pos),
        durationSec: intVal(np.dur),
        libraryMode: libMode,
        mediaType: mType
    }
    task.observeField("response", "onApiResponse")
    ' Se conservan varias: cada respuesta puede traer avisos que solo se entregan una vez.
    m.pingTasks.Push(task)
    if m.pingTasks.Count() > 4 then m.pingTasks.Shift()
    task.control = "RUN"
end sub

' Con algo en pantalla el teléfono espera respuesta rápida; en los menús basta con menos.
sub tuneRadar()
    want = 4
    if m.playerView.visible or m.musicPlayerView.visible or m.room <> invalid then want = 2
    if m.radarTimer.duration <> want
        m.radarTimer.duration = want
        m.radarTimer.control = "start"
    end if
end sub

' ---- órdenes del control remoto (teléfono o web)
sub runRemoteCommands(cmds as object)
    if arrCount(cmds) = 0 or m.loginView.visible then return
    media = invalid
    seekTo = -1
    for each c in cmds
        a = asStr(c.action)
        print "[KrakenRemote] orden="; Left(a, 24)
        if Left(a, 11) = "play_media_"
            media = ParseJson(Mid(a, 12))
            seekTo = -1
        else if Left(a, 8) = "seek_to_"
            seekTo = intVal(Mid(a, 9))
            if media = invalid then sendToPlayer("seek", seekTo)
        else if a = "toggle_shuffle"
            sendToPlayer("shuffle", 0)
        else if a = "toggle_loop"
            sendToPlayer("loop", 0)
        else if a = "toggle_mute"
            sendToPlayer("mute", 0)
        else if a = "play" or a = "pause" or a = "next" or a = "prev"
            sendToPlayer(a, 0)
        else if Left(a, 13) = "switch_audio_"
            sendToPlayer("audio", intVal(Mid(a, 14)))
        else if Left(a, 11) = "switch_sub_"
            v = Mid(a, 12)
            if v = "off" then sendToPlayer("sub", -1) else sendToPlayer("sub", intVal(v))
        else if Left(a, 14) = "enqueue_media_"
            q = ParseJson(Mid(a, 15))
            if q <> invalid and intVal(q.id) > 0 and m.musicPlayerView.visible
                m.musicPlayerView.remoteCmd = { act: "enqueue", track: remoteTrack(q) }
            end if
        else if Left(a, 11) = "party_chat_" or Left(a, 15) = "party_reaction_"
            pj = ParseJson(Mid(a, Instr(1, a, "{")))
            if pj <> invalid and m.playerView.visible
                m.playerView.remoteCmd = { act: "chat", from: asStr(pj.sender), text: asStr(pj.text) }
            end if
        else if Left(a, 17) = "admin_force_stop_"
            media = invalid
            sendToPlayer("stop", 0)
        end if
    end for
    ' El teléfono manda el video y el minuto como dos órdenes: si llegan juntas, empieza ya ahí.
    if media <> invalid then playRemoteMedia(media, seekTo)
end sub

sub sendToPlayer(act as string, value as integer)
    if m.playerView.visible
        m.playerView.remoteCmd = { act: act, value: value }
    else if m.musicPlayerView.visible
        m.musicPlayerView.remoteCmd = { act: act, value: value }
    end if
end sub

function remoteTrack(j as object) as object
    p = asStr(j.path)
    mime = "audio/mpeg"
    if LCase(Right(p, 5)) = ".flac" then mime = "audio/flac"
    if LCase(Right(p, 4)) = ".m4a" or LCase(Right(p, 4)) = ".aac" then mime = "audio/mp4"
    return { id: intVal(j.id), title: asStr(j.title), artist: asStr(j.artist), album: "", path: p, mime_type: mime, duration_seconds: intVal(j.duration), cover: "" }
end function

sub playRemoteMedia(j as object, startSec as integer)
    isVideo = (LCase(asStr(j.type)) = "video")
    if intVal(j.id) <= 0
        openPicker("No se pudo abrir en la Roku", ["Entendido"], ["close"], "notice", "", "Solo se puede enviar contenido de tu biblioteca Kraken.")
        return
    end if
    if startSec < 0 then startSec = intVal(j.start)
    ' Se cierra lo que esté sonando para que no queden dos cosas a la vez.
    if m.musicPlayerView.visible then m.musicPlayerView.remoteCmd = { act: "stop" }
    if isVideo
        startVideoPlayback({ video: { id: intVal(j.id), title: asStr(j.title), path: asStr(j.path), kind: "movie" }, startSeconds: startSec }, "home")
    else
        if m.playerView.visible then m.playerView.remoteCmd = { act: "stop" }
        hideAllViews()
        songs = [remoteTrack(j)]
        if arrCount(j.queue) > 0
            for each t in j.queue
                if intVal(t.id) > 0 then songs.Push(remoteTrack(t))
            end for
        end if
        playMusicQueue(songs, 0, "home")
        if startSec > 0 then m.musicPlayerView.remoteCmd = { act: "seek", value: startSec }
    end if
    tuneRadar()
end sub

sub onRadarReply(res as object)
    if not m.radarLogged
        m.radarLogged = true
        print "[KrakenRadar] ping ok="; boolVal(res.ok); " code="; intVal(res.code); " sid="; m.radarSid
    end if
    tuneRadar()
    if not boolVal(res.ok) or res.rooms = invalid then return
    runRemoteCommands(res.cmds)
    m.rooms = []
    mine = invalid
    for each r in res.rooms
        if m.room <> invalid and asStr(r.id) = asStr(m.room.id) then mine = r
        if asStr(r.hostSid) <> m.radarSid then m.rooms.Push(r)
    end for
    m.roomsDot.visible = (m.rooms.Count() > 0)
    if m.room <> invalid and m.playerView.visible
        m.playerView.roomState = { room: mine, syncs: res.syncs, sid: m.radarSid }
    end if
end sub

sub openRoomsPicker()
    labels = ["Entrar con un código"]
    keys = ["code"]
    for each r in m.rooms
        labels.Push(cleanText(r.title) + " · " + cleanText(r.hostName) + " (" + intVal(r.count).ToStr().Trim() + ")")
        keys.Push(asStr(r.id))
    end for
    subt = "No hay salas abiertas ahora. Con un código puedes entrar a una privada."
    if m.rooms.Count() > 0 then subt = "Elige una sala abierta o escribe el código de una privada"
    openPicker("Salas de Cine", labels, keys, "rooms", "", subt)
end sub

sub joinRoom(roomId as string, code as string)
    showBusy("Entrando a la sala…")
    runApi("joinRoom", { sid: m.radarSid, roomId: roomId, code: code, name: m.deviceName })
end sub

sub onRoomLeft()
    if m.room = invalid then return
    t = CreateObject("roSGNode", "KrakenApiTask")
    t.action = "leaveRoom"
    t.payload = { sid: m.radarSid, roomId: asStr(m.room.id) }
    m.leaveTask = t
    t.control = "RUN"
    m.room = invalid
    m.radarTimer.duration = 4
    m.radarTimer.control = "start"
end sub

sub onRoomSyncOut(event as object)
    ev = event.getData()
    if m.room = invalid or ev = invalid then return
    t = CreateObject("roSGNode", "KrakenApiTask")
    t.action = "roomSync"
    t.payload = { sid: m.radarSid, roomId: asStr(m.room.id), act: asStr(ev.act), time: intVal(ev.time) }
    m.syncTask = t
    t.control = "RUN"
end sub

sub onPlayerNowPlaying(event as object)
    d = event.getData()
    m.videoNowPlaying = d
    if d <> invalid
        m.lastVideoState = d
        if intVal(d.mediaId) > 0 then m.playedIds[intVal(d.mediaId).ToStr().Trim()] = true
    end if
    sendRadarPing()
end sub

sub onMusicNowPlaying(event as object)
    m.musicNowPlaying = event.getData()
    sendRadarPing()
end sub

sub showBusy(msg as string, failed = false as boolean)
    m.busyView.failed = failed
    m.busyView.visible = true
    m.busyView.text = msg
    m.focusAnchor.setFocus(true)
end sub

sub hideBusy()
    m.busyView.visible = false
end sub

' ---------------------------------------------------------------- respuestas del servidor
sub onApiResponse(event as object)
    res = event.getData()
    if res = invalid then return
    act = asStr(res.action)
    if act = "radarPing"
        onRadarReply(res)
        return
    end if
    owner = m.apiTasks[act]
    if owner = invalid then return
    if not owner.isSameNode(event.getRoSGNode()) then return

    if act = "loadSession"
        sess = res.session
        if sess <> invalid
            if asStr(sess.server) <> "" then m.serverUrl = asStr(sess.server)
            m.authToken = asStr(sess.token)
        end if
        if m.authToken = ""
            showLogin()
        else
            loadCatalogFirstPage()
        end if
    else if act = "loadCatalogPage"
        if not boolVal(res.ok)
            c = intVal(res.code)
            if c = 401 or c = 403
                showLogin()
            else
                m.catalogFailed = true
                showBusy("No se pudo conectar con " + m.serverUrl + " (" + cleanText(res.error) + "). Pulsa OK para reintentar.", true)
            end if
            return
        end if
        hideBusy()
        if asStr(res.server) <> "" then m.serverUrl = asStr(res.server)
        if asStr(res.token) <> "" then m.authToken = asStr(res.token)
        m.allVideos = []
        m.seenVideoIds = {}
        addCatalogItems(res.items)
        m.genres = []
        if arrCount(res.genres) > 0 then m.genres = res.genres
        m.countries = []
        if arrCount(res.countries) > 0 then m.countries = res.countries
        m.catalogTotal = intVal(res.total)
        if m.allVideos.Count() > m.catalogTotal then m.catalogTotal = m.allVideos.Count()
        m.continueWatching = []
        if arrCount(res.continueWatching) > 0 then m.continueWatching = res.continueWatching
        m.watchlistKeys = {}
        if arrCount(res.watchlistKeys) > 0
            for each wk in res.watchlistKeys
                ws = trimPath(wk)
                if ws <> "" then m.watchlistKeys[ws] = true
            end for
        end if
        m.homeGroup.visible = true
        m.heroBtnIdx = 0
        renderSection()
        if m.activeNav = "home" and m.heroVideo <> invalid
            setFocusArea("hero")
        else
            focusContent()
        end if
        m.radarTimer.control = "start"
        sendRadarPing()
        runApi("loadCollections", { kidMode: m.quickKidMode })
        if res.next_offset <> invalid
            runApi("loadRemainingCatalog", { startOffset: intVal(res.next_offset), kidMode: m.quickKidMode })
        end if
        checkAutoLaunch()
    else if act = "loadCollections"
        if not boolVal(res.ok) then return
        m.collectionGroups = res.groups
        if m.activeNav = "home" then renderHomeRows()
    else if act = "openCollection"
        if m.pendingCollection = invalid or m.pendingCollection.id <> asStr(res.id) then return
        col = m.pendingCollection
        m.pendingCollection = invalid
        m.heroMeta.text = asStr(col.meta_line)
        if m.activeNav <> "home" or not m.homeGroup.visible then return
        if not boolVal(res.ok) or arrCount(res.items) = 0
            m.heroMeta.text = "No se pudo abrir. Inténtalo otra vez."
            return
        end if
        m.activeCollection = { title: asStr(col.title), items: res.items }
        openSection("collection")
    else if act = "loadRemainingCatalog"
        if not boolVal(res.ok) then return
        added = addCatalogItems(res.items)
        if intVal(res.total) > m.catalogTotal then m.catalogTotal = intVal(res.total)
        if m.searchView.visible
            m.searchView.catalogTotal = m.catalogTotal
            m.searchView.catalogItems = m.allVideos
        end if
        if m.activeNav = "home"
            renderHomeRows()
        else if not isAudioMode()
            appendNewFilteredItems(added)
        end if
    else if act = "loadMusic"
        m.musicLoadingMore = false
        first = (intVal(res.offset) = 0)
        if first then hideBusy()
        if not boolVal(res.ok) or res.data = invalid
            if first
                m.allTracks = []
                m.musicLoaded = false
                renderSection()
                m.emptyLbl.text = "No se pudo cargar la música: " + cleanText(res.error)
                m.emptyLbl.visible = true
                focusContent()
            end if
            return
        end if
        md = res.data
        m.nextMusicOffset = res.next_offset
        if first
            m.musicLoaded = true
            m.loadedMusicSection = m.requestedMusicSection
            m.loadedMusicGenre = m.activeMusicGenre
            m.allTracks = []
            if arrCount(md.items) > 0 then m.allTracks = md.items
            if arrCount(md.genres) > 0 then m.musicGenres = md.genres
            if arrCount(md.playlists) > 0 then m.musicPlaylists = md.playlists
            m.musicTotal = intVal(md.total)
            renderSection()
            focusContent()
            la = m.top.launchArgs
            if la <> invalid
                if asStr(la.testmusic) = "1" and not m.musicAutoPlayed
                    m.musicAutoPlayed = true
                    openMusicAt(0, false)
                end if
            end if
        else if arrCount(md.items) > 0
            for each tr in md.items
                m.allTracks.Push(tr)
            end for
            m.filteredTracks = m.allTracks
            appendMusicTrackNodes(md.items)
        else
            m.nextMusicOffset = invalid
        end if
    else if act = "loadPlaylist"
        hideBusy()
        if boolVal(res.ok) and res.data <> invalid
            m.filteredTracks = []
            if arrCount(res.data.items) > 0 then m.filteredTracks = res.data.items
            if cleanText(res.data.playlist_name) <> "" then m.activePlaylistName = cleanText(res.data.playlist_name)
            m.filterIdx = 0
            renderSection()
        else
            m.activePlaylistName = ""
            m.gridInfoLbl.text = "No se pudo abrir la playlist: " + cleanText(res.error)
        end if
        focusContent()
    else if act = "refreshContinueWatching"
        if not boolVal(res.ok) then return
        m.continueWatching = []
        if arrCount(res.items) > 0 then m.continueWatching = res.items
        cwById = {}
        for each ci in m.continueWatching
            cwById[asStr(ci.id)] = ci
        end for
        for each v in m.allVideos
            ci = cwById[asStr(v.id)]
            if ci <> invalid
                v.progress_seconds = intVal(ci.progress_seconds)
                v.duration_seconds = intVal(ci.duration_seconds)
                v.progress_pct = intVal(ci.progress_pct)
            else if m.playedIds.DoesExist(asStr(v.id))
                v.progress_seconds = 0
                v.progress_pct = 0
            end if
        end for
        if m.activeNav = "home"
            renderHomeRows()
        else if not isAudioMode() and m.catalogGrid.content <> invalid
            ' Solo cambia la barra de avance: la cuadrícula conserva la posición.
            for i = 0 to m.filteredVideos.Count() - 1
                node = m.catalogGrid.content.getChild(i)
                if node <> invalid then node.bookmarkposition = intVal(m.filteredVideos[i].progress_pct)
            end for
        end if
    else if act = "toggleWatchlist"
        if boolVal(res.ok) then applyWatchlistState(res.item_key, boolVal(res.in_watchlist))
    else if act = "savePin"
        loadCatalogFirstPage()
    else if act = "joinRoom"
        hideBusy()
        r = res.room
        if not boolVal(res.ok) or r = invalid
            openPicker("No se pudo entrar a la sala", ["Entendido"], ["close"], "notice", "", cleanText(res.error))
            return
        end if
        m.room = r
        m.radarTimer.duration = 2
    m.radarTimer.control = "start"
        startVideoPlayback({
            video: { id: intVal(r.mediaId), title: asStr(r.title), path: asStr(r.path), kind: "movie" },
            startSeconds: intVal(r.time),
            audioIdx: intVal(r.audio),
            quality: asStr(r.quality),
            room: r
        }, "home")
    else if act = "logout"
        m.musicLoaded = false
        showLogin()
    end if
end sub

function addCatalogItems(items as object) as object
    added = []
    if arrCount(items) = 0 then return added
    for each v in items
        k = videoDedupeKey(v)
        if k <> "" and not m.seenVideoIds.DoesExist(k)
            m.seenVideoIds[k] = true
            m.allVideos.Push(v)
            added.Push(v)
        end if
    end for
    return added
end function

sub loadCatalogFirstPage()
    cancelApi("loadRemainingCatalog")
    m.catalogFailed = false
    showBusy("Cargando tu biblioteca Kraken…")
    m.collectionGroups = []
    m.activeCollection = invalid
    if m.activeNav = "collection" then m.activeNav = "home"
    runApi("loadCatalogPage", { offset: 0, kidMode: m.quickKidMode })
end sub

sub loadMusicCatalog()
    m.nextMusicOffset = invalid
    m.musicLoadingMore = true
    m.requestedMusicSection = "music"
    if m.activeNav = "ost" then m.requestedMusicSection = "nerd"
    showBusy("Cargando tu música…")
    runApi("loadMusic", { offset: 0, genre: m.activeMusicGenre, section: m.requestedMusicSection })
end sub

' ---------------------------------------------------------------- información del título enfocado
sub onHeroSpotTick()
    v = m.pendingHero
    if v = invalid or not m.homeGroup.visible then return
    if m.activeNav = "home"
        updateHeroWithVideo(v)
    else if isAudioMode()
        m.gridInfoLbl.text = asStr(v.info)
        setHeroBackdropCrossfade(asStr(v.art))
    else
        m.gridInfoLbl.text = cleanText(v.title) + "  ·  " + metaLineFor(v)
        setHeroBackdropCrossfade(backdropFor(v))
    end if
end sub

sub queueHero(v as object)
    m.pendingHero = v
    m.heroSpotTimer.control = "stop"
    m.heroSpotTimer.control = "start"
end sub

function backdropFor(v as object) as string
    if asStr(v.backdrop_url) <> "" then return asStr(v.backdrop_url)
    return asStr(v.poster_url)
end function

sub updateHeroWithVideo(v as object)
    m.heroVideo = v
    if v = invalid
        m.heroTitle.text = "Tu biblioteca está vacía"
        m.heroMeta.text = ""
        m.heroOverview.text = "Añade películas o series a tu servidor y aparecerán aquí."
        setHeroBackdropCrossfade("")
    else
        m.heroTitle.text = cleanText(v.title)
        m.heroMeta.text = metaLineFor(v)
        m.heroOverview.text = cleanText(v.overview)
        if asStr(v.kind) = "collection"
            m.heroMeta.text = asStr(v.meta_line)
            m.heroPlayLbl.text = "Ver títulos"
        else if LCase(asStr(v.kind)) = "series"
            m.heroPlayLbl.text = "Ver episodios"
        else if intVal(v.progress_seconds) > 0
            m.heroPlayLbl.text = "Reanudar"
        else
            m.heroPlayLbl.text = "Reproducir"
        end if
        setHeroBackdropCrossfade(backdropFor(v))
    end if
    updateHeroButtons()
end sub

sub styleHeroButton(bg as object, lbl as object, icon as object, focused as boolean, primary as boolean)
    ink = (focused or primary)
    ' Blanco siempre significa foco; el botón principal en reposo es verde.
    if focused
        bg.blendColor = "0xFFFFFFFF"
    else if primary
        bg.blendColor = "0x34D399FF"
    else
        bg.blendColor = "0x334155CC"
    end if
    col = "0xFFFFFFFF"
    if ink then col = "0x05070BFF"
    lbl.color = col
    if icon <> invalid then icon.blendColor = col
end sub

sub updateHeroButtons()
    f = -1
    if m.focusArea = "hero" then f = m.heroBtnIdx
    styleHeroButton(m.heroPlayBg, m.heroPlayLbl, m.heroPlayIcon, (f = 0), true)
    styleHeroButton(m.heroInfoBg, m.heroInfoLbl, m.heroInfoIcon, (f = 1), false)
    styleHeroButton(m.heroWlBg, m.heroWlLbl, invalid, (f = 2), false)
    styleHeroButton(m.heroRandBg, m.heroRandLbl, invalid, (f = 3), false)
    if m.heroVideo <> invalid and isVideoInWatchlist(m.heroVideo)
        m.heroWlLbl.text = "En Por ver"
        if f <> 2 then m.heroWlLbl.color = "0x34D399FF"
    else
        m.heroWlLbl.text = "Por ver"
    end if
end sub

sub activateHeroButton()
    v = m.heroVideo
    if v = invalid then return
    if asStr(v.kind) = "collection" and m.heroBtnIdx < 3
        openCollection(v)
        return
    end if
    if m.heroBtnIdx = 0
        if LCase(asStr(v.kind)) = "series"
            openItem(v, "home")
        else
            startVideoPlayback({ video: v, startSeconds: intVal(v.progress_seconds) }, "home")
        end if
    else if m.heroBtnIdx = 1
        openItem(v, "home")
    else if m.heroBtnIdx = 2
        runApi("toggleWatchlist", { itemKey: watchlistKeyFor(v), mediaPath: trimPath(v.path) })
    else if m.allVideos.Count() > 0
        openItem(m.allVideos[Int(Rnd(0) * m.allVideos.Count())], "home")
    end if
end sub

sub applyWatchlistState(rawKey as dynamic, inList as boolean)
    k = trimPath(rawKey)
    if k = "" then return
    if inList
        m.watchlistKeys[k] = true
    else
        m.watchlistKeys.Delete(k)
    end if
    if m.activeNav = "home"
        renderHomeRows()
    else if m.activeNav = "watchlist"
        renderCatalogGrid()
        if m.homeGroup.visible then restoreHomeFocus()
    end if
    updateHeroButtons()
end sub

sub onWatchlistChanged(event as object)
    ev = event.getData()
    if ev <> invalid then applyWatchlistState(ev.item_key, boolVal(ev.in_watchlist))
end sub

' ---------------------------------------------------------------- filas de Inicio
sub renderHomeRows()
    ' Al reconstruir se conserva el título enfocado, aunque su fila se haya movido.
    keepRow = ""
    keepItem = ""
    cell = m.homeRows.rowItemFocused
    if arrCount(cell) = 2 and m.homeRowData.Count() > 0
        if cell[0] >= 0 and cell[0] < m.homeRowData.Count()
            old = m.homeRowData[cell[0]]
            keepRow = old.id
            if cell[1] >= 0 and cell[1] < old.items.Count() then keepItem = videoDedupeKey(old.items[cell[1]])
        end if
    end if

    movies = []
    shows = []
    wl = []
    rated = []
    counts = {}
    for each v in m.allVideos
        if asStr(v.kind) = "series" then shows.Push(v) else movies.Push(v)
        if isVideoInWatchlist(v) then wl.Push(v)
        if numVal(v.vote_average) > 0 then rated.Push(v)
        if arrCount(v.genres) > 0
            for each g in v.genres
                gn = cleanText(g)
                if gn <> ""
                    if counts[gn] = invalid then counts[gn] = { name: gn, n: 0 }
                    counts[gn].n = counts[gn].n + 1
                end if
            end for
        end if
    end for
    rated.SortBy("vote_average", "r")
    movies.SortBy("id", "r")
    shows.SortBy("id", "r")

    rows = []
    pushHomeRow(rows, "continue", "Seguir viendo", m.continueWatching)
    pushHomeRow(rows, "watchlist", "Por ver", wl)
    pushHomeRow(rows, "movies", "Películas recientes", movies)
    pushHomeRow(rows, "series", "Series recientes", shows)
    if arrCount(m.collectionGroups) > 0
        for each grp in m.collectionGroups
            pushHomeRow(rows, grp.id, grp.title, grp.items)
        end for
    end if
    pushHomeRow(rows, "top", "Mejor calificadas", rated)
    ranked = []
    for each gn in counts
        ranked.Push(counts[gn])
    end for
    ranked.SortBy("n", "r")
    for i = 0 to ranked.Count() - 1
        if i >= 5 then exit for
        picks = []
        for each v in rated
            if picks.Count() >= 20 then exit for
            if arrCount(v.genres) > 0
                for each g in v.genres
                    if cleanText(g) = ranked[i].name
                        picks.Push(v)
                        exit for
                    end if
                end for
            end if
        end for
        pushHomeRow(rows, "g:" + ranked[i].name, ranked[i].name, picks)
    end for

    root = CreateObject("roSGNode", "ContentNode")
    newR = -1
    newC = 0
    sizes = []
    heights = []
    for r = 0 to rows.Count() - 1
        rowNode = root.createChild("ContentNode")
        rowNode.title = rows[r].title
        shape = "row"
        if Left(rows[r].id, 4) = "col:" then shape = "wide"
        if shape = "wide"
            sizes.Push([338, 254])
            heights.Push(254)
        else
            sizes.Push([246, 412])
            heights.Push(412)
        end if
        for c = 0 to rows[r].items.Count() - 1
            v = rows[r].items[c]
            node = rowNode.createChild("ContentNode")
            populatePosterNode(node, v)
            node.description = shape
            if rows[r].id = keepRow
                newR = r
                if videoDedupeKey(v) = keepItem then newC = c
            end if
        end for
    end for
    m.homeRowData = rows
    if sizes.Count() > 0
        m.homeRows.rowItemSize = sizes
        m.homeRows.rowHeights = heights
    end if
    m.homeRows.content = root
    if newR >= 0 then m.homeRows.jumpToRowItem = [newR, newC]

    if rows.Count() = 0
        updateHeroWithVideo(invalid)
        if m.focusArea <> "nav" and m.homeGroup.visible then focusNav()
    else if m.heroVideo = invalid
        updateHeroWithVideo(rows[0].items[0])
    else
        updateHeroWithVideo(m.heroVideo)
    end if
end sub

sub pushHomeRow(rows as object, id as string, title as string, items as object)
    if arrCount(items) = 0 then return
    pick = []
    for each v in items
        if pick.Count() >= 20 then exit for
        pick.Push(v)
    end for
    rows.Push({ id: id, title: title, items: pick })
end sub

function homeRowItem(cell as object) as object
    if arrCount(cell) <> 2 then return invalid
    if cell[0] < 0 or cell[0] >= m.homeRowData.Count() then return invalid
    items = m.homeRowData[cell[0]].items
    if cell[1] < 0 or cell[1] >= items.Count() then return invalid
    return items[cell[1]]
end function

sub onHomeRowFocused(event as object)
    if m.focusArea <> "grid" or m.activeNav <> "home" then return
    v = homeRowItem(event.getData())
    if v <> invalid then queueHero(v)
end sub

sub onHomeRowSelected(event as object)
    cell = event.getData()
    v = homeRowItem(cell)
    if v = invalid then return
    if asStr(v.kind) = "collection"
        openCollection(v)
    else if m.homeRowData[cell[0]].id = "continue"
        startVideoPlayback({ video: v, startSeconds: intVal(v.progress_seconds) }, "home")
    else
        openItem(v, "home")
    end if
end sub

sub openCollection(col as object)
    if col = invalid then return
    m.pendingCollection = col
    if m.heroVideo = invalid or asStr(m.heroVideo.id) <> asStr(col.id) then updateHeroWithVideo(col)
    m.heroMeta.text = "Abriendo…"
    runApi("openCollection", { id: asStr(col.id), kidMode: m.quickKidMode })
end sub

' Los títulos en el orden del servidor, con el avance que ya conoce la app.
function collectionVideos() as object
    out = []
    if m.activeCollection = invalid then return out
    known = {}
    for each v in m.allVideos
        known[videoDedupeKey(v)] = v
    end for
    for each v in m.activeCollection.items
        k = videoDedupeKey(v)
        if known.DoesExist(k) then out.Push(known[k]) else out.Push(v)
    end for
    return out
end function

' ---------------------------------------------------------------- cuadrículas
sub renderCatalogGrid()
    m.musicGrid.visible = false
    m.catalogGrid.visible = true
    list = []
    for each v in m.allVideos
        if itemMatchesFilters(v) then list.Push(v)
    end for
    if m.activeNav = "collection"
        m.filteredVideos = collectionVideos()
    else
        m.filteredVideos = sortVideosBy(list, m.activeSort)
    end if
    updateGridHeaderText()
    root = CreateObject("roSGNode", "ContentNode")
    for each v in m.filteredVideos
        populatePosterNode(root.createChild("ContentNode"), v)
    end for
    m.catalogGrid.content = root
    m.emptyLbl.visible = (m.filteredVideos.Count() = 0)
    if m.activeNav = "watchlist"
        m.emptyLbl.text = "Aún no guardaste nada. Usa Por ver en la ficha de un título."
    else
        m.emptyLbl.text = "Ningún título coincide con estos filtros. Elige Todos para verlos todos."
    end if
end sub

sub updateGridHeaderText()
    names = { watchlist: "Por ver", movies: "Películas", series: "Series" }
    t = asStr(names[m.activeNav])
    if m.activeNav = "collection" and m.activeCollection <> invalid then t = m.activeCollection.title
    if m.activeGenre <> "" then t = t + " · " + m.activeGenre
    if m.activeCountry <> "" then t = t + " · " + m.activeCountry
    m.gridTitleLbl.text = t + "  (" + m.filteredVideos.Count().ToStr().Trim() + ")"
end sub

sub appendNewFilteredItems(newItems as object)
    if arrCount(newItems) = 0 or m.activeNav = "collection" then return
    root = m.catalogGrid.content
    if root = invalid or m.activeSort <> "title"
        ' El nuevo orden mezclaría títulos: se rehace conservando el enfocado.
        renderGridKeepingFocus()
        return
    end if
    for each v in newItems
        if itemMatchesFilters(v)
            m.filteredVideos.Push(v)
            populatePosterNode(root.createChild("ContentNode"), v)
        end if
    end for
    m.emptyLbl.visible = (m.filteredVideos.Count() = 0)
    updateGridHeaderText()
end sub

sub renderGridKeepingFocus()
    idx = intVal(m.catalogGrid.itemFocused)
    keep = ""
    if idx >= 0 and idx < m.filteredVideos.Count() then keep = videoDedupeKey(m.filteredVideos[idx])
    renderCatalogGrid()
    for i = 0 to m.filteredVideos.Count() - 1
        if videoDedupeKey(m.filteredVideos[i]) = keep
            m.catalogGrid.jumpToItem = i
            exit for
        end if
    end for
end sub

sub onCatalogFocused(event as object)
    idx = intVal(event.getData())
    if m.focusArea <> "grid" or isAudioMode() then return
    if idx >= 0 and idx < m.filteredVideos.Count() then queueHero(m.filteredVideos[idx])
end sub

sub onCatalogSelected(event as object)
    idx = intVal(event.getData())
    if idx >= 0 and idx < m.filteredVideos.Count() then openItem(m.filteredVideos[idx], "home")
end sub

' ---------------------------------------------------------------- música
sub renderMusicView()
    m.catalogGrid.visible = false
    m.musicGrid.visible = true
    root = CreateObject("roSGNode", "ContentNode")
    if showingPlaylistList()
        m.gridTitleLbl.text = "Playlists  (" + m.musicPlaylists.Count().ToStr().Trim() + ")"
        for each pl in m.musicPlaylists
            node = root.createChild("ContentNode")
            node.title = cleanText(pl.name)
            node.shortdescriptionline1 = intVal(pl.track_count).ToStr().Trim() + " canciones"
            node.hdposterurl = musicCoverUrl(asStr(pl.cover), "")
        end for
        m.emptyLbl.visible = (m.musicPlaylists.Count() = 0)
        m.emptyLbl.text = "Todavía no tienes playlists."
        m.musicGrid.content = root
    else
        if m.activeNav <> "playlists" then m.filteredTracks = m.allTracks
        m.musicGrid.content = root
        appendMusicTrackNodes(m.filteredTracks)
        m.emptyLbl.visible = (m.filteredTracks.Count() = 0)
        m.emptyLbl.text = "No hay canciones aquí."
    end if
end sub

sub updateMusicHeader()
    if m.activeNav = "playlists"
        m.gridTitleLbl.text = m.activePlaylistName + "  (" + m.filteredTracks.Count().ToStr().Trim() + ")"
        return
    end if
    t = "Música"
    if m.activeNav = "ost" then t = "OST Nerd"
    if m.activeMusicGenre <> "" then t = t + " · " + m.activeMusicGenre
    m.gridTitleLbl.text = t + "  (" + m.musicTotal.ToStr().Trim() + " canciones)"
end sub

sub appendMusicTrackNodes(moreTracks as object)
    updateMusicHeader()
    root = m.musicGrid.content
    if root = invalid or arrCount(moreTracks) = 0 then return
    for each tr in moreTracks
        node = root.createChild("ContentNode")
        node.title = cleanText(tr.title)
        node.shortdescriptionline1 = cleanText(tr.artist)
        node.hdposterurl = musicCoverUrl(asStr(tr.cover), asStr(tr.path))
    end for
end sub

sub onMusicFocused(event as object)
    idx = intVal(event.getData())
    if not isAudioMode() or idx < 0 then return
    if m.focusArea = "grid" and showingPlaylistList()
        if idx < m.musicPlaylists.Count()
            pl = m.musicPlaylists[idx]
            queueHero({ info: cleanText(pl.name), art: musicCoverUrl(asStr(pl.cover), "") })
        end if
    else if m.focusArea = "grid" and idx < m.filteredTracks.Count()
        tr = m.filteredTracks[idx]
        info = cleanText(tr.title) + "  ·  " + cleanText(tr.artist)
        if cleanText(tr.album) <> "" then info = info + "  ·  " + cleanText(tr.album)
        queueHero({ info: info, art: musicCoverUrl(asStr(tr.cover), asStr(tr.path)) })
    end if
    if m.musicLoadingMore or m.nextMusicOffset = invalid or m.activeNav = "playlists" then return
    if idx >= m.filteredTracks.Count() - 18
        m.musicLoadingMore = true
        runApi("loadMusic", { offset: intVal(m.nextMusicOffset), genre: m.activeMusicGenre, section: m.loadedMusicSection })
    end if
end sub

sub onMusicSelected(event as object)
    idx = intVal(event.getData())
    if showingPlaylistList()
        if idx < 0 or idx >= m.musicPlaylists.Count() then return
        pl = m.musicPlaylists[idx]
        m.playlistIdx = idx
        m.activePlaylistName = cleanText(pl.name)
        showBusy("Abriendo " + m.activePlaylistName + "…")
        runApi("loadPlaylist", { playlistId: asStr(pl.id) })
    else if idx >= 0 and idx < m.filteredTracks.Count()
        openMusicAt(idx, false)
    end if
end sub

sub closePlaylist()
    m.activePlaylistName = ""
    m.filteredTracks = []
    renderSection()
    if m.playlistIdx <> invalid then m.musicGrid.jumpToItem = m.playlistIdx
    focusContent()
end sub

sub openMusicAt(index as integer, shuffled = false as boolean)
    if m.filteredTracks.Count() = 0 then return
    queue = []
    for each t in m.filteredTracks
        queue.Push(t)
    end for
    if shuffled and queue.Count() > 1
        for i = queue.Count() - 1 to 1 step -1
            j = Int(Rnd(0) * (i + 1))
            tmp = queue[i]
            queue[i] = queue[j]
            queue[j] = tmp
        end for
        index = 0
    end if
    playMusicQueue(queue, index, "home")
end sub

sub playMusicQueue(queue as object, index as integer, from as string)
    m.musicFrom = from
    m.pickerModal.visible = false
    m.searchView.visible = false
    m.homeGroup.visible = false
    m.musicPlayerView.visible = true
    m.musicPlayerView.serverUrl = m.serverUrl
    m.musicPlayerView.token = m.authToken
    m.musicPlayerView.playQueue = { tracks: queue, index: index }
    m.musicPlayerView.callFunc("focusView")
end sub

sub onSearchMusicPicked(event as object)
    ev = event.getData()
    if ev <> invalid then playMusicQueue(ev.tracks, intVal(ev.index), "search")
end sub

sub onMusicPlayerClosed()
    m.musicPlayerView.visible = false
    m.musicNowPlaying = invalid
    if m.musicFrom = "search"
        showSearchAgain()
    else
        showHome()
    end if
    sendRadarPing()
end sub

' ---------------------------------------------------------------- filtros
sub buildFilterBar()
    chips = []
    if isAudioMode()
        if not showingPlaylistList()
            chips.Push({ k: "playall", l: "Reproducir todo", active: false })
            chips.Push({ k: "shuffle", l: "Aleatorio", active: false })
        end if
        if m.activeNav <> "playlists"
            chips.Push({ k: "all", l: "Todas", active: (m.activeMusicGenre = "") })
            addGenreChips(chips, m.musicGenres, m.activeMusicGenre)
        end if
    else if m.activeNav = "movies" or m.activeNav = "series"
        chips.Push({ k: "sort", l: "Ordenar", active: (m.activeSort <> "title") })
        cl = "País"
        if m.activeCountry <> "" then cl = m.activeCountry
        chips.Push({ k: "country", l: cl, active: (m.activeCountry <> "") })
        chips.Push({ k: "all", l: "Todos", active: (m.activeGenre = "" and m.activeCountry = "") })
        addGenreChips(chips, m.genres, m.activeGenre)
    end if
    m.filterChips = chips
    m.filterTrack.removeChildrenIndex(m.filterTrack.getChildCount(), 0)
    m.filterNodes = []
    for i = 0 to chips.Count() - 1
        chip = CreateObject("roSGNode", "ChipItem")
        chip.translation = [i * 180, 0]
        n = CreateObject("roSGNode", "ContentNode")
        n.title = chips[i].l
        if chips[i].active then n.shortdescriptionline1 = "active"
        chip.itemContent = n
        m.filterTrack.appendChild(chip)
        m.filterNodes.Push(chip)
    end for
    if m.filterIdx >= chips.Count() then m.filterIdx = 0
    m.filterClip.visible = (chips.Count() > 0)
    gy = 214
    if m.filterClip.visible then gy = 262
    m.catalogGrid.translation = [104, gy]
    m.musicGrid.translation = [104, gy]
    updateFilterBarVisuals()
end sub

sub addGenreChips(chips as object, names as object, current as string)
    for i = 0 to names.Count() - 1
        if i >= 14 then exit for
        g = cleanText(names[i])
        if g <> "" then chips.Push({ k: "genre:" + g, l: g, active: (current = g) })
    end for
end sub

sub activateFilterChip(idx as integer)
    if idx < 0 or idx >= m.filterChips.Count() then return
    k = m.filterChips[idx].k
    if k = "playall"
        openMusicAt(0, false)
    else if k = "shuffle"
        openMusicAt(0, true)
    else if k = "sort"
        openPicker("Ordenar", ["A-Z", "Recientes", "Mejor nota", "Año"], ["title", "recent", "rating", "year"], "sort", m.activeSort)
    else if k = "country"
        labels = ["Todos los países"]
        keys = [""]
        for each c in m.countries
            labels.Push(c)
            keys.Push(c)
        end for
        openPicker("País", labels, keys, "country", m.activeCountry)
    else
        g = ""
        if Left(k, 6) = "genre:" then g = Mid(k, 7)
        if isAudioMode()
            if m.activeMusicGenre = g then g = ""
            m.activeMusicGenre = g
            cancelApi("loadMusic")
            loadMusicCatalog()
        else
            if m.activeGenre = g then g = ""
            m.activeGenre = g
            if k = "all" then m.activeCountry = ""
            renderSection()
            setFocusArea("filter")
        end if
    end if
end sub

' ---------------------------------------------------------------- navegación entre pantallas
sub hideAllViews()
    m.pickerModal.visible = false
    m.movieDetailView.visible = false
    m.seriesDetailView.visible = false
    m.searchView.visible = false
    m.synapseView.visible = false
    m.homeGroup.visible = false
end sub

sub showHome()
    hideAllViews()
    m.homeGroup.visible = true
    uri = m.lastHeroBackdropUri
    m.lastHeroBackdropUri = ""
    setHeroBackdropCrossfade(uri)
    restoreHomeFocus()
end sub

sub showSearchAgain()
    hideAllViews()
    m.searchView.visible = true
    m.searchView.callFunc("focusView")
end sub

sub openItem(v as object, from as string)
    if v = invalid then return
    hideAllViews()
    m.detailFrom = from
    view = m.movieDetailView
    if asStr(v.kind) = "series" then view = m.seriesDetailView
    view.visible = true
    view.serverUrl = m.serverUrl
    view.inWatchlist = isVideoInWatchlist(v)
    if asStr(v.kind) = "series"
        view.seriesData = v
    else
        view.kidMode = m.quickKidMode
        view.videoData = v
    end if
    view.callFunc("focusView")
end sub

sub onSearchPicked(event as object)
    openItem(event.getData(), "search")
end sub

sub onSynapsePicked(event as object)
    openItem(event.getData(), "home")
end sub

sub onOpenSeriesFromDetail(event as object)
    openItem(event.getData(), m.detailFrom)
end sub

sub onDetailClosed()
    m.movieDetailView.callFunc("clearTextures")
    m.seriesDetailView.callFunc("clearTextures")
    if m.detailFrom = "search"
        showSearchAgain()
    else
        showHome()
    end if
end sub

sub onMoviePlayRequest(event as object)
    startVideoPlayback(event.getData(), "movie")
end sub

sub onSeriesPlayRequest(event as object)
    startVideoPlayback(event.getData(), "series")
end sub

sub startVideoPlayback(req as object, from as string)
    if req = invalid then return
    m.playerFrom = from
    m.lastVideoState = invalid
    m.playedIds = {}
    hideAllViews()
    ' El fondo grande se suelta mientras hay video; las cuadrículas conservan su posición.
    m.heroBackdropA.uri = ""
    m.heroBackdropB.uri = ""
    m.playerView.visible = true
    m.playerView.playTarget = req
    m.playerView.callFunc("focusView")
end sub

sub onPlayerClosed()
    m.playerView.visible = false
    m.videoNowPlaying = invalid
    if m.playerFrom = "series"
        m.seriesDetailView.visible = true
        m.seriesDetailView.callFunc("refreshAfterPlayback")
        m.seriesDetailView.callFunc("focusView")
    else if m.playerFrom = "movie"
        m.movieDetailView.visible = true
        m.movieDetailView.callFunc("refreshAfterPlayback", m.lastVideoState)
        m.movieDetailView.callFunc("focusView")
    else
        showHome()
    end if
    runApi("refreshContinueWatching", { kidMode: m.quickKidMode })
    sendRadarPing()
end sub

function videoDedupeKey(v as object) as string
    if v = invalid then return ""
    knd = LCase(asStr(v.kind))
    if knd = "series"
        p = asStr(v.path).Replace("\", "/").Trim()
        while Right(p, 1) = "/"
            p = Left(p, Len(p) - 1)
        end while
        return "series:" + LCase(p)
    end if
    return "movie:" + asStr(v.id)
end function

sub setHeroBackdropCrossfade(uri as string)
    u = asStr(uri).Trim()
    if u = m.lastHeroBackdropUri then return
    m.lastHeroBackdropUri = u
    if u = ""
        m.pendingHeroSlot = -1
        m.heroBackdropA.uri = ""
        m.heroBackdropB.uri = ""
        m.heroBackdropA.opacity = 0.0
        m.heroBackdropB.opacity = 0.0
        return
    end if
    if m.activeHeroSlot = 0
        m.pendingHeroSlot = 1
        m.heroBackdropB.uri = u
        if m.heroBackdropB.loadStatus = "ready" then commitHeroBackdropSwap(1)
    else
        m.pendingHeroSlot = 0
        m.heroBackdropA.uri = u
        if m.heroBackdropA.loadStatus = "ready" then commitHeroBackdropSwap(0)
    end if
end sub

sub onHeroBackdropStatusA()
    if m.pendingHeroSlot = 0 and m.heroBackdropA.loadStatus = "ready"
        commitHeroBackdropSwap(0)
    end if
end sub

sub onHeroBackdropStatusB()
    if m.pendingHeroSlot = 1 and m.heroBackdropB.loadStatus = "ready"
        commitHeroBackdropSwap(1)
    end if
end sub

sub commitHeroBackdropSwap(slot as integer)
    m.pendingHeroSlot = -1
    m.activeHeroSlot = slot
    if slot = 0
        m.heroFadeInB.control = "stop"
        m.heroFadeInA.control = "start"
    else
        m.heroFadeInA.control = "stop"
        m.heroFadeInB.control = "start"
    end if
end sub

function isAudioMode() as boolean
    return (m.activeNav = "music" or m.activeNav = "ost" or m.activeNav = "playlists")
end function

function isVideoInWatchlist(v as object) as boolean
    if m.watchlistKeys = invalid or v = invalid then return false
    k = watchlistKeyFor(v)
    p = trimPath(v.path)
    if k <> "" and m.watchlistKeys.DoesExist(k) then return true
    if p <> "" and m.watchlistKeys.DoesExist(p) then return true
    return false
end function

function isAnyOverlayOpen() as boolean
    if m.loginView.visible then return true
    if m.movieDetailView.visible then return true
    if m.seriesDetailView.visible then return true
    if m.searchView.visible then return true
    if m.synapseView.visible then return true
    if m.playerView.visible then return true
    if m.musicPlayerView.visible then return true
    return false
end function

sub showLogin()
    m.radarTimer.control = "stop"
    m.pickerModal.visible = false
    m.busyView.visible = false
    m.homeGroup.visible = false
    m.loginView.serverUrl = m.serverUrl
    m.loginView.visible = true
    m.loginView.callFunc("startPairing")
end sub

sub onLoggedIn(event as object)
    sess = event.getData()
    if sess <> invalid
        srv = asStr(sess.server)
        tok = asStr(sess.token)
        if srv <> "" then m.serverUrl = srv
        if tok <> "" then m.authToken = tok
    end if
    m.loginView.callFunc("stopPairing")
    m.loginView.visible = false
    loadCatalogFirstPage()
end sub

function itemMatchesFilters(v as object) as boolean
    knd = asStr(v.kind)
    if m.activeNav = "watchlist" and not isVideoInWatchlist(v) then return false
    if m.activeNav = "movies" and knd = "series" then return false
    if m.activeNav = "series" and knd <> "series" then return false
    if m.activeGenre <> ""
        hasG = false
        if arrCount(v.genres) > 0
            for each g in v.genres
                if LCase(asStr(g)) = LCase(m.activeGenre)
                    hasG = true
                    exit for
                end if
            end for
        end if
        if not hasG then return false
    end if
    if m.activeCountry <> ""
        if Instr(1, UCase(asStr(v.country)), m.activeCountry) = 0 then return false
    end if
    return true
end function

sub populatePosterNode(node as object, v as object)
    node.title = cleanText(v.title)
    pu = asStr(v.poster_url)
    if pu <> ""
        node.hdposterurl = pu
    else if asStr(v.poster) <> ""
        node.hdposterurl = buildSafeUrl(m.serverUrl, "/api/tv/poster/" + asStr(v.poster))
    else
        node.hdposterurl = "pkg:/images/poster_placeholder.png"
    end if
    node.shortdescriptionline1 = cleanText(v.badge_line)
    node.shortdescriptionline2 = cleanText(v.meta_line)
    pct = intVal(v.progress_pct)
    if pct > 0 then node.bookmarkposition = pct
end sub

function musicCoverUrl(covPath as string, trackPath = "" as string) as string
    tokQuery = ""
    if m.authToken <> "" then tokQuery = "token=" + m.authToken.EncodeUriComponent()
    if covPath <> ""
        if Instr(1, covPath, "token=") > 0
            return buildSafeUrl(m.serverUrl, covPath)
        end if
        return buildSafeUrl(m.serverUrl, covPath, tokQuery)
    else if trackPath <> ""
        return buildSafeUrl(m.serverUrl, "/api/tv/music/cover/" + trackPath, tokQuery)
    end if
    return "pkg:/images/music_placeholder.png"
end function

sub updateFilterBarVisuals()
    inFilter = (m.focusArea = "filter")
    for i = 0 to m.filterNodes.Count() - 1
        if inFilter and i = m.filterIdx
            m.filterNodes[i].focusPercent = 1.0
        else
            m.filterNodes[i].focusPercent = 0.0
        end if
    end for

    if m.filterNodes.Count() = 0
        m.filterScrollX = 0
        m.filterTrack.translation = [0, 0]
        return
    end if

    totalW = (m.filterNodes.Count() * 180) - 12
    maxScroll = totalW - 1736
    if maxScroll < 0 then maxScroll = 0

    targetX = m.filterIdx * 180
    if targetX < m.filterScrollX
        m.filterScrollX = targetX
    else if targetX + 168 > m.filterScrollX + 1736
        m.filterScrollX = targetX + 168 - 1736
    end if
    if m.filterScrollX < 0 then m.filterScrollX = 0
    if m.filterScrollX > maxScroll then m.filterScrollX = maxScroll
    m.filterTrack.translation = [-m.filterScrollX, 0]
end sub

function sortVideosBy(src as object, mode as string) as object
    arr = []
    for each v in src
        arr.Push(v)
    end for
    if mode = "recent"
        arr.SortBy("id", "r")
    else if mode = "title"
        arr.SortBy("title", "i")
    else if mode = "year"
        arr.SortBy("year", "r")
    else if mode = "rating"
        arr.SortBy("vote_average", "r")
    end if
    return arr
end function

sub renderPickerRows()
    cnt = m.pickerLabels.Count()
    if cnt = 0
        for i = 0 to 7
            m.pickerRows[i].bg.visible = false
            m.pickerRows[i].lbl.visible = false
        end for
        return
    end if

    if m.pickerIdx < 0 then m.pickerIdx = 0
    if m.pickerIdx >= cnt then m.pickerIdx = cnt - 1
    if m.pickerIdx < m.pickerScroll then m.pickerScroll = m.pickerIdx
    if m.pickerIdx >= m.pickerScroll + 8 then m.pickerScroll = m.pickerIdx - 7
    if m.pickerScroll < 0 then m.pickerScroll = 0

    curVal = ""
    if m.pickerMode = "sort" then curVal = m.activeSort
    if m.pickerMode = "country" then curVal = m.activeCountry

    for i = 0 to 7
        itemIdx = m.pickerScroll + i
        row = m.pickerRows[i]
        if itemIdx < cnt
            isAct = false
            if m.pickerMode = "sort" or m.pickerMode = "country"
                isAct = (asStr(m.pickerKeys[itemIdx]) = curVal)
            end if
            mk = "   "
            if isAct then mk = "•  "
            row.bg.visible = true
            row.lbl.visible = true
            row.lbl.text = mk + cleanText(m.pickerLabels[itemIdx])
            if itemIdx = m.pickerIdx
                row.bg.blendColor = "0xFFFFFFFF"
                row.lbl.color = "0x05070BFF"
            else if isAct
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

sub openPicker(title as string, labels as object, keys as object, mode as string, activeVal = "" as string, subtitle = "" as string)
    m.pickerTitleLbl.text = title
    if subtitle <> ""
        m.pickerSubLbl.text = subtitle
    else
        m.pickerSubLbl.text = "OK para elegir, Atrás para cerrar"
    end if
    m.pickerMode = mode
    m.pickerLabels = labels
    m.pickerKeys = keys
    m.pickerIdx = 0
    for i = 0 to keys.Count() - 1
        if asStr(keys[i]) = activeVal
            m.pickerIdx = i
            exit for
        end if
    end for
    m.pickerScroll = 0
    m.pickerModal.visible = true
    m.focusAnchor.setFocus(true)
    renderPickerRows()
end sub

sub checkAutoLaunch()
    if m.autoLaunchHandled then return
    la = m.top.launchArgs
    if la = invalid then return
    tp = asStr(la.testplay)
    tm = asStr(la.testmusic)
    ts = asStr(la.testsearch)
    if tp <> ""
        m.autoLaunchHandled = true
        targetVid = invalid
        if LCase(tp) = "first"
            for each v in m.allVideos
                if asStr(v.kind) <> "series"
                    targetVid = v
                    exit for
                end if
            end for
        else if LCase(tp) = "direct"
            for each v in m.allVideos
                if asStr(v.kind) <> "series"
                    if LCase(Right(asStr(v.path), 4)) = ".mp4"
                        targetVid = v
                        exit for
                    end if
                end if
            end for
        else
            wantId = intVal(tp)
            for each v in m.allVideos
                if intVal(v.id) = wantId
                    targetVid = v
                    exit for
                end if
            end for
            if targetVid = invalid and wantId > 0
                targetVid = { id: wantId, title: "Test Play " + tp, kind: "movie" }
            end if
        end if
        if targetVid <> invalid
            startSec = intVal(la.start)
            print "[KrakenAuto] Launching testplay id="; intVal(targetVid.id); " title="; asStr(targetVid.title); " start="; startSec
            startVideoPlayback({ video: targetVid, startSeconds: startSec, autoTestSub: (asStr(la.testsub) = "1") }, "home")
        end if
    else if tm = "1"
        m.autoLaunchHandled = true
        print "[KrakenAuto] Launching testmusic=1"
        openSection("music")
    else if ts <> ""
        m.autoLaunchHandled = true
        print "[KrakenAuto] Launching testsearch="; ts
        m.homeGroup.visible = false
        m.searchView.serverUrl = m.serverUrl
        m.searchView.catalogTotal = m.catalogTotal
        m.searchView.catalogItems = m.allVideos
        m.searchView.visible = true
        m.searchView.callFunc("runTestQuery", ts)
    end if
end sub

sub closePickerModal()
    m.pickerModal.visible = false
    restoreHomeFocus()
end sub

sub confirmPickerSelection()
    m.pickerModal.visible = false
    if m.pickerIdx < 0 or m.pickerIdx >= m.pickerKeys.Count() then return
    val = asStr(m.pickerKeys[m.pickerIdx])
    if m.pickerMode = "sort" or m.pickerMode = "country"
        if m.pickerMode = "sort" then m.activeSort = val else m.activeCountry = val
        renderSection()
    else if m.pickerMode = "account" and val = "logout"
        runApi("logout", {})
        return
    else if m.pickerMode = "rooms"
        if val = "code"
            openTextDialog("room", "Código de la sala (6 caracteres)", "Entrar", false)
        else
            joinRoom(val, "")
        end if
        return
    end if
    restoreHomeFocus()
end sub

sub openTextDialog(mode as string, title as string, okLabel as string, secret as boolean)
    m.dialogText = invalid
    m.dialogMode = mode
    dlg = CreateObject("roSGNode", "StandardKeyboardDialog")
    dlg.title = title
    dlg.text = ""
    dlg.textEditBox.secureMode = secret
    dlg.buttons = [okLabel, "Cancelar"]
    dlg.observeField("buttonSelected", "onTextDialogButton")
    dlg.observeField("wasClosed", "onTextDialogClosed")
    m.textDialog = dlg
    m.top.dialog = dlg
end sub

sub onTextDialogButton(event as object)
    if m.textDialog = invalid then return
    if intVal(event.getData()) = 0 then m.dialogText = asStr(m.textDialog.text).Trim()
    m.textDialog.close = true
end sub

sub onTextDialogClosed()
    m.textDialog = invalid
    txt = m.dialogText
    m.dialogText = invalid
    if txt = invalid or (m.dialogMode = "room" and txt = "")
        restoreHomeFocus()
    else if m.dialogMode = "pin"
        runApi("savePin", { pin: txt })
    else
        joinRoom("", UCase(txt))
    end if
end sub

sub openAccountDialog()
    subInfo = m.serverUrl + "  •  " + m.allVideos.Count().ToStr().Trim() + " videos"
    openPicker("Cuenta · " + m.deviceName, ["Seguir en Kraken TV", "Cerrar sesión o cambiar de servidor"], ["close", "logout"], "account", "close", subInfo)
end sub

function onKeyEvent(key as string, press as boolean) as boolean
    if not press then return false
    if isAnyOverlayOpen() then return false

    if m.busyView.visible
        if key = "back" then return false
        if key = "OK" and m.catalogFailed then loadCatalogFirstPage()
        return true
    end if

    if m.pickerModal.visible
        if key = "up"
            if m.pickerIdx > 0 then m.pickerIdx = m.pickerIdx - 1
            renderPickerRows()
        else if key = "down"
            if m.pickerIdx < m.pickerLabels.Count() - 1 then m.pickerIdx = m.pickerIdx + 1
            renderPickerRows()
        else if key = "OK"
            confirmPickerSelection()
        else if key = "back"
            closePickerModal()
        end if
        return true
    end if

    if not m.homeGroup.visible then return false

    if key = "back" and m.focusArea <> "nav"
        if m.activeNav = "playlists" and m.activePlaylistName <> ""
            closePlaylist()
        else if m.activeNav = "collection"
            ' Inicio conserva la fila: se vuelve a la misma tarjeta.
            openSection("home")
        else
            focusNav()
        end if
        return true
    end if

    if m.focusArea = "nav"
        if key = "left"
            if m.navIdx > 0 then m.navIdx = m.navIdx - 1
            updateNav()
        else if key = "right"
            if m.navIdx < m.navItems.Count() - 1 then m.navIdx = m.navIdx + 1
            updateNav()
        else if key = "down"
            if m.activeNav = "home" and m.heroVideo <> invalid
                setFocusArea("hero")
            else if m.filterClip.visible and m.activeNav <> "home"
                setFocusArea("filter")
            else if contentCount() > 0
                setFocusArea("grid")
            end if
        else if key = "OK"
            activateNav(m.navItems[m.navIdx].k)
        else if key = "back"
            ' Desde Inicio, Atrás sale de la app; desde otra sección vuelve a Inicio.
            if m.activeNav = "home" then return false
            openSection("home")
            focusNav()
        end if
        return true
    else if m.focusArea = "filter"
        if key = "left"
            if m.filterIdx > 0 then m.filterIdx = m.filterIdx - 1
            updateFilterBarVisuals()
        else if key = "right"
            if m.filterIdx < m.filterChips.Count() - 1 then m.filterIdx = m.filterIdx + 1
            updateFilterBarVisuals()
        else if key = "up"
            focusNav()
        else if key = "down"
            if contentCount() > 0 then setFocusArea("grid")
        else if key = "OK"
            activateFilterChip(m.filterIdx)
        end if
        return true
    else if m.focusArea = "hero"
        if key = "left"
            if m.heroBtnIdx > 0 then m.heroBtnIdx = m.heroBtnIdx - 1
            updateHeroButtons()
        else if key = "right"
            if m.heroBtnIdx < 3 then m.heroBtnIdx = m.heroBtnIdx + 1
            updateHeroButtons()
        else if key = "up"
            focusNav()
        else if key = "down"
            if contentCount() > 0
                setFocusArea("grid")
                v = homeRowItem(m.homeRows.rowItemFocused)
                if v <> invalid then queueHero(v)
            end if
        else if key = "OK"
            activateHeroButton()
        end if
        return true
    end if

    ' La cuadrícula ya consumió los movimientos internos: aquí solo llegan los bordes.
    if key = "up"
        if m.activeNav = "home"
            setFocusArea("hero")
        else if m.filterClip.visible
            setFocusArea("filter")
        else
            focusNav()
        end if
    else if key = "down" and m.activeNav <> "home"
        g = activeGrid()
        cnt = contentCount()
        cur = intVal(g.itemFocused)
        if Int(cur / 6) < Int((cnt - 1) / 6) then g.jumpToItem = cnt - 1
    else if key = "play" and m.activeNav = "home"
        v = homeRowItem(m.homeRows.rowItemFocused)
        if v <> invalid and asStr(v.kind) = "collection"
            openCollection(v)
            return true
        end if
        if v <> invalid and asStr(v.kind) <> "series" then startVideoPlayback({ video: v, startSeconds: intVal(v.progress_seconds) }, "home")
    end if
    return true
end function
