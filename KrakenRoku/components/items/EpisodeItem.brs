sub init()
    m.bg = m.top.findNode("bg")
    m.thumb = m.top.findNode("thumb")
    m.titleLbl = m.top.findNode("titleLbl")
    m.metaLbl = m.top.findNode("metaLbl")
    m.progBg = m.top.findNode("progBg")
    m.progFill = m.top.findNode("progFill")
    m.playTag = m.top.findNode("playTag")
end sub

sub onContentChanged()
    c = m.top.itemContent
    if c = invalid then return
    m.thumb.uri = c.hdposterurl
    m.titleLbl.text = cleanText(c.title)
    m.metaLbl.text = cleanText(c.shortdescriptionline1)
    pct = intVal(c.bookmarkposition)
    if pct > 0
        m.progBg.visible = true
        m.progFill.visible = true
        w = Int(1020 * pct / 100)
        if w < 12 then w = 12
        if w > 1020 then w = 1020
        m.progFill.width = w
        m.playTag.text = "Reanudar"
    else
        m.progBg.visible = false
        m.progFill.visible = false
        m.playTag.text = "Ver"
    end if
end sub

sub onFocusChanged()
    if m.top.focusPercent > 0.4
        m.bg.blendColor = "0xFFFFFFFF"
        m.titleLbl.color = "0x05070BFF"
        m.metaLbl.color = "0x475569FF"
        m.playTag.color = "0x047857FF"
        m.progBg.color = "0x05070B26"
    else
        m.bg.blendColor = "0xFFFFFF12"
        m.titleLbl.color = "0xFFFFFFFF"
        m.metaLbl.color = "0x9CA3AFFF"
        m.playTag.color = "0x34D399FF"
        m.progBg.color = "0xFFFFFF26"
    end if
end sub
