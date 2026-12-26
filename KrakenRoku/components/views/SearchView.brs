sub init()
    m.focusAnchor = m.top.findNode("focusAnchor")
    m.btnTypeBg = m.top.findNode("btnTypeBg")
    m.btnTypeIcon = m.top.findNode("btnTypeIcon")
    m.btnTypeLbl = m.top.findNode("btnTypeLbl")
    m.pills = []
    for each k in ["btnVideo", "btnMusic", "btnClear"]
        m.pills.Push({ bg: m.top.findNode(k + "Bg"), lbl: m.top.findNode(k + "Lbl") })
    end for
    m.musicGrid = m.top.findNode("musicGrid")
    m.musicGrid.observeField("itemSelected", "onMusicSelected")
    m.mode = "video"
    m.tracks = []
    m.countLbl = m.top.findNode("countLbl")
    m.grid = m.top.findNode("grid")
    m.grid.observeField("itemSelected", "onGridSelected")

    m.query = ""
    m.btnIdx = 0
    m.inGrid = false
    m.filtered = []
    m.loadingFull = false
    m.kbDialog = invalid
    m.pendingSubmit = false
    m.pendingText = ""
    updateButtons()
end sub

sub onCatalogChanged()
    if m.top.visible and m.mode = "video" then applyFilter()
end sub

sub resetAndOpen()
    ' Cada búsqueda empieza limpia: sin el texto ni los resultados de la anterior.
    m.query = ""
    m.mode = "video"
    m.musicTask = invalid
    m.inGrid = false
    m.btnIdx = 0
    updateButtons()
    m.focusAnchor.setFocus(true)
    applyFilter()
    openSearchKeyboard()
end sub

sub focusView()
    if m.inGrid and resultCount() > 0
        activeGrid().setFocus(true)
    else
        m.inGrid = false
        m.focusAnchor.setFocus(true)
    end if
    updateButtons()
end sub

function activeGrid() as object
    if m.mode = "music" then return m.musicGrid
    return m.grid
end function

function resultCount() as integer
    if m.mode = "music" then return m.tracks.Count()
    return m.filtered.Count()
end function

sub setMode(newMode as string)
    if m.mode = newMode then return
    m.mode = newMode
    updateButtons()
    runSearch()
end sub

sub runSearch()
    m.musicTask = invalid
    if m.mode = "video"
        applyFilter()
        return
    end if
    m.grid.visible = false
    m.musicGrid.visible = true
    m.tracks = []
    m.musicGrid.content = CreateObject("roSGNode", "ContentNode")
    paintQuery()
    m.countLbl.text = "Buscando canciones…"
    t = CreateObject("roSGNode", "KrakenApiTask")
    t.action = "loadMusic"
    t.payload = { offset: 0, q: m.query }
    t.observeField("response", "onMusicResults")
    m.musicTask = t
    t.control = "RUN"
end sub

sub onMusicResults(event as object)
    if m.musicTask = invalid or m.mode <> "music" then return
    if not m.musicTask.isSameNode(event.getRoSGNode()) then return
    res = event.getData()
    if res = invalid or not boolVal(res.ok) or res.data = invalid
        m.countLbl.text = "No se pudo buscar en tu música"
        return
    end if
    if arrCount(res.data.items) > 0 then m.tracks = res.data.items
    root = CreateObject("roSGNode", "ContentNode")
    for each tr in m.tracks
        node = root.createChild("ContentNode")
        node.title = cleanText(tr.title)
        node.shortdescriptionline1 = cleanText(tr.artist)
        node.hdposterurl = asStr(tr.cover)
    end for
    m.musicGrid.content = root
    m.countLbl.text = intVal(res.data.total).ToStr().Trim() + " canciones"
    if m.query <> "" then m.countLbl.text = m.countLbl.text + " para """ + m.query + """"
end sub

sub onMusicSelected(event as object)
    idx = intVal(event.getData())
    if idx >= 0 and idx < m.tracks.Count() then m.top.musicPicked = { tracks: m.tracks, index: idx }
end sub

sub paintQuery()
    if m.query = "" then m.btnTypeLbl.text = "Pulsa OK para escribir" else m.btnTypeLbl.text = m.query
end sub

sub runTestQuery(q as string)
    m.query = asStr(q).Trim()
    m.inGrid = false
    m.btnIdx = 0
    updateButtons()
    m.focusAnchor.setFocus(true)
    applyFilter()
end sub

sub ensureFullCatalog()
    if m.loadingFull then return
    items = m.top.catalogItems
    cnt = arrCount(items)
    tot = intVal(m.top.catalogTotal)
    if tot > 0 and cnt >= tot then return
    if cnt = 0 then return
    m.loadingFull = true
    t = CreateObject("roSGNode", "KrakenApiTask")
    t.action = "loadRemainingCatalog"
    t.payload = { startOffset: cnt, kidMode: m.top.kidMode }
    t.observeField("response", "onFullCatalogLoaded")
    m.fullTask = t
    t.control = "RUN"
end sub

sub onFullCatalogLoaded(event as object)
    m.loadingFull = false
    res = event.getData()
    if res = invalid or not boolVal(res.ok) then return
    more = res.items
    if arrCount(more) = 0 then return
    cur = []
    existingIds = {}
    if arrCount(m.top.catalogItems) > 0
        for each it in m.top.catalogItems
            cur.Push(it)
            existingIds[asStr(it.id)] = true
        end for
    end if
    for each it in more
        k = asStr(it.id)
        if not existingIds.DoesExist(k)
            cur.Push(it)
            existingIds[k] = true
        end if
    end for
    m.top.catalogItems = cur
end sub

function allTokensMatch(tokens as object, haystack as string) as boolean
    for each tok in tokens
        if Instr(1, haystack, tok) = 0 then return false
    end for
    return true
end function

sub applyFilter()
    m.grid.visible = true
    m.musicGrid.visible = false
    paintQuery()
    items = m.top.catalogItems
    if items = invalid then items = []
    nq = normSearch(m.query)
    rawTrim = asStr(m.query).Trim()
    tokens = []
    if nq <> ""
        for each tk in nq.Split(" ")
            if tk <> "" then tokens.Push(tk)
        end for
    end if

    if tokens.Count() > 0
        tot = intVal(m.top.catalogTotal)
        if tot > 0 and items.Count() < tot
            ensureFullCatalog()
        end if
    end if

    titleMatches = []
    metaMatches = []
    for each it in items
        if tokens.Count() = 0
            if titleMatches.Count() >= 48 then exit for
            titleMatches.Push(it)
        else
            nTitle = normSearch(it.title)
            nPath = normSearch(it.path)
            nCol = normSearch(it.collection_name)
            primaryHay = nTitle + " " + nPath + " " + nCol
            if allTokensMatch(tokens, primaryHay)
                titleMatches.Push(it)
            else
                gStr = ""
                if arrCount(it.genres) > 0 then gStr = it.genres.Join(" ")
                metaHay = primaryHay + " " + normSearch(gStr) + " " + normSearch(it.director) + " " + normSearch(it.cast) + " " + normSearch(it.year) + " " + normSearch(it.overview)
                if allTokensMatch(tokens, metaHay)
                    metaMatches.Push(it)
                end if
            end if
        end if
    end for

    m.filtered = []
    for each it in titleMatches
        if m.filtered.Count() >= 60 then exit for
        m.filtered.Push(it)
    end for
    for each it in metaMatches
        if m.filtered.Count() >= 60 then exit for
        m.filtered.Push(it)
    end for

    print "[KrakenSearch] query="; rawTrim; " totalPool="; items.Count(); " matches="; m.filtered.Count()

    if rawTrim = ""
        m.countLbl.text = "Sugerencias (" + m.filtered.Count().ToStr().Trim() + ")"
    else
        if m.loadingFull and m.filtered.Count() = 0
            m.countLbl.text = "Buscando """ + rawTrim + """ en toda la biblioteca…"
        else
            m.countLbl.text = m.filtered.Count().ToStr().Trim() + " resultados para """ + rawTrim + """"
        end if
    end if

    root = CreateObject("roSGNode", "ContentNode")
    for each it in m.filtered
        node = root.createChild("ContentNode")
        node.title = cleanText(it.title)
        p = asStr(it.poster)
        if p = "" then p = asStr(it.path)
        if p <> ""
            node.hdposterurl = buildSafeUrl(m.top.serverUrl, "/api/tv/poster/" + p, "hd=1")
        else
            node.hdposterurl = "pkg:/images/poster_placeholder.png"
        end if
        if asStr(it.kind) = "series"
            node.shortdescriptionline1 = "SERIE"
        else if numVal(it.vote_average) > 0
            node.shortdescriptionline1 = "★ " + Left(asStr(it.vote_average), 3)
        end if
        if asStr(it.year) <> "" then node.shortdescriptionline2 = asStr(it.year)
    end for
    m.grid.content = root
end sub

sub openSearchKeyboard()
    m.pendingSubmit = false
    m.pendingText = ""
    dlg = CreateObject("roSGNode", "StandardKeyboardDialog")
    dlg.title = "Título, género, director, artista o canción"
    dlg.text = m.query
    dlg.buttons = ["Buscar", "Cancelar"]
    dlg.observeField("buttonSelected", "onKeyboardDone")
    dlg.observeField("wasClosed", "onKeyboardWasClosed")
    m.kbDialog = dlg
    m.top.getScene().dialog = dlg
end sub

sub onKeyboardDone(event as object)
    if m.kbDialog = invalid then return
    btn = intVal(event.getData())
    if btn = 0
        m.pendingSubmit = true
        m.pendingText = asStr(m.kbDialog.text).Trim()
    else
        m.pendingSubmit = false
    end if
    m.kbDialog.close = true
end sub

sub onKeyboardWasClosed()
    m.kbDialog = invalid
    if m.pendingSubmit
        m.pendingSubmit = false
        m.query = m.pendingText
        runSearch()
        if m.mode = "video" and m.filtered.Count() > 0
            m.inGrid = true
            updateButtons()
            m.grid.jumpToItem = 0
            m.grid.setFocus(true)
            return
        end if
    end if
    m.inGrid = false
    updateButtons()
    m.focusAnchor.setFocus(true)
end sub

sub onGridSelected(event as object)
    idx = intVal(event.getData())
    if idx < 0 or idx >= m.filtered.Count() then return
    m.top.itemPicked = m.filtered[idx]
end sub

sub updateButtons()
    f = m.btnIdx
    if m.inGrid then f = -1
    ink = "0xFFFFFFFF"
    m.btnTypeBg.blendColor = "0x1E293BFF"
    m.btnTypeIcon.blendColor = "0x34D399FF"
    if f = 0
        ink = "0x05070BFF"
        m.btnTypeBg.blendColor = "0xFFFFFFFF"
        m.btnTypeIcon.blendColor = ink
    end if
    m.btnTypeLbl.color = ink
    for i = 0 to 2
        p = m.pills[i]
        isOn = ((i = 0 and m.mode = "video") or (i = 1 and m.mode = "music"))
        if f = i + 1
            p.bg.blendColor = "0xFFFFFFFF"
            p.lbl.color = "0x05070BFF"
        else if isOn
            p.bg.blendColor = "0x12382BFF"
            p.lbl.color = "0x34D399FF"
        else
            p.bg.blendColor = "0x1E293BFF"
            p.lbl.color = "0xFFFFFFFF"
        end if
    end for
end sub

function onKeyEvent(key as string, press as boolean) as boolean
    if not press then return false
    if key = "back"
        m.top.closeRequested = true
        return true
    end if
    if m.inGrid
        fIdx = intVal(activeGrid().itemFocused)
        if key = "up"
            if fIdx < 6
                m.inGrid = false
                m.focusAnchor.setFocus(true)
                updateButtons()
                return true
            end if
            return false
        else if key = "down"
            cnt = resultCount()
            if cnt <= 6 then return true
            curRow = Int(fIdx / 6)
            lastRow = Int((cnt - 1) / 6)
            if curRow < lastRow and fIdx + 6 >= cnt
                activeGrid().jumpToItem = cnt - 1
                return true
            end if
            if curRow >= lastRow then return true
            return false
        else if key = "left"
            if (fIdx mod 6) = 0 then return true
            return false
        else if key = "right"
            if fIdx >= resultCount() - 1 or (fIdx mod 6) = 5 then return true
            return false
        end if
        return false
    end if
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
        if resultCount() > 0
            m.inGrid = true
            updateButtons()
            activeGrid().setFocus(true)
        end if
        return true
    else if key = "OK"
        if m.btnIdx = 0
            openSearchKeyboard()
        else if m.btnIdx = 1
            setMode("video")
        else if m.btnIdx = 2
            setMode("music")
        else
            m.query = ""
            runSearch()
        end if
        return true
    end if
    return true
end function
