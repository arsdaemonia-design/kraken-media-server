sub init()
    m.listKnown = false
    m.focusBorder = m.top.findNode("focusBorder")
    m.cover = m.top.findNode("cover")
    m.titleLbl = m.top.findNode("titleLbl")
    m.artistLbl = m.top.findNode("artistLbl")
end sub

sub onContentChanged()
    c = m.top.itemContent
    if c = invalid then return
    u = asStr(c.hdposterurl)
    if u <> ""
        m.cover.uri = u
    else
        m.cover.uri = "pkg:/images/music_placeholder.png"
    end if
    m.titleLbl.text = cleanText(c.title)
    m.artistLbl.text = cleanText(c.shortdescriptionline1)
end sub

sub onFocusChanged()
    if m.top.focusPercent > 0.4 and (not m.listKnown or m.top.gridHasFocus)
        m.focusBorder.blendColor = "0xFFFFFFFF"
        m.titleLbl.color = "0xFFFFFFFF"
    else
        m.focusBorder.blendColor = "0xFFFFFF00"
        m.titleLbl.color = "0xE2E8F0FF"
    end if
end sub

sub onListFocusChanged()
    m.listKnown = true
    onFocusChanged()
end sub
