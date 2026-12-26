sub init()
    m.border = m.top.findNode("border")
    m.bg = m.top.findNode("bg")
    m.lbl = m.top.findNode("lbl")
    m.isActive = false
end sub

sub onContentChanged()
    c = m.top.itemContent
    if c = invalid then return
    m.lbl.text = cleanText(c.title)
    m.isActive = (c.shortdescriptionline1 = "active")
    if c.shortdescriptionline2 = "wide"
        m.bg.uri = "pkg:/images/round_260x50.png"
        m.border.uri = "pkg:/images/round_line_260x50.png"
        m.bg.width = 260
        m.bg.height = 50
        m.border.width = 260
        m.border.height = 50
        m.lbl.width = 244
        m.lbl.height = 50
    else
        m.bg.uri = "pkg:/images/round_168x44.png"
        m.border.uri = "pkg:/images/round_line_168x44.png"
        m.bg.width = 168
        m.bg.height = 44
        m.border.width = 168
        m.border.height = 44
        m.lbl.width = 152
        m.lbl.height = 44
    end if
    updateStyle(m.top.focusPercent > 0.4)
end sub

sub onFocusChanged()
    updateStyle(m.top.focusPercent > 0.4)
end sub

sub updateStyle(focused as boolean)
    if focused
        m.border.blendColor = "0xFFFFFFFF"
        m.bg.blendColor = "0xFFFFFFFF"
        m.lbl.color = "0x05070BFF"
    else if m.isActive
        m.border.blendColor = "0x10B981FF"
        m.bg.blendColor = "0x12382BFF"
        m.lbl.color = "0x34D399FF"
    else
        m.border.blendColor = "0xFFFFFF1F"
        m.bg.blendColor = "0x0F172AC8"
        m.lbl.color = "0xCBD5E1FF"
    end if
end sub
