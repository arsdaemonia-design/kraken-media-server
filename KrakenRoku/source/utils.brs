' Helpers compartidos seguros para Render/Task (sin roUrlTransfer) y protección contra invalid

function asStr(val as dynamic) as string
    if val = invalid then return ""
    t = type(val)
    if t = "roString" or t = "String" then return val
    if t = "roBoolean" or t = "Boolean"
        if val then return "true" else return "false"
    end if
    return Box(val).ToStr().Trim()
end function

function intVal(val as dynamic) as integer
    ' type() cambia de nombre según el firmware (roInt, roInteger, Integer…): se mira la interfaz.
    if val = invalid then return 0
    t = type(val)
    if t = "roInt" or t = "Integer" or t = "roInteger" then return val
    if GetInterface(val, "ifInt") <> invalid then return val
    if GetInterface(val, "ifLongInt") <> invalid then return val
    if GetInterface(val, "ifFloat") <> invalid or GetInterface(val, "ifDouble") <> invalid then return Int(val)
    if GetInterface(val, "ifBoolean") <> invalid
        if val then return 1
        return 0
    end if
    if GetInterface(val, "ifString") <> invalid
        s = val.Trim()
        if s = "" then return 0
        return Int(s.ToFloat())
    end if
    return 0
end function

function numVal(val as dynamic) as float
    if val = invalid then return 0.0
    if GetInterface(val, "ifFloat") <> invalid or GetInterface(val, "ifDouble") <> invalid then return val
    if GetInterface(val, "ifInt") <> invalid or GetInterface(val, "ifLongInt") <> invalid then return val * 1.0
    if GetInterface(val, "ifString") <> invalid
        s = val.Trim()
        if s = "" then return 0.0
        return s.ToFloat()
    end if
    return 0.0
end function

function boolVal(val as dynamic) as boolean
    if val = invalid then return false
    t = type(val)
    if t = "roBoolean" or t = "Boolean" then return val
    if t = "roInt" or t = "Integer" then return (val <> 0)
    if t = "roString" or t = "String"
        low = LCase(val.Trim())
        return (low = "true" or low = "1")
    end if
    return false
end function

function arrCount(val as dynamic) as integer
    if val = invalid then return 0
    t = type(val)
    if t = "roArray" or t = "roList" or t = "roByteArray" then return val.Count()
    return 0
end function

function isHexChar(ch as string) as boolean
    if Len(ch) <> 1 then return false
    c = Asc(ch)
    if c >= 48 and c <= 57 then return true
    if c >= 65 and c <= 70 then return true
    if c >= 97 and c <= 102 then return true
    return false
end function

function encodeSegSafe(seg as string) as string
    if seg = "" then return ""
    if Instr(1, seg, "%") = 0 then return seg.EncodeUriComponent()
    out = ""
    chunk = ""
    n = Len(seg)
    i = 1
    while i <= n
        ch = Mid(seg, i, 1)
        if ch = "%" and i + 2 <= n
            h1 = Mid(seg, i + 1, 1)
            h2 = Mid(seg, i + 2, 1)
            if isHexChar(h1) and isHexChar(h2)
                if chunk <> ""
                    out = out + chunk.EncodeUriComponent()
                    chunk = ""
                end if
                out = out + Mid(seg, i, 3)
                i = i + 3
            else
                chunk = chunk + ch
                i = i + 1
            end if
        else
            chunk = chunk + ch
            i = i + 1
        end if
    end while
    if chunk <> "" then out = out + chunk.EncodeUriComponent()
    return out
end function

function encPath(raw as dynamic) as string
    s = asStr(raw)
    if s = "" then return ""
    parts = s.Split("/")
    out = []
    for each pt in parts
        if pt <> "" then out.Push(encodeSegSafe(pt))
    end for
    return out.Join("/")
end function

function buildSafeUrl(server as string, raw as dynamic, extraQuery = "" as string) as string
    s = asStr(raw)
    if s = "" then return ""

    low = LCase(s)
    origin = ""
    relAndQuery = ""
    if Left(low, 7) = "http://" or Left(low, 8) = "https://"
        schemeEnd = Instr(1, s, "://") + 3
        slashPos = Instr(schemeEnd, s, "/")
        if slashPos > 0
            origin = Left(s, slashPos - 1)
            relAndQuery = Mid(s, slashPos)
        else
            origin = s
            relAndQuery = ""
        end if
    else
        origin = asStr(server)
        while Right(origin, 1) = "/"
            origin = Left(origin, Len(origin) - 1)
        end while
        relAndQuery = s
        if Left(relAndQuery, 1) <> "/" then relAndQuery = "/" + relAndQuery
    end if

    qPos = Instr(1, relAndQuery, "?")
    pathPart = relAndQuery
    queryPart = ""
    if qPos > 0
        pathPart = Left(relAndQuery, qPos - 1)
        queryPart = Mid(relAndQuery, qPos + 1)
    end if

    parts = pathPart.Split("/")
    encParts = []
    for each pt in parts
        if pt <> "" then encParts.Push(encodeSegSafe(pt))
    end for
    safePath = ""
    if encParts.Count() > 0
        safePath = "/" + encParts.Join("/")
    else if relAndQuery <> ""
        safePath = "/"
    end if

    eq = asStr(extraQuery)
    while Left(eq, 1) = "?" or Left(eq, 1) = "&"
        eq = Mid(eq, 2)
    end while

    fullQuery = queryPart
    if eq <> ""
        if fullQuery <> ""
            fullQuery = fullQuery + "&" + eq
        else
            fullQuery = eq
        end if
    end if

    if fullQuery <> "" then return origin + safePath + "?" + fullQuery
    return origin + safePath
end function

function iso3Lang(code as dynamic) as string
    c = LCase(asStr(code))
    if c = "" then return "und"
    if c = "es" or c = "spa" or c = "esl" or c = "lat" or c = "esla" then return "spa"
    if c = "en" or c = "eng" then return "eng"
    if c = "pt" or c = "por" or c = "pb" or c = "pob" then return "por"
    if c = "fr" or c = "fra" or c = "fre" then return "fra"
    if c = "ja" or c = "jp" or c = "jpn" then return "jpn"
    if c = "de" or c = "deu" or c = "ger" then return "deu"
    if c = "it" or c = "ita" then return "ita"
    if c = "ru" or c = "rus" then return "rus"
    if c = "ko" or c = "kor" then return "kor"
    if c = "zh" or c = "zho" or c = "chi" then return "zho"
    if Len(c) = 3 then return c
    return "und"
end function

function cleanText(raw as dynamic) as string
    s = asStr(raw)
    if s = "" then return ""
    out = ""
    n = Len(s)
    for i = 1 to n
        ch = Mid(s, i, 1)
        code = Asc(ch)
        ok = (code >= 32 and code <= 255) or code = 10 or code = 8226 or code = 8211 or code = 8212 or code = 8230 or code = 9733
        if ok then out = out + ch
    end for
    while Instr(1, out, "  ") > 0
        out = out.Replace("  ", " ")
    end while
    return out.Trim()
end function

function normSearch(raw as dynamic) as string
    s = LCase(asStr(raw))
    if s = "" then return ""
    srcAcc = ["á","à","ä","â","ã","é","è","ë","ê","í","ì","ï","î","ó","ò","ö","ô","õ","ú","ù","ü","û","ñ","ç"]
    dstAcc = ["a","a","a","a","a","e","e","e","e","i","i","i","i","o","o","o","o","o","u","u","u","u","n","c"]
    for i = 0 to srcAcc.Count() - 1
        if Instr(1, s, srcAcc[i]) > 0 then s = s.Replace(srcAcc[i], dstAcc[i])
    end for
    punc = [":", "-", "_", ".", ",", "!", "?", "¡", "¿", "(", ")", "[", "]", "'", Chr(34), "/"]
    for each p in punc
        if Instr(1, s, p) > 0 then s = s.Replace(p, " ")
    end for
    while Instr(1, s, "  ") > 0
        s = s.Replace("  ", " ")
    end while
    return s.Trim()
end function

function trimPath(raw as dynamic) as string
    p = asStr(raw).Replace("\", "/").Trim()
    while Right(p, 1) = "/"
        p = Left(p, Len(p) - 1)
    end while
    return p
end function

' Clave con la que el servidor guarda un título en Por ver; las series, por su carpeta raíz.
function watchlistKeyFor(v as object) as string
    if v = invalid then return ""
    p = trimPath(v.path)
    if LCase(asStr(v.kind)) = "series"
        parts = []
        for each seg in p.Split("/")
            if seg <> "" then parts.Push(seg)
        end for
        if parts.Count() >= 3 then return parts[0] + "/" + parts[1] + "/" + parts[2]
    end if
    return p
end function

function metaLineFor(v as object) as string
    parts = []
    if numVal(v.vote_average) > 0 then parts.Push("★ " + Left(asStr(v.vote_average), 3))
    if asStr(v.year) <> "" then parts.Push(asStr(v.year))
    mins = Int(intVal(v.duration_seconds) / 60)
    if LCase(asStr(v.kind)) = "series"
        if intVal(v.season_count) > 1 then parts.Push(intVal(v.season_count).ToStr().Trim() + " temporadas")
        if intVal(v.episode_count) > 0 then parts.Push(intVal(v.episode_count).ToStr().Trim() + " episodios")
    else if mins >= 60
        parts.Push(Int(mins / 60).ToStr().Trim() + " h " + (mins mod 60).ToStr().Trim() + " min")
    else if mins > 0
        parts.Push(mins.ToStr().Trim() + " min")
    end if
    if asStr(v.resolution) <> "" then parts.Push(UCase(asStr(v.resolution)))
    if arrCount(v.genres) > 0
        g = []
        for i = 0 to v.genres.Count() - 1
            if i >= 3 then exit for
            g.Push(cleanText(v.genres[i]))
        end for
        parts.Push(g.Join(", "))
    end if
    return parts.Join("  ·  ")
end function
