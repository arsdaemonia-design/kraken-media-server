sub init()
    m.focusAnchor = m.top.findNode("focusAnchor")
    m.stepLbl = m.top.findNode("stepLbl")
    m.titleLbl = m.top.findNode("titleLbl")
    m.subLbl = m.top.findNode("subLbl")
    m.optGrid = m.top.findNode("optGrid")
    m.resGrid = m.top.findNode("resGrid")
    m.btnBackBg = m.top.findNode("btnBackBg")
    m.btnBackLbl = m.top.findNode("btnBackLbl")
    m.btnNextBg = m.top.findNode("btnNextBg")
    m.btnNextLbl = m.top.findNode("btnNextLbl")

    m.optGrid.observeField("itemSelected", "onOptSelected")
    m.resGrid.observeField("itemSelected", "onResSelected")

    m.step = 1
    m.inFooter = false
    m.footerIdx = 1
    m.picked = { mood: "adrenaline", pace: "balanced", era: "any", kind: "any" }
    m.results = []
end sub

sub resetWizard()
    m.step = 1
    m.inFooter = false
    m.footerIdx = 1
    m.picked = { mood: "adrenaline", pace: "balanced", era: "any", kind: "any" }
    m.results = []
    renderStep()
end sub

function stepOptions() as object
    if m.step = 1
        return [
            { k: "adrenaline", l: "Adrenalina" },
            { k: "chill", l: "Relajado" },
            { k: "mindfuck", l: "Mindfuck" },
            { k: "dark", l: "Oscuro / Tenso" },
            { k: "emotional", l: "Emotivo" },
            { k: "fun", l: "Diversión" }
        ]
    else if m.step = 2
        return [
            { k: "fast", l: "Ágil (< 105m)" },
            { k: "balanced", l: "Equilibrado" },
            { k: "epic", l: "Épico (> 130m)" }
        ]
    else if m.step = 3
        return [
            { k: "any", l: "Cualquier época" },
            { k: "recent", l: "Recientes (2020+)" },
            { k: "modern", l: "2000 – 2019" },
            { k: "classic", l: "Clásicos (< 2000)" }
        ]
    else
        return [
            { k: "any", l: "Películas y Series" },
            { k: "movie", l: "Solo Películas" },
            { k: "series", l: "Solo Series" }
        ]
    end if
end function

function currentStepKey() as string
    if m.step = 1 then return m.picked.mood
    if m.step = 2 then return m.picked.pace
    if m.step = 3 then return m.picked.era
    return m.picked.kind
end function

sub renderStep()
    m.resGrid.visible = false
    m.optGrid.visible = true
    m.stepLbl.text = "SINAPSIS KRAKEN · PASO " + m.step.ToStr().Trim() + " DE 4"
    if m.step = 1
        m.titleLbl.text = "¿Qué energía buscas hoy?"
        m.subLbl.text = "Elige el ánimo principal y presiona Siguiente ->"
        m.btnBackLbl.text = "Cerrar"
    else if m.step = 2
        m.titleLbl.text = "¿Cuánto tiempo o ritmo prefieres?"
        m.subLbl.text = "Ajusta la duración ideal para tu sesión."
        m.btnBackLbl.text = "<- Atrás"
    else if m.step = 3
        m.titleLbl.text = "¿De qué época te apetece?"
        m.subLbl.text = "Combina estrenos recientes o clásicos."
        m.btnBackLbl.text = "<- Atrás"
    else
        m.titleLbl.text = "¿Película o serie?"
        m.subLbl.text = "Último paso antes de calcular tu Match."
        m.btnBackLbl.text = "<- Atrás"
    end if

    if m.step < 4
        m.btnNextLbl.text = "Siguiente ->"
    else
        m.btnNextLbl.text = "Revelar Match ->"
    end if

    cur = currentStepKey()
    opts = stepOptions()
    root = CreateObject("roSGNode", "ContentNode")
    for each o in opts
        n = root.createChild("ContentNode")
        n.title = o.l
        if o.k = cur then n.shortdescriptionline1 = "active"
        n.shortdescriptionline2 = "wide"
    end for
    m.optGrid.content = root
    updateFooter()
    if not m.inFooter then m.optGrid.setFocus(true)
end sub

sub onOptSelected(event as object)
    idx = intVal(event.getData())
    opts = stepOptions()
    if idx < 0 or idx >= opts.Count() then return
    k = opts[idx].k
    if m.step = 1 then m.picked.mood = k
    if m.step = 2 then m.picked.pace = k
    if m.step = 3 then m.picked.era = k
    if m.step = 4 then m.picked.kind = k
    renderStep()
    m.optGrid.jumpToItem = idx
end sub

sub fetchMatch()
    m.step = 5
    m.optGrid.visible = false
    m.resGrid.visible = false
    m.inFooter = true
    m.footerIdx = 0
    m.focusAnchor.setFocus(true)
    updateFooter()
    m.stepLbl.text = "SINAPSIS KRAKEN · CALCULANDO"
    m.titleLbl.text = "Buscando tu mejor Match…"
    m.subLbl.text = "Analizando afinidad en tu servidor Kraken."
    m.btnBackLbl.text = "<- Ajustar"
    m.btnNextLbl.text = "Cerrar"

    fmts = []
    if m.picked.pace = "fast" then fmts.Push("short")
    if m.picked.pace = "epic" then fmts.Push("epic")
    if m.picked.kind <> "any" then fmts.Push(m.picked.kind)
    affs = []
    if m.picked.era = "recent" then affs.Push("recent")
    if m.picked.era = "classic" then affs.Push("retro")

    task = CreateObject("roSGNode", "KrakenApiTask")
    task.action = "synapse"
    task.payload = { vibe: [m.picked.mood], format: fmts, affinity: affs, kidMode: m.top.kidMode }
    task.observeField("response", "onSynapseResult")
    m.synTask = task
    task.control = "RUN"
end sub

sub onSynapseResult(event as object)
    res = event.getData()
    m.results = []
    if res <> invalid
        if boolVal(res.ok)
            if res.data <> invalid
                arr = res.data.results
                if arr = invalid then arr = res.data.matches
                if arrCount(arr) > 0
                    for each mItem in arr
                        if mItem <> invalid
                            if mItem.video <> invalid
                                m.results.Push(mItem.video)
                            else
                                m.results.Push(mItem)
                            end if
                        end if
                    end for
                end if
            end if
        end if
    end if

    if m.results.Count() = 0
        m.stepLbl.text = "SIN RESULTADOS"
        m.titleLbl.text = "No hubo coincidencias exactas"
        m.subLbl.text = "Prueba cambiando la época o el ritmo."
        return
    end if

    topResults = []
    for i = 0 to m.results.Count() - 1
        if i >= 4 then exit for
        topResults.Push(m.results[i])
    end for
    m.results = topResults

    m.stepLbl.text = "MATCH SINÁPTICO · " + m.results.Count().ToStr().Trim() + " RECOMENDACIONES"
    m.titleLbl.text = cleanText(m.results[0].title)
    m.subLbl.text = "Selecciona un título para ver su ficha o reproducirlo."

    root = CreateObject("roSGNode", "ContentNode")
    for i = 0 to m.results.Count() - 1
        it = m.results[i]
        node = root.createChild("ContentNode")
        node.title = cleanText(it.title)
        p = asStr(it.poster)
        if p = "" then p = asStr(it.path)
        if p <> ""
            node.hdposterurl = buildSafeUrl(m.top.serverUrl, "/api/tv/poster/" + p, "hd=1")
        end if
        if asStr(it.kind) = "series"
            node.shortdescriptionline1 = "SERIE"
        else if numVal(it.vote_average) > 0
            node.shortdescriptionline1 = "★ " + Left(asStr(it.vote_average), 3)
        end if
        if asStr(it.year) <> "" then node.shortdescriptionline2 = asStr(it.year)
    end for
    m.resGrid.content = root
    m.resGrid.visible = true
    m.inFooter = false
    updateFooter()
    m.resGrid.setFocus(true)
end sub

sub onResSelected(event as object)
    idx = event.getData()
    if idx < 0 or idx >= m.results.Count() then return
    m.top.itemPicked = m.results[idx]
end sub

sub updateFooter()
    if m.inFooter and m.footerIdx = 0
        m.btnBackBg.color = "0xFFFFFFFF"
        m.btnBackLbl.color = "0x05070BFF"
    else
        m.btnBackBg.color = "0x1E293BFF"
        m.btnBackLbl.color = "0xFFFFFFFF"
    end if
    if m.inFooter and m.footerIdx = 1
        m.btnNextBg.color = "0xFFFFFFFF"
        m.btnNextLbl.color = "0x05070BFF"
    else
        m.btnNextBg.color = "0x10B981FF"
        m.btnNextLbl.color = "0x05070BFF"
    end if
end sub

function onKeyEvent(key as string, press as boolean) as boolean
    if not press then return false
    if key = "back"
        m.top.closeRequested = true
        return true
    end if

    if not m.inFooter
        if m.step <= 4
            opts = stepOptions()
            oIdx = intVal(m.optGrid.itemFocused)
            if key = "up"
                if oIdx < 4 then return true
                return false
            else if key = "down"
                if opts.Count() <= 4 or oIdx >= 4
                    m.inFooter = true
                    m.footerIdx = 1
                    m.focusAnchor.setFocus(true)
                    updateFooter()
                    return true
                end if
                return false
            else if key = "left"
                if (oIdx mod 4) = 0 then return true
                return false
            else if key = "right"
                if oIdx >= opts.Count() - 1 or (oIdx mod 4) = 3 then return true
                return false
            end if
        else if m.resGrid.visible
            rIdx = intVal(m.resGrid.itemFocused)
            if key = "up" then return true
            if key = "left" and rIdx <= 0 then return true
            if key = "right" and rIdx >= m.results.Count() - 1 then return true
            if key = "down"
                m.inFooter = true
                m.footerIdx = 1
                m.focusAnchor.setFocus(true)
                updateFooter()
                return true
            end if
        end if
        return false
    end if

    if key = "up"
        if m.step <= 4
            m.inFooter = false
            updateFooter()
            m.optGrid.setFocus(true)
        else if m.resGrid.visible
            m.inFooter = false
            updateFooter()
            m.resGrid.setFocus(true)
        end if
        return true
    else if key = "down"
        return true
    else if key = "left"
        if m.footerIdx = 1
            m.footerIdx = 0
            updateFooter()
        end if
        return true
    else if key = "right"
        if m.footerIdx = 0
            m.footerIdx = 1
            updateFooter()
        end if
        return true
    else if key = "OK"
        if m.footerIdx = 0
            if m.step <= 1
                m.top.closeRequested = true
            else if m.step = 5
                m.step = 4
                m.inFooter = false
                renderStep()
            else
                m.step = m.step - 1
                m.inFooter = false
                renderStep()
            end if
        else
            if m.step < 4
                m.step = m.step + 1
                m.inFooter = false
                renderStep()
            else if m.step = 4
                fetchMatch()
            else
                m.top.closeRequested = true
            end if
        end if
        return true
    end if
    return false
end function
