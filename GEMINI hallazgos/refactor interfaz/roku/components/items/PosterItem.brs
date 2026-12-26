' PROPUESTA DE REFACTOR — KrakenRoku/components/items/PosterItem.brs
' Mantiene carátula completa 2:3, progreso proporcional y foco limpio.

sub init()
    m.cardRoot = m.top.findNode("cardRoot")
    m.focusBorder = m.top.findNode("focusBorder")
    m.poster = m.top.findNode("poster")
    m.badgeBg = m.top.findNode("badgeBg")
    m.badgeLbl = m.top.findNode("badgeLbl")
    m.progBg = m.top.findNode("progBg")
    m.progFill = m.top.findNode("progFill")
    m.titleLbl = m.top.findNode("titleLbl")
    m.metaLbl = m.top.findNode("metaLbl")
end sub

sub onContentChanged()
    c = m.top.itemContent
    if c = invalid then return

    m.poster.uri = asStr(c.hdposterurl)
    m.titleLbl.text = cleanText(c.title)
    m.metaLbl.text = cleanText(c.shortdescriptionline2)

    badge = cleanText(c.shortdescriptionline1)
    if badge <> ""
        m.badgeLbl.text = UCase(badge)
        m.badgeBg.visible = true
        m.badgeLbl.visible = true
    else
        m.badgeBg.visible = false
        m.badgeLbl.visible = false
    end if

    pct = intVal(c.bookmarkposition)
    if pct > 0 and pct < 98
        m.progBg.visible = true
        m.progFill.visible = true
        w = Int(204 * pct / 100)
        if w < 10 then w = 10
        if w > 204 then w = 204
        m.progFill.width = w
    else
        m.progBg.visible = false
        m.progFill.visible = false
        m.progFill.width = 0
    end if
end sub

sub onFocusChanged()
    focused = (m.top.itemHasFocus = true) or (m.top.focusPercent > 0.4)
    if focused
        m.cardRoot.scale = [1.05, 1.05]
        m.focusBorder.color = "0x34D399FF"
        m.titleLbl.color = "0x34D399FF"
    else
        m.cardRoot.scale = [1.0, 1.0]
        m.focusBorder.color = "0x34D39900"
        m.titleLbl.color = "0xF1F5F9FF"
    end if
end sub
