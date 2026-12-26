sub init()
    m.bg = m.top.findNode("bg")
    m.iconImg = m.top.findNode("iconImg")
    m.lbl = m.top.findNode("lbl")
end sub

sub paint()
    if m.top.icon <> "" then m.iconImg.uri = "pkg:/images/" + m.top.icon + ".png"
    m.lbl.text = m.top.label
    if m.top.focused
        m.bg.blendColor = "0xFFFFFFFF"
        m.iconImg.blendColor = "0x05070BFF"
        m.lbl.color = "0xFFFFFFFF"
    else
        m.bg.blendColor = "0x334155CC"
        m.iconImg.blendColor = "0xFFFFFFFF"
        m.lbl.color = "0xCBD5E1FF"
        if m.top.accented then m.iconImg.blendColor = "0x34D399FF"
    end if
end sub
