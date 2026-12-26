sub init()
    m.focusAnchor = m.top.findNode("focusAnchor")
    m.serverLbl = m.top.findNode("serverLbl")
    m.qrCodeLbl = m.top.findNode("qrCodeLbl")
    m.qrUrlLbl = m.top.findNode("qrUrlLbl")
    m.statusLbl = m.top.findNode("statusLbl")
    m.btnServerBg = m.top.findNode("btnServerBg")
    m.btnServerLbl = m.top.findNode("btnServerLbl")
    m.btnNewCodeBg = m.top.findNode("btnNewCodeBg")
    m.btnNewCodeLbl = m.top.findNode("btnNewCodeLbl")
    m.btnDirectBg = m.top.findNode("btnDirectBg")
    m.btnDirectLbl = m.top.findNode("btnDirectLbl")
    m.pollTimer = m.top.findNode("pollTimer")
    m.pollTimer.observeField("fire", "onPollTimer")

    m.focusIdx = 2
    m.currentCode = ""
    m.pollToken = ""
    m.loginStep = 0
    m.pendingUser = ""
    m.serverLbl.text = m.top.serverUrl
    updateButtons()
end sub

sub onServerChanged()
    m.serverLbl.text = m.top.serverUrl
end sub

sub startPairing()
    m.currentCode = ""
    m.qrCodeLbl.text = "Generando código…"
    m.qrUrlLbl.text = ""
    m.statusLbl.text = "Conectando con " + m.top.serverUrl + "…"
    m.focusIdx = 2
    updateButtons()
    if m.top.visible then m.focusAnchor.setFocus(true)
    runApi("qrInit", { server: m.top.serverUrl })
end sub

sub stopPairing()
    m.pollTimer.control = "stop"
end sub

sub updateButtons()
    if m.focusIdx = 0
        m.btnServerBg.blendColor = "0xFFFFFFFF"
        m.btnServerLbl.color = "0x05070BFF"
    else
        m.btnServerBg.blendColor = "0x1E293BFF"
        m.btnServerLbl.color = "0xFFFFFFFF"
    end if
    if m.focusIdx = 1
        m.btnNewCodeBg.blendColor = "0xFFFFFFFF"
        m.btnNewCodeLbl.color = "0x05070BFF"
    else
        m.btnNewCodeBg.blendColor = "0x1E293BFF"
        m.btnNewCodeLbl.color = "0xFFFFFFFF"
    end if
    if m.focusIdx = 2
        m.btnDirectBg.blendColor = "0xFFFFFFFF"
        m.btnDirectLbl.color = "0x05070BFF"
    else
        m.btnDirectBg.blendColor = "0x10B981FF"
        m.btnDirectLbl.color = "0x05070BFF"
    end if
end sub

sub runApi(action as string, payload as object)
    task = CreateObject("roSGNode", "KrakenApiTask")
    task.action = action
    task.payload = payload
    task.observeField("response", "onApiResponse")
    m.activeTask = task
    task.control = "RUN"
end sub

sub onApiResponse(event as object)
    res = event.getData()
    if res = invalid then return
    act = asStr(res.action)
    if act = "qrInit"
        codeVal = ""
        if boolVal(res.ok)
            if res.data <> invalid then codeVal = asStr(res.data.code)
        end if
        if codeVal <> ""
            m.currentCode = codeVal
            m.pollToken = asStr(res.data.poll_token)
            m.qrCodeLbl.text = "Código: " + m.currentCode
            m.qrUrlLbl.text = m.top.serverUrl + "/tv-verify?code=" + m.currentCode
            m.statusLbl.text = "Abre esa dirección en tu celular o navegador para aprobar esta Roku TV."
            m.pollTimer.control = "start"
        else
            m.qrCodeLbl.text = "Sin conexión"
            m.statusLbl.text = "No se pudo conectar a " + m.top.serverUrl + " (" + asStr(res.error) + "). Verifica que Kraken esté encendido."
        end if
    else if act = "qrPoll"
        if boolVal(res.ok)
            if res.data <> invalid
                okApp = (asStr(res.data.status) = "approved" or boolVal(res.data.approved))
                if okApp
                    print "[KrakenRoku] LoginView approved! Switching to catalog..."
                    m.pollTimer.control = "stop"
                    m.top.authenticated = res.session
                end if
            end if
        end if
    else if act = "login"
        if boolVal(res.ok)
            m.pollTimer.control = "stop"
            m.top.authenticated = res.session
        else
            m.statusLbl.text = "Error de acceso: " + asStr(res.error)
        end if
    end if
end sub

sub onPollTimer()
    if m.currentCode <> ""
        if m.top.visible
            runApi("qrPoll", { server: m.top.serverUrl, code: m.currentCode, poll_token: m.pollToken })
        end if
    end if
end sub

sub openKeyboard(title as string, initial as string, isPassword as boolean, tag as string)
    m.kbSubmitted = false
    m.kbText = ""
    dlg = CreateObject("roSGNode", "StandardKeyboardDialog")
    dlg.title = title
    dlg.text = initial
    dlg.buttons = ["Aceptar", "Cancelar"]
    if isPassword
        dlg.textEditBox.secureMode = true
    end if
    m.kbTag = tag
    dlg.observeField("buttonSelected", "onKeyboardDone")
    dlg.observeField("wasClosed", "onKeyboardClosed")
    m.kbDialog = dlg
    m.top.getScene().dialog = dlg
end sub

sub onKeyboardDone(event as object)
    if m.kbDialog = invalid then return
    btn = intVal(event.getData())
    if btn = 0
        m.kbSubmitted = true
        m.kbText = asStr(m.kbDialog.text).Trim()
    else
        m.kbSubmitted = false
    end if
    m.kbDialog.close = true
end sub

sub onKeyboardClosed()
    m.kbDialog = invalid
    if not m.kbSubmitted
        m.focusAnchor.setFocus(true)
        return
    end if
    m.kbSubmitted = false
    txt = m.kbText
    if m.kbTag = "server"
        if txt <> ""
            if Left(txt, 4) <> "http" then txt = "http://" + txt
            if Right(txt, 1) = "/" then txt = Left(txt, Len(txt) - 1)
            m.top.serverUrl = txt
            startPairing()
        end if
        m.focusAnchor.setFocus(true)
    else if m.kbTag = "user"
        if txt <> ""
            m.pendingUser = txt
            openKeyboard("Contraseña de Kraken", "", true, "pass")
        else
            m.focusAnchor.setFocus(true)
        end if
    else if m.kbTag = "pass"
        m.statusLbl.text = "Iniciando sesión…"
        m.focusAnchor.setFocus(true)
        runApi("login", { server: m.top.serverUrl, identity: m.pendingUser, password: txt })
    end if
end sub

function onKeyEvent(key as string, press as boolean) as boolean
    if not press then return false
    if key = "up"
        m.focusIdx = 0
        updateButtons()
        return true
    else if key = "down"
        if m.focusIdx = 0 then m.focusIdx = 2
        updateButtons()
        return true
    else if key = "left"
        if m.focusIdx = 2 then m.focusIdx = 1
        updateButtons()
        return true
    else if key = "right"
        if m.focusIdx = 1 then m.focusIdx = 2
        updateButtons()
        return true
    else if key = "OK"
        if m.focusIdx = 0
            openKeyboard("URL del servidor Kraken", m.top.serverUrl, false, "server")
        else if m.focusIdx = 1
            startPairing()
        else if m.focusIdx = 2
            openKeyboard("Usuario o correo Kraken", "", false, "user")
        end if
        return true
    end if
    return false
end function
