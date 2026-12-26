sub init()
    m.bg = m.top.findNode("bg")
    m.indicator = m.top.findNode("indicator")
    m.iconImg = m.top.findNode("iconImg")
    m.textLbl = m.top.findNode("textLbl")
    m.isActive = false
    m.isExpanded = false
    m.observedNode = invalid
end sub

sub onContentChanged()
    c = m.top.itemContent
    if m.observedNode <> invalid
        if c = invalid or not m.observedNode.isSameNode(c)
            m.observedNode.unobserveField("description")
            m.observedNode.unobserveField("shortdescriptionline2")
            m.observedNode = invalid
        end if
    end if
    if c = invalid then return
    if m.observedNode = invalid
        m.observedNode = c
        c.observeField("description", "onNodeFieldChanged")
        c.observeField("shortdescriptionline2", "onNodeFieldChanged")
    end if
    syncFromContent()
end sub

sub onNodeFieldChanged()
    syncFromContent()
end sub

sub syncFromContent()
    c = m.top.itemContent
    if c = invalid then return
    m.iconImg.uri = asStr(c.shortdescriptionline1)
    m.textLbl.text = cleanText(c.title)
    m.isActive = (asStr(c.shortdescriptionline2) = "active")
    m.isExpanded = (asStr(c.description) = "expanded")
    updateStyle(m.top.focusPercent > 0.4)
end sub

sub onFocusChanged()
    if m.top.itemContent <> invalid
        m.isExpanded = (asStr(m.top.itemContent.description) = "expanded")
        m.isActive = (asStr(m.top.itemContent.shortdescriptionline2) = "active")
    end if
    updateStyle(m.top.focusPercent > 0.4)
end sub

sub updateStyle(focused as boolean)
    m.indicator.visible = (m.isActive or (focused and not m.isExpanded))
    if not m.isExpanded
        m.bg.blendColor = "0xFFFFFF00"
        m.textLbl.color = "0xCBD5E100"
        if m.isActive
            m.iconImg.blendColor = "0x34D399FF"
        else
            m.iconImg.blendColor = "0x94A3B8FF"
        end if
        return
    end if
    if focused
        m.bg.blendColor = "0xFFFFFFFF"
        m.textLbl.color = "0x05070BFF"
        m.iconImg.blendColor = "0x05070BFF"
    else if m.isActive
        m.bg.blendColor = "0x10B9812E"
        m.textLbl.color = "0xFFFFFFFF"
        m.iconImg.blendColor = "0x34D399FF"
    else
        m.bg.blendColor = "0xFFFFFF00"
        m.textLbl.color = "0xCBD5E1FF"
        m.iconImg.blendColor = "0x94A3B8FF"
    end if
end sub
