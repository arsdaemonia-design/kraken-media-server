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
    m.posterBg = m.top.findNode("posterBg")
    m.cornerMask = m.top.findNode("cornerMask")
    m.listKnown = false
    m.inRow = false
    m.wide = false
end sub

' Las colecciones usan la misma tarjeta en apaisado; la lista las recicla entre filas.
sub applyShape(wide as boolean)
    if wide = m.wide then return
    m.wide = wide
    w = 236
    h = 350
    if wide
        w = 330
        h = 190
    end if
    sizeTag = w.ToStr().Trim() + "x" + h.ToStr().Trim()
    ringTag = (w + 8).ToStr().Trim() + "x" + (h + 8).ToStr().Trim()
    m.poster.uri = ""
    m.cornerMask.uri = "pkg:/images/corner_mask_" + sizeTag + ".png"
    m.focusBorder.uri = "pkg:/images/focus_ring_" + ringTag + ".png"
    m.focusBorder.width = w + 8
    m.focusBorder.height = h + 8
    for each n in [m.poster, m.posterBg, m.cornerMask]
        n.width = w
        n.height = h
    end for
    m.poster.loadWidth = w
    m.poster.loadHeight = h
    m.poster.loadDisplayMode = "scaleToFit"
    if wide then m.poster.loadDisplayMode = "scaleToZoom"
    m.titleLbl.width = w
    m.titleLbl.translation = [4, h + 12]
    m.metaLbl.width = w
    m.metaLbl.translation = [4, h + 38]
    m.cardRoot.scaleRotateCenter = [Int((w + 8) / 2), Int((h + 8) / 2)]
end sub

sub onContentChanged()
    c = m.top.itemContent
    if c = invalid then return
    m.inRow = (c.description = "row" or c.description = "wide")
    applyShape(c.description = "wide")
    m.poster.uri = asStr(c.hdposterurl)
    m.titleLbl.text = cleanText(c.title)
    m.metaLbl.text = cleanText(c.shortdescriptionline2)

    badge = cleanText(c.shortdescriptionline1)
    if badge <> ""
        m.badgeLbl.text = badge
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
        w = Int(220 * pct / 100)
        if w < 10 then w = 10
        if w > 220 then w = 220
        m.progFill.width = w
    else
        m.progBg.visible = false
        m.progFill.visible = false
        m.progFill.width = 0
    end if
end sub

sub onFocusChanged()
    if isCardFocused()
        m.cardRoot.scale = [1.05, 1.05]
        m.focusBorder.blendColor = "0xFFFFFFFF"
        m.titleLbl.color = "0xFFFFFFFF"
    else
        m.cardRoot.scale = [1.0, 1.0]
        m.focusBorder.blendColor = "0xFFFFFF00"
        m.titleLbl.color = "0xE2E8F0FF"
    end if
end sub

' La lista avisa cuando gana o pierde el foco: sin él, ninguna tarjeta se resalta.
sub onListFocusChanged()
    m.listKnown = true
    onFocusChanged()
end sub

function isCardFocused() as boolean
    if m.top.focusPercent <= 0.4 then return false
    if m.inRow and m.top.rowFocusPercent <= 0.4 then return false
    if m.listKnown and not m.top.gridHasFocus and not m.top.rowListHasFocus then return false
    return true
end function
