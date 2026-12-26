sub init()
    m.focusAnchor = m.top.findNode("focusAnchor")
    m.homeGroup = m.top.findNode("homeGroup")
    m.sidebarScrim = m.top.findNode("sidebarScrim")
    m.sidebarClip = m.top.findNode("sidebarClip")
    m.sidebarBorder = m.top.findNode("sidebarBorder")
    m.brandLbl = m.top.findNode("brandLbl")
    m.sidebarGrid = m.top.findNode("sidebarGrid")
    m.sidebarAnimTimer = m.top.findNode("sidebarAnimTimer")
    m.filterClip = m.top.findNode("filterClip")
    m.filterTrack = m.top.findNode("filterTrack")
    m.heroBackdropA = m.top.findNode("heroBackdropA")
    m.heroBackdropB = m.top.findNode("heroBackdropB")
    m.heroFadeInA = m.top.findNode("heroFadeInA")
    m.heroFadeInB = m.top.findNode("heroFadeInB")
    m.heroEyebrowBar = m.top.findNode("heroEyebrowBar")
    m.heroEyebrow = m.top.findNode("heroEyebrow")
    m.heroTitle = m.top.findNode("heroTitle")
    m.heroExtraLbl = m.top.findNode("heroExtraLbl")
    m.heroMeta = m.top.findNode("heroMeta")
    m.heroOverview = m.top.findNode("heroOverview")
    m.heroPlayBg = m.top.findNode("heroPlayBg")
    m.heroPlayIcon = m.top.findNode("heroPlayIcon")
    m.heroPlayLbl = m.top.findNode("heroPlayLbl")
    m.heroInfoBg = m.top.findNode("heroInfoBg")
    m.heroInfoIcon = m.top.findNode("heroInfoIcon")
    m.heroInfoLbl = m.top.findNode("heroInfoLbl")
    m.heroWlBg = m.top.findNode("heroWlBg")
    m.heroWlLbl = m.top.findNode("heroWlLbl")
    m.heroRandBg = m.top.findNode("heroRandBg")
    m.heroRandLbl = m.top.findNode("heroRandLbl")
    m.gridTitleLbl = m.top.findNode("gridTitleLbl")
    m.catalogGrid = m.top.findNode("catalogGrid")
    m.musicGrid = m.top.findNode("musicGrid")

    m.loginView = m.top.findNode("loginView")
    m.movieDetailView = m.top.findNode("movieDetailView")
    m.seriesDetailView = m.top.findNode("seriesDetailView")
    m.searchView = m.top.findNode("searchView")
    m.synapseView = m.top.findNode("synapseView")
    m.playerView = m.top.findNode("playerView")
    m.musicPlayerView = m.top.findNode("musicPlayerView")
    m.busyBg = m.top.findNode("busyBg")
    m.busyLbl = m.top.findNode("busyLbl")
    m.radarTimer = m.top.findNode("radarTimer")
    m.heroSpotTimer = m.top.findNode("heroSpotTimer")
    m.heroPills = []
    for i = 0 to 2
        m.heroPills.Push({
            bg: m.top.findNode("heroPill" + i.ToStr().Trim() + "Bg"),
            lbl: m.top.findNode("heroPill" + i.ToStr().Trim() + "Lbl")
        })
    end for
    m.pendingHeroVideo = invalid
    m.activeHeroSlot = 0
    m.lastHeroBackdropUri = ""
    m.pendingHeroSlot = -1
    m.sidebarExpanded = false
    m.sidebarCurW = 84
    m.sidebarTargetW = 84
    m.sidebarAnimStep = 0

    m.pickerModal = m.top.findNode("pickerModal")
    m.pickerTitleLbl = m.top.findNode("pickerTitleLbl")
    m.pickerSubLbl = m.top.findNode("pickerSubLbl")
    m.pickerRows = []
    for i = 0 to 7
        m.pickerRows.Push({
            bg: m.top.findNode("pRow" + i.ToStr().Trim() + "Bg"),
            lbl: m.top.findNode("pRow" + i.ToStr().Trim() + "Lbl")
        })
    end for

    m.sidebarGrid.observeField("itemSelected", "onSidebarSelected")
    m.sidebarGrid.observeField("itemFocused", "onSidebarFocused")
    m.catalogGrid.observeField("itemSelected", "onCatalogSelected")
    m.catalogGrid.observeField("itemFocused", "onCatalogFocused")
    m.musicGrid.observeField("itemSelected", "onMusicSelected")
    m.musicGrid.observeField("itemFocused", "onMusicFocused")
    m.radarTimer.observeField("fire", "onRadarTick")
    m.heroSpotTimer.observeField("fire", "onHeroSpotTick")
    m.sidebarAnimTimer.observeField("fire", "onSidebarAnimTick")
    m.heroBackdropA.observeField("loadStatus", "onHeroBackdropStatusA")
    m.heroBackdropB.observeField("loadStatus", "onHeroBackdropStatusB")

    m.loginView.observeField("authenticated", "onLoggedIn")
    m.movieDetailView.observeField("playRequest", "onPlayRequest")
    m.movieDetailView.observeField("openSeries", "onOpenSeriesFromDetail")
    m.movieDetailView.observeField("watchlistChanged", "onMovieWatchlistChanged")
    m.movieDetailView.observeField("closeRequested", "onOverlayClosed")
    m.seriesDetailView.observeField("playRequest", "onPlayRequest")
    m.seriesDetailView.observeField("watchlistChanged", "onMovieWatchlistChanged")
    m.seriesDetailView.observeField("closeRequested", "onOverlayClosed")
    m.searchView.observeField("itemPicked", "onItemPicked")
    m.searchView.observeField("closeRequested", "onOverlayClosed")
    m.synapseView.observeField("itemPicked", "onItemPicked")
    m.synapseView.observeField("closeRequested", "onOverlayClosed")
    m.playerView.observeField("closeRequested", "onPlayerClosed")
    m.playerView.observeField("nowPlaying", "onPlayerNowPlaying")
    m.musicPlayerView.observeField("closeRequested", "onMusicPlayerClosed")
    m.musicPlayerView.observeField("nowPlaying", "onMusicNowPlaying")

    m.serverUrl = "http://192.168.68.61:7777"
    m.authToken = ""
    m.apiTasks = {}
    m.autoLaunchHandled = false
    m.musicAutoPlayed = false
    m.dialogHandled = false
    m.radarLogged = false
    m.videoNowPlaying = invalid
    m.musicNowPlaying = invalid
    m.lastPlayedMediaId = 0

    dt = CreateObject("roDateTime")
    m.radarSid = "roku_" + dt.AsSeconds().ToStr().Trim() + "_" + Int(Rnd(0) * 899999 + 100000).ToStr().Trim()
    di = CreateObject("roDeviceInfo")
    mdl = ""
    if di <> invalid then mdl = cleanText(di.GetModelDisplayName())
    if mdl <> ""
        m.deviceName = "Roku TV · " + mdl
    else
        m.deviceName = "Roku TV"
    end if

    m.allVideos = []
    m.seenVideoIds = {}
    m.catalogTotal = 0
    m.nextCatalogOffset = invalid
    m.catalogLoadingMore = false
    m.remainingLoaded = false
    m.continueWatching = []
    m.genres = []
    m.countries = []
    m.filteredVideos = []
    m.heroVideo = invalid

    m.musicLoaded = false
    m.allTracks = []
    m.musicGenres = []
    m.musicPlaylists = []
    m.musicTotal = 0
    m.nextMusicOffset = invalid
    m.musicLoadingMore = false
    m.activeMusicGenre = ""
    m.activePlaylistName = ""
    m.filteredTracks = []

    m.activeNav = "home"
    m.quickKidMode = false
    m.watchlistKeys = {}
    m.activeMusicSection = "music"
    m.activeGenre = ""
    m.activeCountry = ""
    m.activeSort = "default"
    m.filterChips = []
    m.filterNodes = []
    m.filterIdx = 0
    m.filterScrollX = 0
    m.focusArea = "grid"
    m.lastContentArea = "grid"
    m.lastGridCol = 0
    m.heroBtnIdx = 0
    m.pickerMode = ""
    m.pickerLabels = []
    m.pickerKeys = []
    m.pickerIdx = 0
    m.pickerScroll = 0
    m.pinDialog = invalid
    m.pendingPinValue = invalid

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

sub setSidebarExpanded(expanded as boolean)
    if m.sidebarExpanded = expanded and m.sidebarCurW = m.sidebarTargetW
        return
    end if
    m.sidebarExpanded = expanded
    if expanded
        m.sidebarTargetW = 304
        m.sidebarScrim.visible = true
    else
        m.sidebarTargetW = 84
        m.sidebarScrim.visible = false
    end if

    root = m.sidebarGrid.content
    if root <> invalid
        expVal = ""
        if expanded then expVal = "expanded"
        cnt = root.getChildCount()
        for i = 0 to cnt - 1
            ch = root.getChild(i)
            if ch <> invalid then ch.description = expVal
        end for
    end if

    m.sidebarAnimStep = 0
    m.sidebarAnimTimer.control = "start"
end sub

sub onSidebarAnimTick()
    m.sidebarAnimStep = m.sidebarAnimStep + 1
    totalSteps = 6
    t = m.sidebarAnimStep / totalSteps
    if t > 1.0 then t = 1.0
    eased = 1.0 - ((1.0 - t) * (1.0 - t) * (1.0 - t))
    startW = 304
    if m.sidebarExpanded then startW = 84
    w = Int(startW + (m.sidebarTargetW - startW) * eased)
    m.sidebarCurW = w
    m.sidebarClip.clippingRect = [0, 0, w, 1080]
    m.sidebarBorder.translation = [w - 1, 0]
    if m.sidebarExpanded
        m.brandLbl.opacity = eased
    else
        m.brandLbl.opacity = 1.0 - eased
    end if
    if m.sidebarAnimStep >= totalSteps
        m.sidebarAnimTimer.control = "stop"
        m.sidebarCurW = m.sidebarTargetW
        m.sidebarClip.clippingRect = [0, 0, m.sidebarTargetW, 1080]
        m.sidebarBorder.translation = [m.sidebarTargetW - 1, 0]
        if m.sidebarExpanded
            m.brandLbl.opacity = 1.0
        else
            m.brandLbl.opacity = 0.0
        end if
    end if
end sub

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

function watchlistKeyFor(v as object) as string
    if v = invalid then return ""
    p = asStr(v.path).Replace("\", "/").Trim()
    while Right(p, 1) = "/"
        p = Left(p, Len(p) - 1)
    end while
    if LCase(asStr(v.kind)) = "series"
        parts = p.Split("/")
        cleanP = []
        for each seg in parts
            if seg <> "" then cleanP.Push(seg)
        end for
        if cleanP.Count() >= 3
            return cleanP[0] + "/" + cleanP[1] + "/" + cleanP[2]
        end if
    end if
    return p
end function

function isVideoInWatchlist(v as object) as boolean
    if m.watchlistKeys = invalid or v = invalid then return false
    k = watchlistKeyFor(v)
    p = asStr(v.path).Replace("\", "/").Trim()
    while Right(p, 1) = "/"
        p = Left(p, Len(p) - 1)
    end while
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

sub sendRadarPing()
    if m.authToken = "" then return
    isPl = false
    sng = ""
    art = ""
    pth = ""
    tSec = 0
    dSec = 0
    mType = "browse"
    libMode = "video"
    if isAudioMode() then libMode = "music"

    if m.playerView.visible and m.videoNowPlaying <> invalid
        np = m.videoNowPlaying
        isPl = boolVal(np.isPlaying)
        sng = asStr(np.title)
        art = asStr(np.artist)
        pth = asStr(np.path)
        tSec = intVal(np.pos)
        dSec = intVal(np.dur)
        mType = "video"
        libMode = "video"
    else if m.musicPlayerView.visible and m.musicNowPlaying <> invalid
        np = m.musicNowPlaying
        isPl = boolVal(np.isPlaying)
        sng = asStr(np.title)
        art = asStr(np.artist)
        pth = asStr(np.path)
        tSec = intVal(np.pos)
        dSec = intVal(np.dur)
        mType = "audio"
        libMode = "music"
    end if

    runApi("radarPing", {
        sid: m.radarSid,
        deviceName: m.deviceName,
        isPlaying: isPl,
        song: sng,
        artist: art,
        path: pth,
        timeSec: tSec,
        durationSec: dSec,
        libraryMode: libMode,
        mediaType: mType
    })
end sub

sub onRadarTick()
    sendRadarPing()
end sub

sub onPlayerNowPlaying(event as object)
    m.videoNowPlaying = event.getData()
    sendRadarPing()
end sub

sub onMusicNowPlaying(event as object)
    m.musicNowPlaying = event.getData()
    sendRadarPing()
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
            startVideoPlayback({ video: targetVid, startSeconds: startSec, autoTestSub: (asStr(la.testsub) = "1") })
        end if
    else if tm = "1"
        m.autoLaunchHandled = true
        print "[KrakenAuto] Launching testmusic=1"
        m.activeNav = "music"
        m.activePlaylistName = ""
        buildSidebar()
        loadMusicCatalog("")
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

sub onApiResponse(event as object)
    res = event.getData()
    if res = invalid then return
    act = asStr(res.action)

    if act = "loadSession"
        sess = res.session
        tok = ""
        if sess <> invalid
            srv = asStr(sess.server)
            if srv <> "" then m.serverUrl = srv
            tok = asStr(sess.token)
            if tok <> "" then m.authToken = tok
        end if
        if tok = ""
            showLogin()
        else
            loadCatalogFirstPage()
        end if
    else if act = "loadCatalogPage"
        m.catalogLoadingMore = false
        m.busyBg.visible = false
        m.busyLbl.visible = false
        offInt = intVal(res.offset)
        if not boolVal(res.ok)
            if offInt = 0
                c = intVal(res.code)
                if c = 401 or c = 403
                    showLogin()
                else
                    m.busyBg.visible = true
                    m.busyLbl.visible = true
                    m.busyLbl.text = "Error de conexión (" + cleanText(res.error) + ") — verifica Kraken en " + m.serverUrl
                end if
            end if
            return
        end if
        if asStr(res.server) <> "" then m.serverUrl = asStr(res.server)
        if asStr(res.token) <> "" then m.authToken = asStr(res.token)

        if offInt = 0
            m.allVideos = []
            m.seenVideoIds = {}
            if arrCount(res.items) > 0
                for each v in res.items
                    vidKey = videoDedupeKey(v)
                    if vidKey <> "" and not m.seenVideoIds.DoesExist(vidKey)
                        m.seenVideoIds[vidKey] = true
                        m.allVideos.Push(v)
                    end if
                end for
            end if
            m.genres = []
            if arrCount(res.genres) > 0 then m.genres = res.genres
            m.countries = []
            if arrCount(res.countries) > 0 then m.countries = res.countries
            m.catalogTotal = m.allVideos.Count()
            tot = intVal(res.total)
            if tot > m.catalogTotal then m.catalogTotal = tot
            m.continueWatching = []
            if arrCount(res.continueWatching) > 0 then m.continueWatching = res.continueWatching
            m.watchlistKeys = {}
            if arrCount(res.watchlistKeys) > 0
                for each wk in res.watchlistKeys
                    ws = asStr(wk).Replace("\", "/").Trim()
                    while Right(ws, 1) = "/"
                        ws = Left(ws, Len(ws) - 1)
                    end while
                    if ws <> "" then m.watchlistKeys[ws] = true
                end for
            end if
            m.nextCatalogOffset = res.next_offset
            m.remainingLoaded = (m.nextCatalogOffset = invalid)

            m.homeGroup.visible = true
            buildSidebar()
            buildFilterBar()
            applyCatalogView()
            m.focusArea = "grid"
            if m.filteredVideos.Count() > 0
                m.catalogGrid.setFocus(true)
            else
                enterSidebarFocus("hero")
            end if

            m.radarTimer.control = "start"
            sendRadarPing()

            if m.nextCatalogOffset <> invalid
                runApi("loadRemainingCatalog", { startOffset: intVal(m.nextCatalogOffset), kidMode: m.quickKidMode })
            end if
            checkAutoLaunch()
        else
            addedList = []
            if arrCount(res.items) > 0
                for each v in res.items
                    vidKey = videoDedupeKey(v)
                    if vidKey <> "" and not m.seenVideoIds.DoesExist(vidKey)
                        m.seenVideoIds[vidKey] = true
                        m.allVideos.Push(v)
                        addedList.Push(v)
                    end if
                end for
            end if
            m.nextCatalogOffset = res.next_offset
            if m.searchView.visible
                m.searchView.catalogTotal = m.catalogTotal
                m.searchView.catalogItems = m.allVideos
            end if
            if not isAudioMode() and m.homeGroup.visible and not m.playerView.visible
                appendNewFilteredItems(addedList)
            end if
        end if
    else if act = "loadRemainingCatalog"
        m.remainingLoaded = true
        m.nextCatalogOffset = invalid
        if not boolVal(res.ok) then return
        addedList = []
        if arrCount(res.items) > 0
            for each v in res.items
                vidKey = videoDedupeKey(v)
                if vidKey <> "" and not m.seenVideoIds.DoesExist(vidKey)
                    m.seenVideoIds[vidKey] = true
                    m.allVideos.Push(v)
                    addedList.Push(v)
                end if
            end for
        end if
        if intVal(res.total) > m.catalogTotal then m.catalogTotal = intVal(res.total)
        if m.searchView.visible
            m.searchView.catalogTotal = m.catalogTotal
            m.searchView.catalogItems = m.allVideos
        end if
        if not isAudioMode() and m.homeGroup.visible and not m.playerView.visible
            appendNewFilteredItems(addedList)
        end if
    else if act = "loadMusic"
        m.musicLoadingMore = false
        m.busyBg.visible = false
        m.busyLbl.visible = false
        if not boolVal(res.ok) then return
        m.musicLoaded = true
        md = res.data
        offInt = intVal(res.offset)
        if offInt = 0
            m.allTracks = []
            if md <> invalid
                if arrCount(md.items) > 0 then m.allTracks = md.items
                if arrCount(md.genres) > 0 then m.musicGenres = md.genres
                if arrCount(md.playlists) > 0 then m.musicPlaylists = md.playlists
                m.musicTotal = intVal(md.total)
            end if
            m.nextMusicOffset = res.next_offset
            if asStr(res.token) <> "" then m.authToken = asStr(res.token)
            buildFilterBar()
            applyMusicView()
            m.focusArea = "grid"
            if m.musicGrid.content <> invalid and m.musicGrid.content.getChildCount() > 0
                m.musicGrid.setFocus(true)
            else
                m.focusArea = "sidebar"
                m.sidebarGrid.setFocus(true)
            end if

            la = m.top.launchArgs
            if la <> invalid
                if asStr(la.testmusic) = "1"
                    if not m.musicAutoPlayed
                        m.musicAutoPlayed = true
                        openMusicAt(0, false)
                    end if
                end if
            end if
        else
            moreList = invalid
            if md <> invalid
                if arrCount(md.items) > 0 then moreList = md.items
            end if
            if moreList <> invalid
                for each tr in moreList
                    m.allTracks.Push(tr)
                end for
                m.nextMusicOffset = res.next_offset
                if m.activeNav = "music" and m.activePlaylistName = ""
                    m.filteredTracks = m.allTracks
                    appendMusicTrackNodes(moreList)
                end if
            else
                m.nextMusicOffset = invalid
            end if
        end if
    else if act = "loadPlaylist"
        m.busyBg.visible = false
        m.busyLbl.visible = false
        if not boolVal(res.ok) then return
        if res.data = invalid then return
        m.filteredTracks = []
        if arrCount(res.data.items) > 0 then m.filteredTracks = res.data.items
        plName = cleanText(res.data.playlist_name)
        if plName <> "" then m.activePlaylistName = plName
        m.activeNav = "music"
        m.activeMusicGenre = ""
        buildSidebar()
        buildFilterBar()
        renderMusicTracksGrid()
        m.focusArea = "grid"
        m.musicGrid.setFocus(true)
    else if act = "refreshContinueWatching"
        if not boolVal(res.ok) then return
        cwItems = []
        if arrCount(res.items) > 0 then cwItems = res.items
        m.continueWatching = cwItems

        cwById = {}
        for each ci in cwItems
            cwById[asStr(ci.id)] = ci
        end for

        for each v in m.allVideos
            vidKey = asStr(v.id)
            if cwById.DoesExist(vidKey)
                ci = cwById[vidKey]
                v.progress_seconds = intVal(ci.progress_seconds)
                v.duration_seconds = intVal(ci.duration_seconds)
                v.progress_pct = intVal(ci.progress_pct)
            else if m.lastPlayedMediaId > 0 and intVal(v.id) = m.lastPlayedMediaId
                v.progress_seconds = 0
                v.progress_pct = 0
            end if
        end for

        if m.homeGroup.visible and not m.playerView.visible and not isAudioMode()
            applyCatalogView()
        end if
    else if act = "toggleWatchlist"
        if boolVal(res.ok)
            k = asStr(res.item_key).Replace("\", "/").Trim()
            while Right(k, 1) = "/"
                k = Left(k, Len(k) - 1)
            end while
            if k <> ""
                if m.watchlistKeys = invalid then m.watchlistKeys = {}
                if boolVal(res.in_watchlist)
                    m.watchlistKeys[k] = true
                else
                    m.watchlistKeys.Delete(k)
                end if
            end if
            updateHeroButtons()
            if m.activeNav = "watchlist" then applyCatalogView()
        end if
    else if act = "savePin"
        loadCatalogFirstPage()
    else if act = "radarPing"
        if not m.radarLogged
            m.radarLogged = true
            print "[KrakenRadar] ping ok="; boolVal(res.ok); " code="; intVal(res.code); " sid="; m.radarSid
        end if
    else if act = "logout"
        m.radarTimer.control = "stop"
        m.musicLoaded = false
        showLogin()
    end if
end sub

sub showLogin()
    m.radarTimer.control = "stop"
    m.pickerModal.visible = false
    m.busyBg.visible = false
    m.busyLbl.visible = false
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

sub loadCatalogFirstPage()
    m.nextCatalogOffset = invalid
    m.catalogLoadingMore = true
    m.remainingLoaded = false
    m.busyBg.visible = true
    m.busyLbl.visible = true
    m.busyLbl.text = "Cargando tu biblioteca Kraken…"
    runApi("loadCatalogPage", { offset: 0, kidMode: m.quickKidMode })
end sub

sub onSidebarFocused()
    ' Preserve m.lastContentArea so pressing right/back returns to hero/filter/grid
end sub

sub onCatalogFocused(event as object)
    idx = intVal(event.getData())
    if idx >= 0
        m.lastGridCol = (idx mod 6)
        if idx < m.filteredVideos.Count() and not isAudioMode()
            m.pendingHeroVideo = m.filteredVideos[idx]
            m.heroSpotTimer.control = "stop"
            m.heroSpotTimer.control = "start"
        end if
    end if
    if m.remainingLoaded or m.catalogLoadingMore or m.nextCatalogOffset = invalid then return
    if isAudioMode() or m.activeNav = "continue" then return
    if idx >= m.filteredVideos.Count() - 18
        m.catalogLoadingMore = true
        runApi("loadCatalogPage", { offset: intVal(m.nextCatalogOffset), kidMode: m.quickKidMode })
    end if
end sub

sub onHeroSpotTick()
    if m.pendingHeroVideo <> invalid and not isAudioMode()
        updateHeroWithVideo(m.pendingHeroVideo)
    end if
end sub

sub onMusicFocused(event as object)
    idx = intVal(event.getData())
    if idx >= 0 then m.lastGridCol = (idx mod 6)
    if m.musicLoadingMore or m.nextMusicOffset = invalid then return
    if (m.activeNav <> "music" and m.activeNav <> "ost") or m.activePlaylistName <> "" then return
    if idx >= m.filteredTracks.Count() - 18
        m.musicLoadingMore = true
        runApi("loadMusic", { offset: intVal(m.nextMusicOffset), genre: m.activeMusicGenre, section: m.activeMusicSection })
    end if
end sub

sub loadMusicCatalog(genreFilter = "" as string)
    m.nextMusicOffset = invalid
    m.musicLoadingMore = true
    m.busyBg.visible = true
    m.busyLbl.visible = true
    m.busyLbl.text = "Cargando biblioteca de música…"
    runApi("loadMusic", { offset: 0, genre: genreFilter, section: m.activeMusicSection })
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

sub appendNewFilteredItems(newItems as object)
    if arrCount(newItems) = 0 then return
    if m.activeNav = "continue" then return
    if m.activeSort <> "default"
        ' Solo añadir sin resetear m.catalogGrid.content para no causar saltos de foco mientras navega
        return
    end if
    root = m.catalogGrid.content
    if root = invalid then return
    added = 0
    for each v in newItems
        if itemMatchesFilters(v)
            m.filteredVideos.Push(v)
            node = root.createChild("ContentNode")
            populatePosterNode(node, v)
            added = added + 1
        end if
    end for
    if added > 0 then updateGridHeaderText()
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

sub buildSidebar()
    prevIdx = intVal(m.sidebarGrid.itemFocused)
    kidLbl = "Niños: OFF"
    if m.quickKidMode then kidLbl = "Niños: ON"
    items = [
        { k: "search", i: "pkg:/images/ic_search.png", l: "Buscar" },
        { k: "home", i: "pkg:/images/ic_home.png", l: "Inicio" },
        { k: "movies", i: "pkg:/images/ic_movies.png", l: "Películas" },
        { k: "series", i: "pkg:/images/ic_series.png", l: "Series" },
        { k: "watchlist", i: "pkg:/images/ic_playlists.png", l: "Por ver" },
        { k: "continue", i: "pkg:/images/ic_continue.png", l: "Seguir viendo" },
        { k: "synapse", i: "pkg:/images/ic_sparkles.png", l: "Sinapsis" },
        { k: "kids", i: "pkg:/images/ic_sparkles.png", l: kidLbl },
        { k: "music", i: "pkg:/images/ic_music.png", l: "Música" },
        { k: "ost", i: "pkg:/images/ic_music.png", l: "OST Nerd" },
        { k: "playlists", i: "pkg:/images/ic_playlists.png", l: "Playlists" },
        { k: "pin", i: "pkg:/images/ic_lock.png", l: "Bóveda +18" },
        { k: "account", i: "pkg:/images/ic_user.png", l: "Cuenta / Salir" }
    ]
    m.sidebarKeys = items
    expVal = ""
    if m.sidebarExpanded then expVal = "expanded"
    root = CreateObject("roSGNode", "ContentNode")
    for each it in items
        n = root.createChild("ContentNode")
        n.title = it.l
        n.shortdescriptionline1 = it.i
        if it.k = m.activeNav or (it.k = "kids" and m.quickKidMode)
            n.shortdescriptionline2 = "active"
        else
            n.shortdescriptionline2 = ""
        end if
        n.description = expVal
    end for
    m.sidebarGrid.content = root
    if prevIdx >= 0 and prevIdx < items.Count()
        m.sidebarGrid.jumpToItem = prevIdx
    end if
end sub

sub updateLayoutForFilters()
    showFilters = (m.activeNav = "movies" or m.activeNav = "series" or m.activeNav = "music" or m.activeNav = "ost") and (m.filterChips.Count() > 0)
    m.filterClip.visible = showFilters
    if showFilters
        m.filterClip.translation = [0, 456]
        m.gridTitleLbl.translation = [0, 514]
        m.catalogGrid.translation = [0, 558]
        m.musicGrid.translation = [0, 558]
    else
        m.gridTitleLbl.translation = [0, 476]
        m.catalogGrid.translation = [0, 520]
        m.musicGrid.translation = [0, 520]
    end if
end sub

sub buildFilterBar()
    if isAudioMode()
        m.filterChips = [
            { k: "m:all", l: "Todas", active: (m.activeNav = "music" and m.activeMusicGenre = "" and m.activePlaylistName = "") },
            { k: "m:playlists", l: "Playlists", active: (m.activeNav = "playlists") }
        ]
        for i = 0 to m.musicGenres.Count() - 1
            if i >= 12 then exit for
            g = cleanText(m.musicGenres[i])
            if g <> ""
                m.filterChips.Push({ k: "mgenre:" + g, l: g, active: (m.activeNav = "music" and m.activeMusicGenre = g) })
            end if
        end for
    else
        m.filterChips = [
            { k: "sort", l: "Ordenar", active: (m.activeSort <> "default") },
            { k: "country", l: countryLabel(), active: (m.activeCountry <> "") },
            { k: "all", l: "Todos", active: (m.activeGenre = "" and m.activeCountry = "") }
        ]
        for i = 0 to m.genres.Count() - 1
            if i >= 12 then exit for
            g = cleanText(m.genres[i])
            if g <> ""
                m.filterChips.Push({ k: "genre:" + g, l: g, active: (m.activeGenre = g) })
            end if
        end for
    end if

    m.filterTrack.removeChildrenIndex(m.filterTrack.getChildCount(), 0)
    m.filterNodes = []
    for i = 0 to m.filterChips.Count() - 1
        c = m.filterChips[i]
        chip = CreateObject("roSGNode", "ChipItem")
        chip.translation = [i * 180, 0]
        n = CreateObject("roSGNode", "ContentNode")
        n.title = c.l
        if c.active then n.shortdescriptionline1 = "active"
        chip.itemContent = n
        m.filterTrack.appendChild(chip)
        m.filterNodes.Push(chip)
    end for

    if m.filterIdx < 0 or m.filterIdx >= m.filterChips.Count()
        m.filterIdx = 0
    end if
    updateLayoutForFilters()
    updateFilterBarVisuals()
end sub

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

function countryLabel() as string
    if m.activeCountry = "" then return "País"
    return m.activeCountry
end function

sub updateGridHeaderText()
    cntTxt = m.filteredVideos.Count().ToStr().Trim()
    if m.activeNav = "watchlist"
        m.gridTitleLbl.text = "Por ver (" + cntTxt + ")"
    else if m.activeNav = "continue"
        m.gridTitleLbl.text = "Seguir viendo (" + cntTxt + ")"
    else if m.activeGenre <> ""
        m.gridTitleLbl.text = m.activeGenre + " (" + cntTxt + ")"
    else if m.activeNav = "series"
        m.gridTitleLbl.text = "Series (" + cntTxt + ")"
    else if m.activeNav = "movies"
        m.gridTitleLbl.text = "Películas (" + cntTxt + ")"
    else if m.catalogTotal > m.filteredVideos.Count() and m.activeCountry = ""
        m.gridTitleLbl.text = "Catálogo completo (" + cntTxt + " de " + m.catalogTotal.ToStr().Trim() + ")"
    else
        m.gridTitleLbl.text = "Catálogo completo (" + cntTxt + ")"
    end if
end sub

sub applyCatalogView()
    m.musicGrid.visible = false
    m.catalogGrid.visible = true

    list = []
    if m.activeNav = "continue"
        list = m.continueWatching
    else
        for each v in m.allVideos
            if itemMatchesFilters(v) then list.Push(v)
        end for
    end if

    if m.activeSort = "rating"
        list = sortVideosBy(list, "rating")
    else if m.activeSort = "year"
        list = sortVideosBy(list, "year")
    else if m.activeSort = "title"
        list = sortVideosBy(list, "title")
    else if m.activeSort = "recent" and m.activeNav <> "continue"
        list = sortVideosBy(list, "recent")
    end if

    m.filteredVideos = list
    updateHero()
    updateGridHeaderText()

    root = CreateObject("roSGNode", "ContentNode")
    for each v in list
        node = root.createChild("ContentNode")
        populatePosterNode(node, v)
    end for
    m.catalogGrid.content = root

    if list.Count() = 0 and m.focusArea = "grid"
        m.focusArea = "filter"
        m.focusAnchor.setFocus(true)
        updateFilterBarVisuals()
    end if
end sub

sub applyMusicView()
    m.catalogGrid.visible = false
    m.musicGrid.visible = true

    if m.activeNav = "playlists"
        hideHeroPills()
        m.heroEyebrow.text = "KRAKEN MUSIC"
        m.heroTitle.text = "Tus Playlists"
        m.heroMeta.text = m.musicPlaylists.Count().ToStr().Trim() + " listas disponibles  •  " + m.musicTotal.ToStr().Trim() + " canciones totales"
        m.heroOverview.text = "Elige una lista para explorar sus canciones y reproducir con letras sincronizadas."
        m.heroPlayLbl.text = "Mix Aleatorio"
        m.heroInfoLbl.text = "Ver Todas"
        m.heroRandLbl.text = "Videos"
        m.heroExtraLbl.text = ""
        m.heroWlBg.visible = false
        m.heroWlLbl.visible = false
        m.heroRandBg.translation = [452, 290]
        m.heroRandLbl.translation = [452, 290]
        setHeroBackdropCrossfade("pkg:/images/music_placeholder.png")
        updateHeroButtons()

        m.gridTitleLbl.text = "Playlists (" + m.musicPlaylists.Count().ToStr().Trim() + ")"
        root = CreateObject("roSGNode", "ContentNode")
        for each pl in m.musicPlaylists
            node = root.createChild("ContentNode")
            node.title = cleanText(pl.name)
            cnt = intVal(pl.track_count)
            node.shortdescriptionline1 = cnt.ToStr().Trim() + " canciones"
            node.hdposterurl = musicCoverUrl(asStr(pl.cover), "")
        end for
        m.musicGrid.content = root
    else
        m.filteredTracks = m.allTracks
        m.activePlaylistName = ""
        renderMusicTracksGrid()
    end if
end sub

sub renderMusicTracksGrid()
    m.catalogGrid.visible = false
    m.musicGrid.visible = true
    hideHeroPills()

    m.heroEyebrow.text = "KRAKEN MUSIC"
    if m.activePlaylistName <> ""
        m.heroTitle.text = m.activePlaylistName
    else if m.activeMusicGenre <> ""
        m.heroTitle.text = m.activeMusicGenre
    else
        m.heroTitle.text = "Música en Kraken"
    end if
    m.heroMeta.text = m.musicTotal.ToStr().Trim() + " canciones indexadas  •  Reproducción con letras karaoke"
    m.heroOverview.text = "Selecciona cualquier canción para abrir el reproductor de música y ver su letra."
    m.heroPlayLbl.text = "Mix Aleatorio"
    m.heroInfoLbl.text = "Reproducir"
    m.heroRandLbl.text = "Playlists"
    m.heroExtraLbl.text = ""
    m.heroWlBg.visible = false
    m.heroWlLbl.visible = false
    m.heroRandBg.translation = [452, 290]
    m.heroRandLbl.translation = [452, 290]

    if m.filteredTracks.Count() > 0
        setHeroBackdropCrossfade(musicCoverUrl(asStr(m.filteredTracks[0].cover), asStr(m.filteredTracks[0].path)))
    else
        setHeroBackdropCrossfade("pkg:/images/music_placeholder.png")
    end if
    updateHeroButtons()

    if m.activePlaylistName <> ""
        m.gridTitleLbl.text = m.activePlaylistName + " (" + m.filteredTracks.Count().ToStr().Trim() + ")"
    else if m.activeMusicGenre <> ""
        m.gridTitleLbl.text = "Música · " + m.activeMusicGenre + " (" + m.filteredTracks.Count().ToStr().Trim() + ")"
    else
        m.gridTitleLbl.text = "Canciones (" + m.filteredTracks.Count().ToStr().Trim() + " de " + m.musicTotal.ToStr().Trim() + ")"
    end if

    root = CreateObject("roSGNode", "ContentNode")
    for each tr in m.filteredTracks
        node = root.createChild("ContentNode")
        node.title = cleanText(tr.title)
        node.shortdescriptionline1 = cleanText(tr.artist)
        node.hdposterurl = musicCoverUrl(asStr(tr.cover), asStr(tr.path))
    end for
    m.musicGrid.content = root
end sub

sub appendMusicTrackNodes(moreTracks as object)
    root = m.musicGrid.content
    if root = invalid then return
    if arrCount(moreTracks) = 0 then return
    for each tr in moreTracks
        node = root.createChild("ContentNode")
        node.title = cleanText(tr.title)
        node.shortdescriptionline1 = cleanText(tr.artist)
        node.hdposterurl = musicCoverUrl(asStr(tr.cover), asStr(tr.path))
    end for
    m.gridTitleLbl.text = "Canciones (" + m.filteredTracks.Count().ToStr().Trim() + " de " + m.musicTotal.ToStr().Trim() + ")"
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

sub hideHeroPills()
    if m.heroPills = invalid then return
    for each p in m.heroPills
        p.bg.visible = false
        p.lbl.visible = false
    end for
    if m.heroExtraLbl <> invalid then m.heroExtraLbl.text = ""
end sub

sub updateHero()
    v = invalid
    if m.filteredVideos.Count() > 0 then v = m.filteredVideos[0]
    updateHeroWithVideo(v)
end sub

sub updateHeroWithVideo(v as object)
    m.heroVideo = v
    m.heroInfoLbl.text = "Más info"
    m.heroRandLbl.text = "Aleatorio"

    if v = invalid
        hideHeroPills()
        m.heroEyebrow.text = "SIN RESULTADOS"
        m.heroTitle.text = "No hay títulos con este filtro"
        m.heroMeta.text = ""
        m.heroOverview.text = "Prueba limpiando el filtro de género o país."
        m.heroPlayLbl.text = "Mostrar Todo"
        m.heroWlBg.visible = false
        m.heroWlLbl.visible = false
        m.heroRandBg.translation = [452, 290]
        m.heroRandLbl.translation = [452, 290]
        setHeroBackdropCrossfade("")
        updateHeroButtons()
        return
    end if

    m.heroWlBg.visible = true
    m.heroWlLbl.visible = true
    m.heroRandBg.translation = [648, 290]
    m.heroRandLbl.translation = [648, 290]

    isSeriesItem = (LCase(asStr(v.kind)) = "series")
    if isSeriesItem
        m.heroEyebrow.text = "SERIE DESTACADA"
        m.heroPlayLbl.text = "Temporadas"
    else
        m.heroEyebrow.text = "PELÍCULA DESTACADA"
        if intVal(v.progress_seconds) > 0
            m.heroPlayLbl.text = "Reanudar"
        else
            m.heroPlayLbl.text = "Reproducir"
        end if
    end if
    m.heroTitle.text = cleanText(v.title)

    pills = []
    if numVal(v.vote_average) > 0 then pills.Push({ txt: "★ " + Left(asStr(v.vote_average), 3), col: "0xFDE68AFF" })
    if asStr(v.year) <> "" then pills.Push({ txt: asStr(v.year), col: "0xF1F5F9FF" })
    if asStr(v.resolution) <> "" then pills.Push({ txt: UCase(asStr(v.resolution)), col: "0x6EE7B7FF" })

    xOff = 0
    for i = 0 to m.heroPills.Count() - 1
        slot = m.heroPills[i]
        if i < pills.Count()
            slot.bg.visible = true
            slot.lbl.visible = true
            slot.bg.blendColor = "0x0F172AD8"
            slot.lbl.color = pills[i].col
            slot.lbl.text = pills[i].txt
            slot.bg.translation = [xOff, 112]
            slot.lbl.translation = [xOff + 4, 112]
            xOff = xOff + intVal(slot.bg.width) + 10
        else
            slot.bg.visible = false
            slot.lbl.visible = false
        end if
    end for

    extraTxt = ""
    if isSeriesItem
        sCnt = intVal(v.season_count)
        eCnt = intVal(v.episode_count)
        if sCnt > 1 and eCnt > 0
            extraTxt = sCnt.ToStr().Trim() + " temp  •  " + eCnt.ToStr().Trim() + " episodios"
        else if eCnt > 0
            extraTxt = eCnt.ToStr().Trim() + " episodios"
        end if
    else
        durSec = intVal(v.duration_seconds)
        if durSec > 60
            mins = Int(durSec / 60)
            if mins >= 60
                extraTxt = Int(mins / 60).ToStr().Trim() + "h " + (mins mod 60).ToStr().Trim() + "m"
            else
                extraTxt = mins.ToStr().Trim() + "m"
            end if
        end if
    end if
    m.heroExtraLbl.text = extraTxt
    m.heroExtraLbl.translation = [xOff + 4, 112]

    metaParts = []
    if asStr(v.country) <> "" then metaParts.Push(asStr(v.country).Split(",")[0].Trim())
    gCnt = arrCount(v.genres)
    if gCnt > 0
        gList = []
        for i = 0 to gCnt - 1
            if i >= 4 then exit for
            gList.Push(cleanText(v.genres[i]))
        end for
        metaParts.Push(gList.Join(" · "))
    end if
    m.heroMeta.text = metaParts.Join("  •  ")

    if asStr(v.overview) <> ""
        m.heroOverview.text = cleanText(v.overview)
    else
        m.heroOverview.text = "Explora tu biblioteca local en calidad HD / 4K."
    end if

    if asStr(v.backdrop_url) <> ""
        setHeroBackdropCrossfade(asStr(v.backdrop_url))
    else if asStr(v.poster_url) <> ""
        setHeroBackdropCrossfade(asStr(v.poster_url))
    else
        setHeroBackdropCrossfade("pkg:/images/poster_placeholder.png")
    end if
    updateHeroButtons()
end sub

sub updateHeroButtons()
    inHero = (m.focusArea = "hero")
    inAudio = isAudioMode()

    if inHero and m.heroBtnIdx = 0
        m.heroPlayBg.blendColor = "0xFFFFFFFF"
        m.heroPlayLbl.color = "0x05070BFF"
        m.heroPlayIcon.blendColor = "0x05070BFF"
    else
        m.heroPlayBg.blendColor = "0x10B981FF"
        m.heroPlayLbl.color = "0x05070BFF"
        m.heroPlayIcon.blendColor = "0x05070BFF"
    end if

    if inHero and m.heroBtnIdx = 1
        m.heroInfoBg.blendColor = "0xFFFFFFFF"
        m.heroInfoLbl.color = "0x05070BFF"
        m.heroInfoIcon.blendColor = "0x05070BFF"
    else
        m.heroInfoBg.blendColor = "0x1E293BD8"
        m.heroInfoLbl.color = "0xFFFFFFFF"
        m.heroInfoIcon.blendColor = "0x34D399FF"
    end if

    if not inAudio and m.heroVideo <> invalid
        inWl = isVideoInWatchlist(m.heroVideo)
        if inWl
            m.heroWlLbl.text = "En Por ver"
        else
            m.heroWlLbl.text = "+ Por ver"
        end if
        if inHero and m.heroBtnIdx = 2
            m.heroWlBg.blendColor = "0xFFFFFFFF"
            m.heroWlLbl.color = "0x05070BFF"
        else if inWl
            m.heroWlBg.blendColor = "0xF59E0B55"
            m.heroWlLbl.color = "0xFDE68AFF"
        else
            m.heroWlBg.blendColor = "0x1E293BD8"
            m.heroWlLbl.color = "0xFFFFFFFF"
        end if

        if inHero and m.heroBtnIdx = 3
            m.heroRandBg.blendColor = "0xFFFFFFFF"
            m.heroRandLbl.color = "0x05070BFF"
        else
            m.heroRandBg.blendColor = "0x1E293BD8"
            m.heroRandLbl.color = "0xFFFFFFFF"
        end if
    else
        if inHero and m.heroBtnIdx = 2
            m.heroRandBg.blendColor = "0xFFFFFFFF"
            m.heroRandLbl.color = "0x05070BFF"
        else
            m.heroRandBg.blendColor = "0x1E293BD8"
            m.heroRandLbl.color = "0xFFFFFFFF"
        end if
    end if
end sub

sub releaseUiTextures()
    m.movieDetailView.callFunc("clearTextures")
    m.seriesDetailView.callFunc("clearTextures")
    m.heroBackdropA.uri = ""
    m.heroBackdropB.uri = ""
    m.lastHeroBackdropUri = ""
    m.catalogGrid.content = invalid
    m.musicGrid.content = invalid
end sub

sub openItem(v as object)
    if v = invalid then return
    setSidebarExpanded(false)
    m.pickerModal.visible = false
    m.homeGroup.visible = false
    if asStr(v.kind) = "series"
        m.seriesDetailView.visible = true
        m.seriesDetailView.serverUrl = m.serverUrl
        m.seriesDetailView.inWatchlist = isVideoInWatchlist(v)
        m.seriesDetailView.seriesData = v
        m.seriesDetailView.callFunc("focusView")
    else
        m.movieDetailView.visible = true
        m.movieDetailView.serverUrl = m.serverUrl
        m.movieDetailView.kidMode = m.quickKidMode
        m.movieDetailView.inWatchlist = isVideoInWatchlist(v)
        m.movieDetailView.videoData = v
        m.movieDetailView.callFunc("focusView")
    end if
end sub

sub onMovieWatchlistChanged(event as object)
    ev = event.getData()
    if ev = invalid then return
    k = asStr(ev.item_key).Replace("\", "/").Trim()
    while Right(k, 1) = "/"
        k = Left(k, Len(k) - 1)
    end while
    if k = "" then return
    if m.watchlistKeys = invalid then m.watchlistKeys = {}
    if boolVal(ev.in_watchlist)
        m.watchlistKeys[k] = true
    else
        m.watchlistKeys.Delete(k)
    end if
    if m.activeNav = "watchlist" then applyCatalogView()
    updateHeroButtons()
end sub

sub startVideoPlayback(req as object)
    if req = invalid then return
    m.lastPlayedMediaId = 0
    if req.video <> invalid then m.lastPlayedMediaId = intVal(req.video.id)
    m.pickerModal.visible = false
    m.movieDetailView.visible = false
    m.seriesDetailView.visible = false
    m.searchView.visible = false
    m.synapseView.visible = false
    m.homeGroup.visible = false
    releaseUiTextures()
    m.playerView.visible = true
    m.playerView.playTarget = req
    m.playerView.callFunc("focusView")
end sub

sub openMusicAt(index as integer, shuffled = false as boolean)
    tracks = m.filteredTracks
    if tracks.Count() = 0 then tracks = m.allTracks
    if tracks.Count() = 0 then return
    queue = []
    for each t in tracks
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
    m.pickerModal.visible = false
    m.homeGroup.visible = false
    releaseUiTextures()
    m.musicPlayerView.visible = true
    m.musicPlayerView.serverUrl = m.serverUrl
    m.musicPlayerView.token = m.authToken
    m.musicPlayerView.playQueue = { tracks: queue, index: index }
    m.musicPlayerView.callFunc("focusView")
end sub

sub onCatalogSelected(event as object)
    idx = intVal(event.getData())
    if idx < 0 or idx >= m.filteredVideos.Count() then return
    openItem(m.filteredVideos[idx])
end sub

sub onMusicSelected(event as object)
    idx = intVal(event.getData())
    if m.activeNav = "playlists"
        if idx < 0 or idx >= m.musicPlaylists.Count() then return
        pl = m.musicPlaylists[idx]
        m.activePlaylistName = cleanText(pl.name)
        m.busyBg.visible = true
        m.busyLbl.visible = true
        m.busyLbl.text = "Abriendo playlist " + m.activePlaylistName + "…"
        runApi("loadPlaylist", { playlistId: asStr(pl.id) })
    else
        if idx < 0 or idx >= m.filteredTracks.Count() then return
        openMusicAt(idx, false)
    end if
end sub

sub onItemPicked(event as object)
    v = event.getData()
    m.searchView.visible = false
    m.synapseView.visible = false
    openItem(v)
end sub

sub onOpenSeriesFromDetail(event as object)
    v = event.getData()
    m.movieDetailView.visible = false
    openItem(v)
end sub

sub onOverlayClosed()
    m.movieDetailView.visible = false
    m.seriesDetailView.visible = false
    m.searchView.visible = false
    m.synapseView.visible = false
    m.homeGroup.visible = true
    restoreHomeFocus()
end sub

sub onPlayRequest(event as object)
    startVideoPlayback(event.getData())
end sub

sub onPlayerClosed()
    m.playerView.visible = false
    m.videoNowPlaying = invalid
    m.homeGroup.visible = true
    if isAudioMode()
        applyMusicView()
    else
        applyCatalogView()
        runApi("refreshContinueWatching", { kidMode: m.quickKidMode })
    end if
    restoreHomeFocus()
    sendRadarPing()
end sub

sub onMusicPlayerClosed()
    m.musicPlayerView.visible = false
    m.musicNowPlaying = invalid
    m.homeGroup.visible = true
    applyMusicView()
    restoreHomeFocus()
    sendRadarPing()
end sub

function activeGrid() as object
    if isAudioMode() then return m.musicGrid
    return m.catalogGrid
end function

function activeGridCount() as integer
    if m.activeNav = "playlists" then return m.musicPlaylists.Count()
    if isAudioMode() then return m.filteredTracks.Count()
    return m.filteredVideos.Count()
end function

sub restoreHomeFocus()
    if m.focusArea = "sidebar"
        setSidebarExpanded(true)
        updateFilterBarVisuals()
        updateHeroButtons()
        m.sidebarGrid.setFocus(true)
    else if m.focusArea = "filter"
        setSidebarExpanded(false)
        m.focusAnchor.setFocus(true)
        updateFilterBarVisuals()
        updateHeroButtons()
    else if m.focusArea = "hero"
        setSidebarExpanded(false)
        m.focusAnchor.setFocus(true)
        updateFilterBarVisuals()
        updateHeroButtons()
    else
        setSidebarExpanded(false)
        if activeGridCount() > 0
            updateFilterBarVisuals()
            updateHeroButtons()
            activeGrid().setFocus(true)
        else
            m.focusArea = "hero"
            m.focusAnchor.setFocus(true)
            updateFilterBarVisuals()
            updateHeroButtons()
        end if
    end if
end sub

sub enterSidebarFocus(fromArea as string)
    m.lastContentArea = fromArea
    m.focusArea = "sidebar"
    updateFilterBarVisuals()
    updateHeroButtons()
    setSidebarExpanded(true)
    m.sidebarGrid.setFocus(true)
end sub

sub exitSidebarToContent()
    setSidebarExpanded(false)
    if m.lastContentArea = "filter" and m.filterClip.visible and m.filterChips.Count() > 0
        m.focusArea = "filter"
    else if m.lastContentArea = "hero"
        m.focusArea = "hero"
    else if activeGridCount() > 0
        m.focusArea = "grid"
    else
        m.focusArea = "hero"
    end if
    restoreHomeFocus()
end sub

sub onSidebarSelected(event as object)
    idx = intVal(event.getData())
    if idx < 0 or idx >= m.sidebarKeys.Count() then return
    k = m.sidebarKeys[idx].k
    setSidebarExpanded(false)
    if k = "search"
        m.homeGroup.visible = false
        m.searchView.serverUrl = m.serverUrl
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
    else if k = "kids"
        m.quickKidMode = not m.quickKidMode
        buildSidebar()
        loadCatalogFirstPage()
    else if k = "pin"
        openPinDialog()
    else if k = "account"
        openAccountDialog()
    else if k = "music" or k = "ost" or k = "playlists"
        prevSec = m.activeMusicSection
        if k = "ost"
            m.activeMusicSection = "nerd"
        else if k = "music"
            m.activeMusicSection = "music"
        end if
        m.activeNav = k
        m.activePlaylistName = ""
        m.filterIdx = 0
        m.filterScrollX = 0
        buildSidebar()
        if (not m.musicLoaded) or (k <> "playlists" and prevSec <> m.activeMusicSection)
            m.musicLoaded = false
            loadMusicCatalog("")
        else
            buildFilterBar()
            applyMusicView()
            m.focusArea = "grid"
            m.musicGrid.setFocus(true)
        end if
        sendRadarPing()
    else
        m.activeNav = k
        m.filterIdx = 0
        m.filterScrollX = 0
        buildSidebar()
        buildFilterBar()
        applyCatalogView()
        m.focusArea = "hero"
        if m.filteredVideos.Count() > 0
            m.focusArea = "grid"
            m.catalogGrid.setFocus(true)
        else
            m.focusAnchor.setFocus(true)
            updateHeroButtons()
        end if
        sendRadarPing()
    end if
end sub

sub activateFilterChip(idx as integer)
    if idx < 0 or idx >= m.filterChips.Count() then return
    k = m.filterChips[idx].k
    if isAudioMode()
        if k = "m:all"
            m.activeNav = "music"
            m.activeMusicGenre = ""
            m.activePlaylistName = ""
            buildSidebar()
            loadMusicCatalog("")
        else if k = "m:playlists"
            m.activeNav = "playlists"
            buildSidebar()
            buildFilterBar()
            applyMusicView()
            m.focusAnchor.setFocus(true)
        else if Left(k, 7) = "mgenre:"
            mg = Mid(k, 8)
            m.activeNav = "music"
            m.activePlaylistName = ""
            if m.activeMusicGenre = mg
                m.activeMusicGenre = ""
            else
                m.activeMusicGenre = mg
            end if
            buildSidebar()
            loadMusicCatalog(m.activeMusicGenre)
        end if
        return
    end if

    if k = "synapse"
        m.homeGroup.visible = false
        m.synapseView.serverUrl = m.serverUrl
        m.synapseView.kidMode = m.quickKidMode
        m.synapseView.visible = true
        m.synapseView.callFunc("resetWizard")
    else if k = "sort"
        openPicker("Ordenar catálogo", ["Predeterminado (A-Z)", "Alfabético (A-Z)", "Recientes", "Calificación TMDB", "Año"], ["default", "title", "recent", "rating", "year"], "sort", m.activeSort)
    else if k = "country"
        labels = ["Todos los países"]
        keys = [""]
        for each c in m.countries
            labels.Push(c)
            keys.Push(c)
        end for
        openPicker("Filtrar por país", labels, keys, "country", m.activeCountry)
    else if k = "all"
        m.activeGenre = ""
        m.activeCountry = ""
        buildFilterBar()
        applyCatalogView()
        m.focusAnchor.setFocus(true)
    else if Left(k, 6) = "genre:"
        g = Mid(k, 7)
        if m.activeGenre = g
            m.activeGenre = ""
        else
            m.activeGenre = g
        end if
        buildFilterBar()
        applyCatalogView()
        m.focusAnchor.setFocus(true)
    end if
end sub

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
            if isAct then mk = "* "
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
        m.pickerSubLbl.text = "Arriba/Abajo para mover · OK para elegir · Atrás para cerrar"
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

sub closePickerModal()
    m.pickerModal.visible = false
    restoreHomeFocus()
end sub

sub confirmPickerSelection()
    idx = m.pickerIdx
    m.pickerModal.visible = false
    if idx >= 0 and idx < m.pickerKeys.Count()
        val = asStr(m.pickerKeys[idx])
        if m.pickerMode = "sort"
            m.activeSort = val
            buildFilterBar()
            applyCatalogView()
        else if m.pickerMode = "country"
            m.activeCountry = val
            buildFilterBar()
            applyCatalogView()
        else if m.pickerMode = "account"
            if val = "logout"
                runApi("logout", {})
                return
            end if
        end if
    end if
    restoreHomeFocus()
end sub

sub openPinDialog()
    m.pendingPinValue = invalid
    dlg = CreateObject("roSGNode", "StandardKeyboardDialog")
    dlg.title = "Bóveda +18 (PIN Maestro, vacío = bloquear)"
    dlg.text = ""
    dlg.textEditBox.secureMode = true
    dlg.buttons = ["Aplicar", "Cancelar"]
    dlg.observeField("buttonSelected", "onPinDone")
    dlg.observeField("wasClosed", "onPinDialogClosed")
    m.pinDialog = dlg
    m.top.dialog = dlg
end sub

sub onPinDone(event as object)
    if m.pinDialog = invalid then return
    btn = intVal(event.getData())
    if btn = 0
        m.pendingPinValue = asStr(m.pinDialog.text).Trim()
    else
        m.pendingPinValue = invalid
    end if
    m.pinDialog.close = true
end sub

sub onPinDialogClosed()
    m.pinDialog = invalid
    if m.pendingPinValue <> invalid
        pinVal = m.pendingPinValue
        m.pendingPinValue = invalid
        runApi("savePin", { pin: pinVal })
    else
        restoreHomeFocus()
    end if
end sub

sub openAccountDialog()
    subInfo = m.serverUrl + "  •  Videos: " + m.allVideos.Count().ToStr().Trim() + "/" + m.catalogTotal.ToStr().Trim() + "  •  Música: " + m.musicTotal.ToStr().Trim()
    openPicker("Cuenta Kraken TV (" + m.deviceName + ")", ["Seguir en Kraken TV", "Cerrar sesión / Cambiar servidor"], ["close", "logout"], "account", "close", subInfo)
end sub

function onKeyEvent(key as string, press as boolean) as boolean
    if not press then return false
    if isAnyOverlayOpen() then return false

    if m.pickerModal.visible
        if key = "up"
            if m.pickerIdx > 0 then m.pickerIdx = m.pickerIdx - 1
            renderPickerRows()
            return true
        else if key = "down"
            if m.pickerIdx < m.pickerLabels.Count() - 1 then m.pickerIdx = m.pickerIdx + 1
            renderPickerRows()
            return true
        else if key = "OK"
            confirmPickerSelection()
            return true
        else if key = "back"
            closePickerModal()
            return true
        end if
        return true
    end if

    if not m.homeGroup.visible then return false

    if m.focusArea = "sidebar"
        sIdx = intVal(m.sidebarGrid.itemFocused)
        if key = "right" or key = "back"
            exitSidebarToContent()
            return true
        else if key = "left"
            return true
        else if key = "up" and sIdx <= 0
            return true
        else if key = "down" and sIdx >= m.sidebarKeys.Count() - 1
            return true
        end if
        return false
    else if m.focusArea = "filter"
        if key = "left"
            if m.filterIdx > 0
                m.filterIdx = m.filterIdx - 1
                updateFilterBarVisuals()
            else
                enterSidebarFocus("filter")
            end if
            return true
        else if key = "right"
            if m.filterIdx < m.filterChips.Count() - 1
                m.filterIdx = m.filterIdx + 1
                updateFilterBarVisuals()
            end if
            return true
        else if key = "up"
            m.focusArea = "hero"
            m.heroBtnIdx = 0
            m.focusAnchor.setFocus(true)
            updateFilterBarVisuals()
            updateHeroButtons()
            return true
        else if key = "down"
            if activeGridCount() > 0
                m.focusArea = "grid"
                updateFilterBarVisuals()
                activeGrid().setFocus(true)
            end if
            return true
        else if key = "back"
            enterSidebarFocus("filter")
            return true
        else if key = "OK"
            activateFilterChip(m.filterIdx)
            return true
        end if
        return true
    else if m.focusArea = "hero"
        maxBtn = 2
        if not isAudioMode() and m.heroVideo <> invalid then maxBtn = 3
        if key = "up"
            return true
        else if key = "down"
            if m.filterClip.visible and m.filterChips.Count() > 0
                m.focusArea = "filter"
                m.focusAnchor.setFocus(true)
                updateHeroButtons()
                updateFilterBarVisuals()
            else
                cnt = activeGridCount()
                if cnt > 0
                    m.focusArea = "grid"
                    updateHeroButtons()
                    ag = activeGrid()
                    curIdx = intVal(ag.itemFocused)
                    if curIdx < 0 or curIdx >= 6
                        wantCol = m.lastGridCol
                        if wantCol < 0 then wantCol = 0
                        if wantCol >= cnt then wantCol = cnt - 1
                        ag.jumpToItem = wantCol
                    end if
                    ag.setFocus(true)
                end if
            end if
            return true
        else if key = "left"
            if m.heroBtnIdx > 0
                m.heroBtnIdx = m.heroBtnIdx - 1
                updateHeroButtons()
            else
                enterSidebarFocus("hero")
            end if
            return true
        else if key = "right"
            if m.heroBtnIdx < maxBtn
                m.heroBtnIdx = m.heroBtnIdx + 1
                updateHeroButtons()
            end if
            return true
        else if key = "back"
            enterSidebarFocus("hero")
            return true
        else if key = "OK"
            if isAudioMode()
                if m.heroBtnIdx = 0
                    openMusicAt(0, true)
                else if m.heroBtnIdx = 1
                    if m.activeNav = "playlists"
                        m.activeNav = "music"
                        buildSidebar()
                        buildFilterBar()
                        applyMusicView()
                    else
                        openMusicAt(0, false)
                    end if
                else if m.heroBtnIdx = 2
                    if m.activeNav = "playlists"
                        m.activeNav = "home"
                        buildSidebar()
                        buildFilterBar()
                        applyCatalogView()
                    else
                        m.activeNav = "playlists"
                        buildSidebar()
                        buildFilterBar()
                        applyMusicView()
                    end if
                end if
                return true
            end if

            if m.heroVideo = invalid
                m.activeGenre = ""
                m.activeCountry = ""
                buildFilterBar()
                applyCatalogView()
                return true
            end if
            if m.heroBtnIdx = 0
                if asStr(m.heroVideo.kind) = "series"
                    openItem(m.heroVideo)
                else
                    startSec = intVal(m.heroVideo.progress_seconds)
                    startVideoPlayback({ video: m.heroVideo, startSeconds: startSec })
                end if
            else if m.heroBtnIdx = 1
                openItem(m.heroVideo)
            else if m.heroBtnIdx = 2
                wKey = watchlistKeyFor(m.heroVideo)
                pRaw = asStr(m.heroVideo.path).Replace("\", "/").Trim()
                while Right(pRaw, 1) = "/"
                    pRaw = Left(pRaw, Len(pRaw) - 1)
                end while
                if wKey <> ""
                    runApi("toggleWatchlist", { itemKey: wKey, mediaPath: pRaw })
                    ' Actualización optimista inmediata del botón en Hero
                    if isVideoInWatchlist(m.heroVideo)
                        m.watchlistKeys.Delete(wKey)
                        if pRaw <> "" then m.watchlistKeys.Delete(pRaw)
                    else
                        m.watchlistKeys[wKey] = true
                    end if
                    updateHeroButtons()
                    if m.activeNav = "watchlist" then applyCatalogView()
                end if
            else if m.heroBtnIdx = 3
                if m.filteredVideos.Count() > 0
                    rndIdx = Int(Rnd(0) * m.filteredVideos.Count())
                    openItem(m.filteredVideos[rndIdx])
                end if
            end if
            return true
        end if
        return true
    else if m.focusArea = "grid"
        ag = activeGrid()
        fIdx = intVal(ag.itemFocused)
        cnt = activeGridCount()
        if fIdx < 0 then fIdx = 0
        if key = "left" and (fIdx mod 6) = 0
            enterSidebarFocus("grid")
            return true
        else if key = "up" and fIdx < 6
            m.lastGridCol = (fIdx mod 6)
            if m.filterClip.visible and m.filterChips.Count() > 0
                m.focusArea = "filter"
                m.focusAnchor.setFocus(true)
                updateFilterBarVisuals()
            else
                m.focusArea = "hero"
                m.heroBtnIdx = 0
                m.focusAnchor.setFocus(true)
                updateHeroButtons()
            end if
            return true
        else if key = "right"
            if cnt = 0 or fIdx >= cnt - 1 or (fIdx mod 6) = 5
                return true
            end if
        else if key = "down"
            if cnt <= 6
                return true
            end if
            curRow = Int(fIdx / 6)
            lastRow = Int((cnt - 1) / 6)
            if curRow < lastRow and fIdx + 6 >= cnt
                ag.jumpToItem = cnt - 1
                return true
            end if
            if curRow >= lastRow then return true
        else if key = "back"
            enterSidebarFocus("grid")
            return true
        end if
    end if
    return false
end function
