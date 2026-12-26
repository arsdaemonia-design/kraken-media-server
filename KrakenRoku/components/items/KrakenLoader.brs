sub init()
    m.sea = m.top.findNode("sea")
    m.msgLbl = m.top.findNode("msgLbl")
    m.hintLbl = m.top.findNode("hintLbl")
    m.slowTimer = m.top.findNode("slowTimer")
    m.slowTimer.observeField("fire", "onSlow")
    m.wave = invalid
    m.top.observeField("visible", "onState")
end sub

sub onText()
    m.msgLbl.text = m.top.text
    onState()
end sub

' Solo se anima mientras se ve: con un video en marcha no gasta nada.
sub onState()
    m.hintLbl.visible = false
    m.slowTimer.control = "stop"
    if m.top.visible and not m.top.failed
        if m.wave = invalid then buildTentacles()
        if m.wave.state <> "running" then m.wave.control = "start"
        m.slowTimer.control = "start"
    else if m.wave <> invalid
        m.wave.control = "pause"
    end if
end sub

sub onSlow()
    m.hintLbl.visible = (m.top.visible and not m.top.failed)
end sub

' Cada tramo cuelga del anterior y gira un poco: juntos hacen la onda.
sub buildTentacles()
    m.wave = CreateObject("roSGNode", "Animation")
    m.wave.duration = 5
    m.wave.repeat = true
    m.wave.easeFunction = "linear"
    spots = [{ x: 150, w: 92, dir: -1 }, { x: 560, w: 62, dir: -1 }, { x: 1360, w: 62, dir: 1 }, { x: 1770, w: 92, dir: 1 }]
    for n = 0 to spots.Count() - 1
        sp = spots[n]
        parent = CreateObject("roSGNode", "Group")
        parent.translation = [sp.x, 1100]
        if sp.w < 80 then parent.opacity = 0.5
        m.sea.appendChild(parent)
        w = sp.w
        joint = 0
        for k = 0 to 11
            g = CreateObject("roSGNode", "Group")
            g.id = "t" + n.ToStr().Trim() + "s" + k.ToStr().Trim()
            g.translation = [0, -joint]
            p = CreateObject("roSGNode", "Poster")
            p.uri = "pkg:/images/tentacle_seg.png"
            p.width = w
            p.height = w
            p.translation = [-w / 2, -w * 0.78]
            g.appendChild(p)
            parent.appendChild(g)
            parent = g
            joint = w * 0.54
            w = w * 0.885

            interp = CreateObject("roSGNode", "FloatFieldInterpolator")
            keys = []
            vals = []
            for i = 0 to 12
                keys.Push(i / 12)
                vals.Push(sp.dir * (0.015 + k * 0.022) + (0.04 + k * 0.009) * Sin(6.28318 * i / 12 - k * 0.45 + n * 1.7))
            end for
            interp.key = keys
            interp.keyValue = vals
            interp.fieldToInterp = g.id + ".rotation"
            m.wave.appendChild(interp)
        end for
    end for
    m.top.appendChild(m.wave)
end sub
