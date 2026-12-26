sub init()
    m.focusAnchor = m.top.findNode("focusAnchor")
    m.stepLbl = m.top.findNode("stepLbl")
    m.titleLbl = m.top.findNode("titleLbl")
    m.subLbl = m.top.findNode("subLbl")
    m.optGrid = m.top.findNode("optGrid")
    m.resGrid = m.top.findNode("resGrid")
    m.footerGrp = m.top.findNode("footerGrp")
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
            { k: "adrenaline", l: "Acción" },
            { k: "laugh", l: "Ligera y divertida" },
            { k: "mind", l: "Ciencia ficción" },
            { k: "dark", l: "Oscura y tensa" },
            { k: "emotion", l: "Drama y emoción" },
            { k: "doc", l: "Documental" }
        ]
    else if m.step = 2
        return [
            { k: "fast", l: "Menos de 95 min" },
            { k: "balanced", l: "Me da igual" },
            { k: "epic", l: "Más de 2 horas" }
        ]
    else if m.step = 3
        return [
            { k: "any", l: "Cualquier época" },
            { k: "recent", l: "De 2020 en adelante" },
            { k: "classic", l: "Antes de 2005" }
        ]
    else
        return [
            { k: "any", l: "Películas y series" },
            { k: "movie", l: "Solo películas" },
            { k: "series", l: "Solo series" }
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
    m.footerGrp.translation = [120, 590]
    m.stepLbl.text = "Sinapsis  ·  " + m.step.ToStr().Trim() + " de 4"
    if m.step = 1
        m.titleLbl.text = "¿Qué te apetece ver?"
        m.subLbl.text = "Elige una opción y pulsa Siguiente."
        m.btnBackLbl.text = "Cerrar"
    else if m.step = 2
        m.titleLbl.text = "¿Cuánto tiempo tienes?"
        m.subLbl.text = "Duración del título."
        m.btnBackLbl.text = "Atrás"
    else if m.step = 3
        m.titleLbl.text = "¿De qué época te apetece?"
        m.subLbl.text = "Estrenos recientes o clásicos."
        m.btnBackLbl.text = "Atrás"
    else
        m.titleLbl.text = "¿Película o serie?"
        m.subLbl.text = "Último paso antes de la recomendación."
        m.btnBackLbl.text = "Atrás"
    end if

    if m.step < 4
        m.btnNextLbl.text = "Siguiente"
    else
        m.btnNextLbl.text = "Ver recomendaciones"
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
    m.stepLbl.text = "Sinapsis"
    m.titleLbl.text = "Buscando en tu biblioteca…"
    m.subLbl.text = ""
    m.btnBackLbl.text = "Ajustar"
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
    ' Si se volvió a los pasos mientras buscaba, la respuesta ya no aplica.
    if m.step <> 5 or m.synTask = invalid or not m.synTask.isSameNode(event.getRoSGNode()) then return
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
        m.stepLbl.text = "Sinapsis"
        m.titleLbl.text = "Sin resultados"
        m.subLbl.text = "Prueba con otra época o duración."
        return
    end if

    topResults = []
    for i = 0 to m.results.Count() - 1
        if i >= 4 then exit for
        topResults.Push(m.results[i])
    end for
    m.results = topResults

    m.stepLbl.text = "Sinapsis  ·  recomendado para ti"
    m.titleLbl.text = cleanText(m.results[0].title)
    m.subLbl.text = "Elige un título para ver su ficha."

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
    m.footerGrp.translation = [120, 860]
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
        m.btnBackBg.blendColor = "0xFFFFFFFF"
        m.btnBackLbl.color = "0x05070BFF"
    else
        m.btnBackBg.blendColor = "0xFFFFFF1F"
        m.btnBackLbl.color = "0xFFFFFFFF"
    end if
    if m.inFooter and m.footerIdx = 1
        m.btnNextBg.blendColor = "0xFFFFFFFF"
        m.btnNextLbl.color = "0x05070BFF"
    else
        m.btnNextBg.blendColor = "0x10B981FF"
        m.btnNextLbl.color = "0x05070BFF"
    end if
end sub

function onKeyEvent(key as string, press as boolean) as boolean
    if not press then return false
    if key = "back"
        if m.step <= 1
            m.top.closeRequested = true
        else
            m.step = m.step - 1
            m.inFooter = false
            renderStep()
        end if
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
