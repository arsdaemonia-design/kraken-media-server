sub init()
    m.top.functionName = "execute"
end sub

function getSessionFromRegistry() as object
    sec = CreateObject("roRegistrySection", "kraken_tv")
    srv = asStr(sec.Read("server"))
    if srv = ""
        srv = "http://192.168.68.61:7777"
    end if
    subSz = asStr(sec.Read("sub_size"))
    if subSz = "" then subSz = "normal"
    subSt = asStr(sec.Read("sub_style"))
    if subSt = "" then subSt = "box"
    subPr = asStr(sec.Read("sub_pref"))
    return {
        server: srv,
        token: asStr(sec.Read("token")),
        email: asStr(sec.Read("email")),
        master_pin: asStr(sec.Read("master_pin")),
        sub_size: subSz,
        sub_style: subSt,
        sub_pref: subPr
    }
end function

sub saveToRegistry(key as string, value as string)
    sec = CreateObject("roRegistrySection", "kraken_tv")
    if value = ""
        sec.Delete(key)
    else
        sec.Write(key, value)
    end if
    sec.Flush()
end sub

function urlEncode(value as dynamic) as string
    return asStr(value).EncodeUriComponent()
end function

function subTimeToMs(hStr as string, mStr as string, sStr as string, msStr as string) as integer
    h = hStr
    if Right(h, 1) = ":" then h = Left(h, Len(h) - 1)
    hrs = 0
    if h <> "" then hrs = Int(Val(h))
    mins = Int(Val(mStr))
    secs = Int(Val(sStr))
    msPad = Left(msStr + "00", 3)
    ms = Int(Val(msPad))
    return (hrs * 3600 + mins * 60 + secs) * 1000 + ms
end function

function parseSubtitleCues(rawText as string) as object
    cues = []
    s = asStr(rawText)
    if s = "" then return cues
    s = s.Replace(Chr(13) + Chr(10), Chr(10)).Replace(Chr(13), Chr(10))
    if Len(s) > 0
        if Left(s, 1) = Chr(65279) then s = Mid(s, 2)
    end if

    if Instr(1, s, "[Events]") > 0 and Instr(1, s, "Dialogue:") > 0
        rxAss = CreateObject("roRegex", "^(\d+):(\d{2}):(\d{2})[.,](\d{1,3})$", "")
        rxAssTags = CreateObject("roRegex", "\{[^}]*\}", "")
        rxAssNl = CreateObject("roRegex", "\\[Nn]", "")
        lines = s.Split(Chr(10))
        for each ln in lines
            if Left(ln, 9) = "Dialogue:"
                fields = Mid(ln, 10).Split(",")
                if fields.Count() > 9
                    mtS = rxAss.Match(fields[1].Trim())
                    mtE = rxAss.Match(fields[2].Trim())
                    if mtS.Count() >= 5 and mtE.Count() >= 5
                        rest = []
                        for i = 9 to fields.Count() - 1
                            rest.Push(fields[i])
                        end for
                        bodyRaw = rxAssNl.ReplaceAll(rxAssTags.ReplaceAll(rest.Join(","), ""), Chr(10))
                        cleanLines = []
                        for each bLn in bodyRaw.Split(Chr(10))
                            cl = cleanText(bLn)
                            if cl <> "" then cleanLines.Push(cl)
                            if cleanLines.Count() >= 3 then exit for
                        end for
                        if cleanLines.Count() > 0
                            stMs = subTimeToMs(mtS[1], mtS[2], mtS[3], mtS[4])
                            enMs = subTimeToMs(mtE[1], mtE[2], mtE[3], mtE[4])
                            if enMs > stMs
                                cues.Push({ s: stMs, e: enMs, t: cleanLines.Join(Chr(10)) })
                            end if
                        end if
                    end if
                end if
            end if
        end for
        return cues
    end if

    rxTime = CreateObject("roRegex", "((?:\d+:)?)(\d{1,2}):(\d{2})[,.](\d{1,3})\s*-->\s*((?:\d+:)?)(\d{1,2}):(\d{2})[,.](\d{1,3})", "")
    rxTags = CreateObject("roRegex", "<[^>]+>|\{\\[^}]*\}", "")
    blocks = CreateObject("roRegex", "\n{2,}", "").Split(s)
    for each blk in blocks
        lines = blk.Split(Chr(10))
        for at = 0 to lines.Count() - 1
            mt = rxTime.Match(lines[at])
            if mt.Count() >= 9
                cleanLines = []
                for i = at + 1 to lines.Count() - 1
                    stripped = rxTags.ReplaceAll(lines[i], "")
                    cl = cleanText(stripped)
                    if cl <> "" then cleanLines.Push(cl)
                    if cleanLines.Count() >= 3 then exit for
                end for
                if cleanLines.Count() > 0
                    stMs = subTimeToMs(mt[1], mt[2], mt[3], mt[4])
                    enMs = subTimeToMs(mt[5], mt[6], mt[7], mt[8])
                    if enMs > stMs
                        cues.Push({ s: stMs, e: enMs, t: cleanLines.Join(Chr(10)) })
                    end if
                end if
                exit for
            end if
        end for
    end for
    return cues
end function

' Tarjeta de una colección con los mismos campos que un título, para usar las mismas filas.
function collectionCard(col as object, server as string) as object
    n = intVal(col.count)
    meta = n.ToStr().Trim() + " títulos"
    if n = 1 then meta = "1 título"
    base = slimVideoItem({ poster: col.poster, backdrop: col.backdrop, path: "", kind: "collection" }, server)
    art = base.backdrop_url
    if Left(art, 32) = "https://image.tmdb.org/t/p/w780/" then art = "https://image.tmdb.org/t/p/w300/" + Mid(art, 33)
    if asStr(col.flag) <> "" then art = buildSafeUrl(server, asStr(col.flag))
    return {
        id: asStr(col.id),
        path: "",
        kind: "collection",
        title: asStr(col.title),
        poster_url: art,
        backdrop_url: base.backdrop_url,
        overview: "",
        badge_line: "",
        meta_line: meta
    }
end function

function slimVideoItem(v as object, server as string) as object
    p = asStr(v.poster)
    if p = "" then p = asStr(v.path)
    posterUrl = ""
    posterHdUrl = ""
    if p <> ""
        posterUrl = buildSafeUrl(server, "/api/tv/poster/" + p)
        posterHdUrl = posterUrl + "?hd=1"
    end if

    bd = asStr(v.backdrop)
    backdropUrl = posterHdUrl
    if Left(bd, 4) = "http"
        backdropUrl = buildSafeUrl(server, bd)
    else if Left(bd, 1) = "/"
        backdropUrl = "https://image.tmdb.org/t/p/w780" + bd
    end if

    yr = asStr(v.year)
    cleanGenres = []
    if arrCount(v.genres) > 0
        for each g in v.genres
            cg = cleanText(g)
            if cg <> "" then cleanGenres.Push(cg)
        end for
    end if

    metaLine = yr
    if cleanGenres.Count() > 0
        if metaLine <> "" then metaLine = metaLine + " · "
        metaLine = metaLine + cleanGenres[0]
    end if

    ratingNum = numVal(v.vote_average)
    badgeLine = ""
    if asStr(v.kind) = "series"
        badgeLine = "SERIE"
    else if ratingNum > 0
        badgeLine = "★ " + Left(asStr(v.vote_average), 3)
    else if yr <> ""
        badgeLine = yr
    end if

    progSec = intVal(v.progress_seconds)
    durSec = intVal(v.duration_seconds)
    pct = 0
    if progSec > 0
        if durSec > 0
            pct = Int((progSec * 100) / durSec)
            if pct < 5 then pct = 5
            if pct > 100 then pct = 100
            ' Terminado: conserva la barra llena, pero vuelve a empezar desde el principio.
            if durSec > 60 and progSec >= durSec * 0.93 then progSec = 0
        end if
    end if

    ov = cleanText(v.overview)
    if Len(ov) > 320 then ov = Left(ov, 317) + "..."
    castStr = cleanText(v.cast)
    if Len(castStr) > 140 then castStr = Left(castStr, 137) + "..."

    return {
        id: intVal(v.id),
        tmdb_id: intVal(v.tmdb_id),
        title: cleanText(v.title),
        path: asStr(v.path),
        kind: asStr(v.kind),
        episode_count: intVal(v.episode_count),
        season_count: intVal(v.season_count),
        series_path: asStr(v.series_path),
        year: yr,
        genres: cleanGenres,
        country: asStr(v.country),
        vote_average: ratingNum,
        resolution: asStr(v.resolution),
        duration_seconds: durSec,
        progress_seconds: progSec,
        collection_name: cleanText(v.collection_name),
        director: cleanText(v.director),
        cast: castStr,
        overview: ov,
        poster: p,
        poster_url: posterUrl,
        poster_hd_url: posterHdUrl,
        backdrop_url: backdropUrl,
        meta_line: metaLine,
        badge_line: badgeLine,
        progress_pct: pct
    }
end function

function slimRoom(r as object) as object
    return {
        id: asStr(r.room_id),
        code: asStr(r.room_code),
        hostSid: asStr(r.host_sid),
        hostName: asStr(r.host_name),
        title: asStr(r.title),
        path: asStr(r.path),
        mediaId: intVal(r.media_id),
        hlsSid: asStr(r.hls_sid),
        quality: asStr(r.quality),
        audio: intVal(r.audio_track),
        hostOnly: boolVal(r.host_only_control),
        playing: boolVal(r.is_playing),
        time: intVal(r.current_time),
        count: arrCount(r.members)
    }
end function

function makeSid() as string
    dt = CreateObject("roDateTime")
    r = Int(Rnd(0) * 899999 + 100000)
    return "roku_" + dt.AsSeconds().ToStr().Trim() + "_" + r.ToStr().Trim()
end function

function httpCall(method as string, url as string, body as string, session as object, timeoutMs = 12000 as integer) as object
    xfer = CreateObject("roUrlTransfer")
    port = CreateObject("roMessagePort")
    xfer.SetMessagePort(port)
    xfer.SetUrl(url)
    xfer.SetCertificatesFile("common:/certs/ca-bundle.crt")
    xfer.InitClientCertificates()
    xfer.RetainBodyOnError(true)
    xfer.AddHeader("Accept", "application/json, text/plain, */*")
    if method = "POST"
        xfer.AddHeader("Content-Type", "application/json")
    end if
    tok = asStr(session.token)
    if tok <> ""
        xfer.AddHeader("Authorization", "Bearer " + tok)
    end if
    pin = asStr(session.master_pin)
    if pin <> ""
        xfer.AddHeader("X-Master-Pin", pin)
    end if

    started = false
    if method = "POST"
        started = xfer.AsyncPostFromString(body)
    else
        started = xfer.AsyncGetToString()
    end if
    if not started
        return { ok: false, code: 0, error: "No se pudo iniciar conexión con " + url }
    end if

    msg = wait(timeoutMs, port)
    if type(msg) = "roUrlEvent"
        code = msg.GetResponseCode()
        text = asStr(msg.GetString())
        parsed = invalid
        if text <> ""
            tTrim = Left(text.Trim(), 1)
            if tTrim = "{" or tTrim = "["
                parsed = ParseJson(text)
            end if
        end if
        if code >= 200 and code < 300
            return { ok: true, code: code, json: parsed, body: text }
        end if
        errMsg = "HTTP " + code.ToStr().Trim()
        if parsed <> invalid
            if asStr(parsed.error) <> "" then errMsg = asStr(parsed.error)
        else
            fr = asStr(msg.GetFailureReason())
            if fr <> "" then errMsg = fr
        end if
        return { ok: false, code: code, json: parsed, body: text, error: errMsg }
    end if
    xfer.AsyncCancel()
    return { ok: false, code: 0, error: "Tiempo de espera agotado conectando al servidor" }
end function

sub execute()
    act = asStr(m.top.action)
    p = m.top.payload
    if p = invalid then p = {}
    sess = getSessionFromRegistry()

    if act = "loadSession"
        m.top.response = { ok: true, action: act, session: sess }
        return
    else if act = "saveServer"
        srv = asStr(p.server).Trim()
        if Right(srv, 1) = "/" then srv = Left(srv, Len(srv) - 1)
        saveToRegistry("server", srv)
        m.top.response = { ok: true, action: act, server: srv }
        return
    else if act = "savePin"
        saveToRegistry("master_pin", asStr(p.pin))
        m.top.response = { ok: true, action: act, master_pin: asStr(p.pin) }
        return
    else if act = "saveSubPrefs"
        if asStr(p.subSize) <> "" then saveToRegistry("sub_size", asStr(p.subSize))
        if asStr(p.subStyle) <> "" then saveToRegistry("sub_style", asStr(p.subStyle))
        if p.subPref <> invalid then saveToRegistry("sub_pref", asStr(p.subPref))
        m.top.response = { ok: true, action: act }
        return
    else if act = "logout"
        saveToRegistry("token", "")
        saveToRegistry("email", "")
        m.top.response = { ok: true, action: act }
        return
    else if act = "login"
        srv = asStr(p.server).Trim()
        if Right(srv, 1) = "/" then srv = Left(srv, Len(srv) - 1)
        ident = asStr(p.identity).Trim()
        email = ident
        username = ""
        if Instr(1, ident, "@") = 0
            email = LCase(ident).Replace(" ", "_") + "@kraken.local"
            username = ident
        end if
        body = FormatJson({ email: email, username: username, password: asStr(p.password) })
        res = httpCall("POST", srv + "/api/auth/login", body, sess, 10000)
        loginOk = false
        if res.ok and res.json <> invalid
            if asStr(res.json.token) <> "" then loginOk = true
        end if
        if loginOk
            saveToRegistry("server", srv)
            saveToRegistry("token", asStr(res.json.token))
            userEmail = email
            if res.json.user <> invalid
                if asStr(res.json.user.email) <> "" then userEmail = asStr(res.json.user.email)
            end if
            saveToRegistry("email", userEmail)
            m.top.response = { ok: true, action: act, session: getSessionFromRegistry() }
        else
            m.top.response = { ok: false, action: act, error: asStr(res.error) }
        end if
        return
    else if act = "qrInit"
        srv = asStr(p.server).Trim()
        if Right(srv, 1) = "/" then srv = Left(srv, Len(srv) - 1)
        saveToRegistry("server", srv)
        res = httpCall("POST", srv + "/api/tv/qr/init", "{}", sess, 8000)
        if res.ok and res.json <> invalid
            m.top.response = { ok: true, action: act, data: res.json, server: srv }
        else
            m.top.response = { ok: false, action: act, error: asStr(res.error) }
        end if
        return
    else if act = "qrPoll"
        srv = asStr(p.server).Trim()
        if Right(srv, 1) = "/" then srv = Left(srv, Len(srv) - 1)
        pollUrl = srv + "/api/tv/qr/poll?code=" + urlEncode(p.code)
        ptok = asStr(p.poll_token)
        if ptok <> "" then pollUrl = pollUrl + "&poll_token=" + urlEncode(ptok)
        res = httpCall("GET", pollUrl, "", sess, 6000)
        if res.ok and res.json <> invalid
            isApproved = (asStr(res.json.status) = "approved" or boolVal(res.json.approved))
            tokVal = asStr(res.json.token)
            if isApproved and tokVal <> ""
                saveToRegistry("server", srv)
                saveToRegistry("token", tokVal)
                saveToRegistry("email", asStr(res.json.email))
            end if
            m.top.response = { ok: true, action: act, data: res.json, session: getSessionFromRegistry() }
        else
            m.top.response = { ok: false, action: act, error: asStr(res.error) }
        end if
        return
    else if act = "loadCatalogPage"
        offset = intVal(p.offset)
        kidQ = ""
        if boolVal(p.kidMode) then kidQ = "&kid=1"
        libUrl = sess.server + "/api/tv/library?offset=" + offset.ToStr().Trim() + "&limit=60" + kidQ
        libRes = httpCall("GET", libUrl, "", sess, 15000)
        if not libRes.ok
            print "[KrakenTask] loadCatalogPage offset="; offset; " FAIL: "; asStr(libRes.error)
            m.top.response = { ok: false, action: act, offset: offset, code: intVal(libRes.code), error: asStr(libRes.error) }
            return
        end if
        j = libRes.json
        if j = invalid
            m.top.response = { ok: false, action: act, offset: offset, error: "JSON inválido" }
            return
        end if
        slimItems = []
        if arrCount(j.items) > 0
            for each rawItem in j.items
                slimItems.Push(slimVideoItem(rawItem, sess.server))
            end for
        end if
        genresList = []
        countriesList = []
        if arrCount(j.genres) > 0 then genresList = j.genres
        if arrCount(j.countries) > 0 then countriesList = j.countries
        totalCount = intVal(j.total)

        cwItems = []
        wlKeys = []
        if offset = 0
            cwSuffix = ""
            if boolVal(p.kidMode) then cwSuffix = "?kid=1"
            cwRes = httpCall("GET", sess.server + "/api/tv/continue-watching" + cwSuffix, "", sess, 8000)
            if cwRes.ok and cwRes.json <> invalid
                if arrCount(cwRes.json.items) > 0
                    for each cItem in cwRes.json.items
                        cwItems.Push(slimVideoItem(cItem, sess.server))
                    end for
                end if
            end if
            wlRes = httpCall("GET", sess.server + "/api/tv/watchlist", "", sess, 6000)
            if wlRes.ok and wlRes.json <> invalid and arrCount(wlRes.json.keys) > 0
                wlKeys = wlRes.json.keys
            end if
        end if

        print "[KrakenTask] loadCatalogPage offset="; offset; " items="; slimItems.Count(); " total="; totalCount; " next="; j.next_offset
        m.top.response = {
            ok: true,
            action: act,
            offset: offset,
            next_offset: j.next_offset,
            total: totalCount,
            items: slimItems,
            genres: genresList,
            countries: countriesList,
            continueWatching: cwItems,
            watchlistKeys: wlKeys,
            server: sess.server,
            token: sess.token
        }
        return
    else if act = "loadRemainingCatalog"
        curOff = intVal(p.startOffset)
        if curOff <= 0 then curOff = 60
        kidQ = ""
        if boolVal(p.kidMode) then kidQ = "&kid=1"
        allMore = []
        totalCount = 0
        pagesFetched = 0
        while pagesFetched < 25
            libUrl = sess.server + "/api/tv/library?offset=" + curOff.ToStr().Trim() + "&limit=500" + kidQ
            libRes = httpCall("GET", libUrl, "", sess, 15000)
            if not libRes.ok or libRes.json = invalid then exit while
            rj = libRes.json
            if intVal(rj.total) > totalCount then totalCount = intVal(rj.total)
            if arrCount(rj.items) > 0
                for each rawItem in rj.items
                    allMore.Push(slimVideoItem(rawItem, sess.server))
                end for
            end if
            if rj.next_offset = invalid then exit while
            nextInt = intVal(rj.next_offset)
            if nextInt <= curOff then exit while
            curOff = nextInt
            pagesFetched = pagesFetched + 1
        end while
        print "[KrakenTask] loadRemainingCatalog loaded="; allMore.Count(); " total="; totalCount
        m.top.response = {
            ok: true,
            action: act,
            items: allMore,
            total: totalCount
        }
        return
    else if act = "radarPing"
        isPl = "false"
        if boolVal(p.isPlaying) then isPl = "true"
        devName = asStr(p.deviceName)
        if devName = "" then devName = "Roku TV"
        rUrl = sess.server + "/status?sid=" + urlEncode(p.sid)
        rUrl = rUrl + "&device_name=" + urlEncode(devName)
        rUrl = rUrl + "&device_type=tv&is_speaker=false"
        rUrl = rUrl + "&is_playing=" + isPl
        rUrl = rUrl + "&song=" + urlEncode(p.song)
        rUrl = rUrl + "&artist=" + urlEncode(p.artist)
        rUrl = rUrl + "&path=" + urlEncode(p.path)
        rUrl = rUrl + "&time=" + intVal(p.timeSec).ToStr().Trim()
        rUrl = rUrl + "&duration=" + intVal(p.durationSec).ToStr().Trim()
        rUrl = rUrl + "&library_mode=" + urlEncode(p.libraryMode)
        rUrl = rUrl + "&media_type=" + urlEncode(p.mediaType)
        rRes = httpCall("GET", rUrl, "", sess, 4000)
        rooms = []
        syncs = []
        cmds = []
        if rRes.ok and rRes.json <> invalid
            if arrCount(rRes.json.watch_party_rooms) > 0
                for each r in rRes.json.watch_party_rooms
                    rooms.Push(slimRoom(r))
                end for
            end if
            if arrCount(rRes.json.remote_commands) > 0
                for each cmd in rRes.json.remote_commands
                    a = asStr(cmd.action)
                    if Left(a, 17) = "watch_party_sync_"
                        sj = ParseJson(Mid(a, 18))
                        if sj <> invalid then syncs.Push({ roomId: asStr(sj.room_id), act: asStr(sj.action), time: intVal(sj.time), playing: sj.is_playing })
                    else if a <> "" and Left(a, 12) <> "watch_party_"
                        cmds.Push({ action: a, from: asStr(cmd.from_name) })
                    end if
                end for
            end if
        end if
        m.top.response = { ok: boolVal(rRes.ok), action: act, code: intVal(rRes.code), rooms: rooms, syncs: syncs, cmds: cmds }
        return
    else if act = "joinRoom"
        jb = { sid: asStr(p.sid), name: asStr(p.name) }
        if asStr(p.roomId) <> "" then jb["room_id"] = asStr(p.roomId)
        if asStr(p.code) <> "" then jb["room_code"] = asStr(p.code)
        res = httpCall("POST", sess.server + "/api/watch-party/join", FormatJson(jb), sess, 8000)
        if res.ok and res.json <> invalid and res.json.room <> invalid
            m.top.response = { ok: true, action: act, room: slimRoom(res.json.room) }
        else
            m.top.response = { ok: false, action: act, error: asStr(res.error) }
        end if
        return
    else if act = "leaveRoom"
        res = httpCall("POST", sess.server + "/api/watch-party/leave", FormatJson({ sid: asStr(p.sid), room_id: asStr(p.roomId) }), sess, 5000)
        m.top.response = { ok: res.ok, action: act }
        return
    else if act = "roomSync"
        res = httpCall("POST", sess.server + "/api/watch-party/control", FormatJson({ sid: asStr(p.sid), room_id: asStr(p.roomId), kind: "sync", action: asStr(p.act), time: intVal(p.time) }), sess, 5000)
        m.top.response = { ok: res.ok, action: act }
        return
    else if act = "loadMusic"
        offset = intVal(p.offset)
        extraQ = ""
        if asStr(p.genre) <> "" then extraQ = extraQ + "&genre=" + urlEncode(p.genre)
        if asStr(p.q) <> "" then extraQ = extraQ + "&q=" + urlEncode(p.q)
        if asStr(p.section) <> "" then extraQ = extraQ + "&section=" + urlEncode(p.section)

        allTracks = []
        genresList = []
        playlistsList = []
        totalMusic = 0
        nextOff = invalid
        pagesFetched = 0
        curOff = offset
        tokQuery = ""
        if sess.token <> "" then tokQuery = "token=" + urlEncode(sess.token)
        while pagesFetched < 2
            mUrl = sess.server + "/api/tv/music/library?offset=" + curOff.ToStr().Trim() + "&limit=60" + extraQ
            mRes = httpCall("GET", mUrl, "", sess, 12000)
            if not mRes.ok
                if pagesFetched = 0
                    m.top.response = { ok: false, action: act, offset: offset, error: asStr(mRes.error) }
                    return
                end if
                exit while
            end if
            mj = mRes.json
            if mj = invalid then exit while
            if pagesFetched = 0
                if arrCount(mj.genres) > 0 then genresList = mj.genres
                if arrCount(mj.playlists) > 0
                    for each pl in mj.playlists
                        if asStr(pl.cover) <> "" then pl.cover = buildSafeUrl(sess.server, pl.cover, tokQuery)
                        playlistsList.Push(pl)
                    end for
                end if
                totalMusic = intVal(mj.total)
            end if
            if arrCount(mj.items) > 0
                for each tr in mj.items
                    if asStr(tr.cover) <> ""
                        tr.cover = buildSafeUrl(sess.server, tr.cover, tokQuery)
                    else if asStr(tr.path) <> ""
                        tr.cover = buildSafeUrl(sess.server, "/api/tv/music/cover/" + asStr(tr.path), tokQuery)
                    end if
                    allTracks.Push(tr)
                end for
            end if
            nextOff = mj.next_offset
            if nextOff = invalid then exit while
            nextInt = intVal(nextOff)
            if nextInt <= curOff then exit while
            curOff = nextInt
            pagesFetched = pagesFetched + 1
        end while
        m.top.response = {
            ok: true,
            action: act,
            offset: offset,
            next_offset: nextOff,
            data: { items: allTracks, genres: genresList, playlists: playlistsList, total: totalMusic },
            server: sess.server,
            token: sess.token
        }
        return
    else if act = "loadPlaylist"
        plUrl = sess.server + "/api/tv/music/playlists/" + urlEncode(p.playlistId) + "?limit=200"
        plRes = httpCall("GET", plUrl, "", sess, 10000)
        if plRes.ok and plRes.json <> invalid
            tokQuery = ""
            if sess.token <> "" then tokQuery = "token=" + urlEncode(sess.token)
            if arrCount(plRes.json.items) > 0
                for each tr in plRes.json.items
                    if asStr(tr.cover) <> ""
                        tr.cover = buildSafeUrl(sess.server, tr.cover, tokQuery)
                    else if asStr(tr.path) <> ""
                        tr.cover = buildSafeUrl(sess.server, "/api/tv/music/cover/" + asStr(tr.path), tokQuery)
                    end if
                end for
            end if
            m.top.response = { ok: true, action: act, data: plRes.json }
        else
            m.top.response = { ok: false, action: act, error: asStr(plRes.error) }
        end if
        return
    else if act = "loadLyrics"
        lUrl = sess.server + "/api/tv/music/lyrics/" + intVal(p.mediaId).ToStr().Trim()
        lRes = httpCall("GET", lUrl, "", sess, 6000)
        if lRes.ok and lRes.json <> invalid
            m.top.response = { ok: true, action: act, data: lRes.json }
        else
            m.top.response = { ok: false, action: act }
        end if
        return
    else if act = "loadCollections" or act = "openCollection"
        ' Un servidor anterior a la .22 responde 404: Inicio queda sin estas filas.
        colQ = ""
        if boolVal(p.kidMode) then colQ = "kid=1"
        if act = "openCollection"
            if colQ <> "" then colQ = colQ + "&"
            colQ = colQ + "id=" + urlEncode(p.id)
        end if
        if colQ <> "" then colQ = "?" + colQ
        res = httpCall("GET", sess.server + "/api/tv/collections" + colQ, "", sess, 15000)
        if not res.ok or res.json = invalid
            m.top.response = { ok: false, action: act, id: asStr(p.id), error: asStr(res.error) }
            return
        end if
        if act = "openCollection"
            slimCol = []
            if res.json.collection <> invalid and arrCount(res.json.collection.items) > 0
                for each cItem in res.json.collection.items
                    slimCol.Push(slimVideoItem(cItem, sess.server))
                end for
            end if
            m.top.response = { ok: true, action: act, id: asStr(p.id), items: slimCol }
            return
        end if
        colGroups = []
        if arrCount(res.json.groups) > 0
            for each grp in res.json.groups
                cards = []
                if arrCount(grp.items) > 0
                    for each col in grp.items
                        cards.Push(collectionCard(col, sess.server))
                    end for
                end if
                colGroups.Push({ id: "col:" + asStr(grp.id), title: asStr(grp.title), items: cards })
            end for
        end if
        m.top.response = { ok: true, action: act, groups: colGroups }
        return
    else if act = "similar"
        simSuffix = ""
        if boolVal(p.kidMode) then simSuffix = "?kid=1"
        res = httpCall("GET", sess.server + "/api/tv/similar/" + intVal(p.mediaId).ToStr().Trim() + simSuffix, "", sess, 8000)
        slimSims = []
        if res.ok and res.json <> invalid
            if arrCount(res.json.items) > 0
                for each sItem in res.json.items
                    slimSims.Push(slimVideoItem(sItem, sess.server))
                end for
            end if
        end if
        m.top.response = { ok: res.ok, action: act, items: slimSims }
        return
    else if act = "episodes"
        epUrl = sess.server + "/api/tv/episodes?path=" + urlEncode(p.path)
        if intVal(p.tmdbId) > 0
            epUrl = epUrl + "&tmdb_id=" + intVal(p.tmdbId).ToStr().Trim()
        end if
        res = httpCall("GET", epUrl, "", sess, 10000)
        if res.ok and res.json <> invalid
            m.top.response = { ok: true, action: act, data: res.json }
        else
            m.top.response = { ok: false, action: act, error: asStr(res.error) }
        end if
        return
    else if act = "toggleWatchlist"
        body = FormatJson({ item_key: asStr(p.itemKey), media_path: asStr(p.mediaPath) })
        res = httpCall("POST", sess.server + "/api/tv/watchlist/toggle", body, sess, 8000)
        if res.ok and res.json <> invalid
            m.top.response = { ok: true, action: act, in_watchlist: boolVal(res.json.in_watchlist), item_key: asStr(res.json.item_key) }
        else
            m.top.response = { ok: false, action: act, error: asStr(res.error) }
        end if
        return
    else if act = "synapse"
        synSuffix = ""
        if boolVal(p.kidMode) then synSuffix = "?kid=1"
        body = FormatJson({ vibe: p.vibe, format: p.format, affinity: p.affinity, kid: boolVal(p.kidMode) })
        res = httpCall("POST", sess.server + "/api/tv/synapse" + synSuffix, body, sess, 10000)
        if res.ok and res.json <> invalid
            m.top.response = { ok: true, action: act, data: res.json }
        else
            m.top.response = { ok: false, action: act, error: asStr(res.error) }
        end if
        return
    else if act = "fetchSubtitleCues"
        subUrl = asStr(p.url)
        if subUrl = ""
            m.top.response = { ok: false, action: act, url: "", cues: [] }
            return
        end if
        subRes = httpCall("GET", subUrl, "", sess, 15000)
        cues = []
        if subRes.ok
            cues = parseSubtitleCues(asStr(subRes.body))
        end if
        print "[KrakenTask] fetchSubtitleCues ok="; subRes.ok; " cues="; cues.Count(); " url="; subUrl
        m.top.response = { ok: subRes.ok, action: act, url: subUrl, cues: cues, label: asStr(p.label) }
        return
    else if act = "startPlayback"
        sid = makeSid()
        midInt = intVal(p.mediaId)
        tokBody = FormatJson({ id: midInt, session_id: sid })
        tokRes = httpCall("POST", sess.server + "/api/stream/token", tokBody, sess, 8000)
        streamToken = ""
        if tokRes.ok and tokRes.json <> invalid
            streamToken = asStr(tokRes.json.token)
        end if
        if streamToken = ""
            print "[KrakenTask] startPlayback token FAIL: "; asStr(tokRes.error)
            m.top.response = { ok: false, action: act, error: asStr(tokRes.error) }
            return
        end if

        playUrl = sess.server + "/api/hls/play?id=" + midInt.ToStr().Trim() + "&token=" + urlEncode(streamToken) + "&sid=" + urlEncode(sid) + "&client=roku"
        startSec = intVal(p.startSeconds)
        if startSec > 0
            playUrl = playUrl + "&start=" + startSec.ToStr().Trim()
        end if
        if p.audioTrack <> invalid
            audIdx = intVal(p.audioTrack)
            if audIdx >= 0
                playUrl = playUrl + "&audio_track=" + audIdx.ToStr().Trim()
            end if
        end if
        sharedSid = asStr(p.sharedSid)
        if sharedSid <> "" then playUrl = playUrl + "&shared_sid=" + urlEncode(sharedSid)
        qual = LCase(asStr(p.quality).Trim())
        if qual = "" then qual = "original"
        if qual <> "original"
            playUrl = playUrl + "&quality=" + urlEncode(qual) + "&force_hls=1"
        end if
        if boolVal(p.forceTranscode)
            playUrl = playUrl + "&force_transcode=1&downscale_1080=1"
        end if
        if boolVal(p.forceHls) and qual = "original"
            playUrl = playUrl + "&force_hls=1"
        end if

        playRes = httpCall("GET", playUrl, "", sess, 24000)
        rawPlayUrl = ""
        if playRes.ok and playRes.json <> invalid
            rawPlayUrl = asStr(playRes.json.url)
        end if
        if rawPlayUrl = ""
            print "[KrakenTask] startPlayback hls/play FAIL: "; asStr(playRes.error)
            m.top.response = { ok: false, action: act, error: asStr(playRes.error) }
            return
        end if

        pj = playRes.json
        extraTok = ""
        if Instr(1, rawPlayUrl, "token=") = 0 then extraTok = "token=" + urlEncode(streamToken)
        streamUrl = buildSafeUrl(sess.server, rawPlayUrl, extraTok)

        subs = []
        if arrCount(pj.subtitle_tracks) > 0
            for each s in pj.subtitle_tracks
                rawSubUrl = asStr(s.url)
                if rawSubUrl <> ""
                    subs.Push({
                        url: buildSafeUrl(sess.server, rawSubUrl),
                        language: iso3Lang(s.language),
                        title: cleanText(s.title)
                    })
                end if
            end for
        end if
        audios = []
        audCnt = arrCount(pj.audio_tracks)
        if audCnt > 0
            for i = 0 to audCnt - 1
                a = pj.audio_tracks[i]
                lng = cleanText(a.language)
                rawT = cleanText(a.title)
                lowT = LCase(rawT)
                if Instr(1, lowT, "soundhandler") > 0 or Instr(1, lowT, "handler") > 0 or Instr(1, lowT, "gpac") > 0 or Instr(1, lowT, "isomedia") > 0
                    rawT = ""
                end if
                if LCase(rawT) = LCase(lng) then rawT = ""

                baseLbl = lng
                if baseLbl = "" then baseLbl = "Pista " + (i + 1).ToStr().Trim()
                lbl = "Pista " + (i + 1).ToStr().Trim() + " · " + baseLbl
                if rawT <> "" then lbl = lbl + " (" + rawT + ")"

                ch = intVal(a.channels)
                if ch >= 6
                    lbl = lbl + " · 5.1"
                else if ch = 2
                    lbl = lbl + " · Estéreo"
                end if
                audios.Push({ index: i, language: lng, langCode: iso3Lang(a.language_code), codec: LCase(asStr(a.codec)), title: lbl })
            end for
        end if

        ' El stream compartido es del organizador de la sala: no hay sesión propia que detener.
        isShared = boolVal(pj.shared_stream)
        ownSid = sid
        if asStr(pj.session_id) <> "" then ownSid = asStr(pj.session_id)
        if isShared then ownSid = ""
        selAud = intVal(pj.selected_audio_track)
        isDirect = boolVal(pj.direct_play)
        isVirtualVod = boolVal(pj.virtual_vod)
        respQual = LCase(asStr(pj.quality).Trim())
        if respQual = "" then respQual = qual
        print "[KrakenTask] startPlayback OK direct="; isDirect; " vvod="; isVirtualVod; " qual="; respQual; " start="; intVal(pj.start_time); " audTracks="; audCnt; " selAud="; selAud; " url="; streamUrl; " subs="; subs.Count()
        m.top.response = {
            ok: true,
            action: act,
            playback: {
                url: streamUrl,
                direct: isDirect,
                virtualVod: isVirtualVod,
                quality: respQual,
                duration: intVal(pj.duration),
                startTime: intVal(pj.start_time),
                sessionId: ownSid,
                shared: isShared,
                mediaId: midInt,
                title: cleanText(p.title),
                subtitles: subs,
                audioTracks: audios,
                selectedAudioTrack: selAud,
                authToken: sess.token,
                masterPin: sess.master_pin,
                subSize: sess.sub_size,
                subStyle: sess.sub_style,
                subPref: sess.sub_pref
            }
        }
        return
    else if act = "saveProgress"
        body = FormatJson({
            media_id: intVal(p.mediaId),
            progress_seconds: intVal(p.progress),
            duration_seconds: intVal(p.duration),
            force_finished: boolVal(p.forceFinished)
        })
        res = httpCall("POST", sess.server + "/api/progress", body, sess, 8000)
        if not res.ok
            print "[KrakenTask] ERROR saveProgress id="; intVal(p.mediaId); " err="; asStr(res.error)
        else
            print "[KrakenTask] OK saveProgress id="; intVal(p.mediaId); " pos="; intVal(p.progress); " finished="; boolVal(p.forceFinished)
        end if
        m.top.response = { ok: res.ok, action: act }
        return
    else if act = "mediaTracks"
        midInt = intVal(p.mediaId)
        if midInt <= 0
            m.top.response = { ok: false, action: act, mediaId: midInt, audioTracks: [] }
            return
        end if
        res = httpCall("GET", sess.server + "/api/tv/media/" + midInt.ToStr().Trim() + "/tracks", "", sess, 8000)
        audios = []
        if res.ok and res.json <> invalid and arrCount(res.json.audio_tracks) > 0
            audCnt = arrCount(res.json.audio_tracks)
            for i = 0 to audCnt - 1
                a = res.json.audio_tracks[i]
                lng = cleanText(a.language)
                rawT = cleanText(a.title)
                lowT = LCase(rawT)
                if Instr(1, lowT, "soundhandler") > 0 or Instr(1, lowT, "handler") > 0 or Instr(1, lowT, "gpac") > 0 or Instr(1, lowT, "isomedia") > 0
                    rawT = ""
                end if
                if LCase(rawT) = LCase(lng) then rawT = ""

                baseLbl = lng
                if baseLbl = "" then baseLbl = "Pista " + (i + 1).ToStr().Trim()
                lbl = "Pista " + (i + 1).ToStr().Trim() + " · " + baseLbl
                if rawT <> "" then lbl = lbl + " (" + rawT + ")"

                ch = intVal(a.channels)
                if ch >= 6
                    lbl = lbl + " · 5.1"
                else if ch = 2
                    lbl = lbl + " · Estéreo"
                end if
                audios.Push({ index: i, language: lng, langCode: iso3Lang(a.language_code), codec: LCase(asStr(a.codec)), title: lbl })
            end for
        end if
        m.top.response = { ok: res.ok, action: act, mediaId: midInt, audioTracks: audios }
        return
    else if act = "refreshContinueWatching"
        cwSuffix = ""
        if boolVal(p.kidMode) then cwSuffix = "?kid=1"
        cwRes = httpCall("GET", sess.server + "/api/tv/continue-watching" + cwSuffix, "", sess, 8000)
        cwItems = []
        if cwRes.ok and cwRes.json <> invalid and arrCount(cwRes.json.items) > 0
            for each cItem in cwRes.json.items
                cwItems.Push(slimVideoItem(cItem, sess.server))
            end for
        end if
        m.top.response = { ok: cwRes.ok, action: act, items: cwItems }
        return
    else if act = "stopPlayback"
        sidVal = asStr(p.sid)
        if sidVal <> ""
            httpCall("POST", sess.server + "/api/hls/stop?sid=" + urlEncode(sidVal), "{}", sess, 4000)
        end if
        m.top.response = { ok: true, action: act }
        return
    end if
end sub
