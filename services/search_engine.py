import re
import unicodedata

SEARCH_STOPWORDS = frozenset({
    'el', 'la', 'los', 'las', 'the', 'de', 'del', 'y', 'and', 'a', 'en', 'of'
})

_NON_ALNUM_RE = re.compile(r'[^\w\s]+', re.UNICODE)
_SPACE_RE = re.compile(r'\s+')
_APOSTROPHE_RE = re.compile(r"[\'’`´]")
_DUP_CHAR_RE = re.compile(r'([a-z0-9])\1+')


def normalize_text(text: str) -> str:
    """Lowercase, strip accents/diacritics, and collapse punctuation into spaces."""
    raw = str(text or '')
    decomposed = unicodedata.normalize('NFD', raw)
    stripped = ''.join(ch for ch in decomposed if unicodedata.category(ch) != 'Mn')
    cleaned = _NON_ALNUM_RE.sub(' ', stripped.lower().replace('_', ' '))
    return _SPACE_RE.sub(' ', cleaned).strip()


def _phonetic_transform_token(tok: str) -> str:
    if not tok:
        return ''
    t = tok
    # 1. Protect ch
    t = t.replace('ch', '\x01')
    # 2. Digraphs across English/Spanish spelling variants
    t = (
        t.replace('ph', 'f')
         .replace('sh', 's')
         .replace('th', 't')
         .replace('gh', 'g')
         .replace('wh', 'w')
         .replace('ck', 'k')
    )
    # 3. Silent h
    t = t.replace('h', '')
    # 4. Romance/English consonant equivalences
    t = re.sub(r'qu(?=[ei])', 'k', t)
    t = t.replace('q', 'k')
    t = re.sub(r'gu(?=[ei])', 'g', t)
    t = re.sub(r'g(?=[ei])', 'j', t)
    t = re.sub(r'c(?=[ei])', 's', t)
    t = t.replace('c', 'k')
    t = t.replace('z', 's')
    t = t.replace('x', 'ks')
    t = t.replace('v', 'b')
    t = t.replace('nb', 'mb').replace('np', 'mp')
    # 5. Vowel-end / y normalization (daddy->dadi, yankee->ianki)
    t = re.sub(r'(?:ee|ie|ey|y)$', 'i', t)
    t = t.replace('y', 'i')
    # 6. Collapse repeated double letters (rolling->roling, metallica->metalica)
    t = _DUP_CHAR_RE.sub(r'\1', t)
    # 7. Restore ch
    t = t.replace('\x01', 'ch')
    return t


def to_phonetic_key(text: str) -> str:
    """Return a bilingual (Spanish/English) phonetic key preserving token boundaries."""
    raw = _APOSTROPHE_RE.sub('', str(text or ''))
    norm = normalize_text(raw)
    if not norm:
        return ''
    out = [_phonetic_transform_token(tok) for tok in norm.split()]
    return ' '.join(t for t in out if t)


def bounded_damerau_distance(a: str, b: str, max_dist: int = 2) -> int:
    """Optimal String Alignment (Damerau-Levenshtein) with early cutoff."""
    if a == b:
        return 0
    la, lb = len(a), len(b)
    if abs(la - lb) > max_dist:
        return max_dist + 1
    if la == 0:
        return lb if lb <= max_dist else max_dist + 1
    if lb == 0:
        return la if la <= max_dist else max_dist + 1

    prev_prev = None
    prev = list(range(lb + 1))

    for i in range(1, la + 1):
        curr = [i] + [0] * lb
        row_min = i
        ca = a[i - 1]
        for j in range(1, lb + 1):
            cb = b[j - 1]
            cost = 0 if ca == cb else 1
            val = min(
                prev[j] + 1,       # deletion
                curr[j - 1] + 1,   # insertion
                prev[j - 1] + cost # substitution
            )
            if (
                prev_prev is not None
                and i > 1
                and j > 1
                and ca == b[j - 2]
                and a[i - 2] == cb
            ):
                val = min(val, prev_prev[j - 2] + 1)  # transposition
            curr[j] = val
            if val < row_min:
                row_min = val
        if row_min > max_dist:
            return max_dist + 1
        prev_prev = prev
        prev = curr

    res = prev[lb]
    return res if res <= max_dist else max_dist + 1


def _token_matches_fuzzy(q_tok: str, field_tokens: list, dist_cache: dict):
    """Return match quality in [0, 1] for a query token against target field tokens."""
    best = 0.0
    q_len = len(q_tok)
    if q_len == 0:
        return 0.0

    for tok in field_tokens:
        if tok == q_tok:
            return 1.0
        if tok.startswith(q_tok):
            if 0.88 > best:
                best = 0.88
            continue
        if q_len >= 4 and q_tok in tok:
            if 0.72 > best:
                best = 0.72

    if best >= 0.72 or q_len < 4:
        return best

    max_dist = 2 if q_len >= 7 else 1
    tok_cache = dist_cache.setdefault(q_tok, {})

    for tok in field_tokens:
        t_len = len(tok)
        candidates = []
        if abs(t_len - q_len) <= max_dist:
            candidates.append((tok, False))
        elif q_len >= 5 and t_len > q_len:
            candidates.append((tok[:min(t_len, q_len + 1)], True))

        for cand, is_prefix_slice in candidates:
            d = tok_cache.get(cand)
            if d is None:
                d = bounded_damerau_distance(q_tok, cand, max_dist)
                tok_cache[cand] = d
            if d <= max_dist:
                if is_prefix_slice:
                    q_score = 0.48
                else:
                    q_score = 0.58 if d == 1 else 0.42
                if q_score > best:
                    best = q_score

    return best


def prepare_query_context(query: str) -> dict:
    raw = str(query or '').strip()
    term = normalize_text(raw)
    tokens = term.split() if term else []
    phonetic_term = to_phonetic_key(raw)
    phonetic_tokens = phonetic_term.split() if phonetic_term else []
    core_phonetic = [t for t in phonetic_tokens if t not in SEARCH_STOPWORDS] or phonetic_tokens
    return {
        'raw': raw,
        'term': term,
        'tokens': tokens,
        'phonetic_term': phonetic_term,
        'phonetic_tokens': phonetic_tokens,
        'core_phonetic_tokens': core_phonetic,
        'compact_phonetic': phonetic_term.replace(' ', ''),
        'dist_cache': {},
    }


def _track_fields(track: dict) -> dict:
    title = str(track.get('title') or '')
    artist = str(track.get('artist') or '')
    album = str(track.get('album') or '')
    genre = str(track.get('genre') or '')

    n_title = normalize_text(title)
    n_artist = normalize_text(artist)
    n_album = normalize_text(album)
    n_genre = normalize_text(genre)
    n_key = ' '.join(p for p in (n_title, n_artist, n_album, n_genre) if p)

    p_title = to_phonetic_key(title)
    p_artist = to_phonetic_key(artist)
    p_album = to_phonetic_key(album)
    p_genre = to_phonetic_key(genre)
    p_key = ' '.join(p for p in (p_title, p_artist, p_album, p_genre) if p)

    return {
        'n_title': n_title,
        'n_artist': n_artist,
        'n_album': n_album,
        'n_genre': n_genre,
        'n_key': n_key,
        'p_title': p_title,
        'p_artist': p_artist,
        'p_album': p_album,
        'p_key': p_key,
        'c_key': p_key.replace(' ', ''),
    }


def score_track_match(track: dict, query_ctx: dict) -> float:
    """Compute Pass-1 (exact + phonetic + compact) score for a single track, or 0.0."""
    term = query_ctx['term']
    if not term:
        return 0.0

    tf = _track_fields(track)
    tokens = query_ctx['tokens']
    p_term = query_ctx['phonetic_term']
    p_tokens = query_ctx['phonetic_tokens']
    core_tokens = query_ctx['core_phonetic_tokens']
    compact_q = query_ctx['compact_phonetic']

    exact_match = bool(tokens) and all(t in tf['n_key'] for t in tokens)
    phonetic_match = bool(p_tokens) and all(pt in tf['p_key'] for pt in p_tokens)
    compact_match = len(compact_q) >= 4 and (compact_q in tf['c_key'])
    core_match = (
        len(core_tokens) > 0
        and len(core_tokens) < len(p_tokens)
        and all(pt in tf['p_key'] for pt in core_tokens)
    )

    if not (exact_match or phonetic_match or compact_match or core_match):
        return 0.0

    score = 0.0
    if tf['n_title'] == term or tf['n_artist'] == term:
        score += 220.0
    elif tf['n_title'].startswith(term) or tf['n_artist'].startswith(term):
        score += 145.0

    if term in tf['n_title']:
        score += 105.0
    if term in tf['n_artist']:
        score += 100.0
    if term in tf['n_album']:
        score += 55.0
    if term in tf['n_genre']:
        score += 30.0
    if exact_match:
        score += 40.0
        if all(t in tf['n_title'] for t in tokens) or all(t in tf['n_artist'] for t in tokens):
            score += 30.0

    if p_term:
        if tf['p_title'] == p_term or tf['p_artist'] == p_term:
            score += 115.0
        elif tf['p_title'].startswith(p_term) or tf['p_artist'].startswith(p_term):
            score += 85.0
        if p_term in tf['p_title']:
            score += 68.0
        if p_term in tf['p_artist']:
            score += 64.0
        if p_term in tf['p_album']:
            score += 34.0
    if phonetic_match:
        score += 26.0

    if compact_match:
        if compact_q in tf['p_title'].replace(' ', '') or compact_q in tf['p_artist'].replace(' ', ''):
            score += 52.0
        else:
            score += 22.0
    elif core_match and score == 0.0:
        score += 18.0

    play_count = int(track.get('play_count') or 0)
    rating = int(track.get('rating') or 0)
    score += min(8.0, play_count * 0.4) + (3.0 if rating >= 1 else 0.0)
    return round(score, 3)


def smart_search_tracks(tracks: list, query: str, limit: int = 30) -> list:
    """Two-pass Spotify-style search (Pass 1: exact/phonetic/compact, Pass 2: typo tolerance)."""
    q_ctx = prepare_query_context(query)
    if not q_ctx['term']:
        return list(tracks[:limit]) if limit else list(tracks)

    pass1 = []
    matched_ids = set()

    for idx, track in enumerate(tracks):
        sc = score_track_match(track, q_ctx)
        if sc > 0:
            pass1.append((sc, int(track.get('play_count') or 0), idx, track))
            matched_ids.add(idx)

    # Pass 2: Bounded Damerau-Levenshtein fuzzy fallback when Pass 1 has few hits
    has_long_core = any(len(t) >= 4 for t in q_ctx['core_phonetic_tokens'])
    if len(pass1) < 10 and has_long_core:
        dist_cache = q_ctx['dist_cache']
        token_sets = [
            (q_ctx['phonetic_tokens'], 1.0),
        ]
        if len(q_ctx['core_phonetic_tokens']) < len(q_ctx['phonetic_tokens']):
            token_sets.append((q_ctx['core_phonetic_tokens'], 0.78))

        for idx, track in enumerate(tracks):
            if idx in matched_ids:
                continue
            tf = _track_fields(track)
            field_tokens = tf['p_key'].split()
            if not field_tokens:
                continue

            best_fuzzy = 0.0
            for q_toks, mult in token_sets:
                if not q_toks:
                    continue
                qualities = []
                ok = True
                for qt in q_toks:
                    q_val = _token_matches_fuzzy(qt, field_tokens, dist_cache)
                    if q_val <= 0.0:
                        ok = False
                        break
                    qualities.append(q_val)
                if ok and qualities:
                    avg_q = sum(qualities) / len(qualities)
                    cand_score = (14.0 + avg_q * 30.0) * mult
                    if cand_score > best_fuzzy:
                        best_fuzzy = cand_score

            if best_fuzzy > 0.0:
                play_count = int(track.get('play_count') or 0)
                rating = int(track.get('rating') or 0)
                total_sc = round(best_fuzzy + min(5.0, play_count * 0.2) + (2.0 if rating >= 1 else 0.0), 3)
                pass1.append((total_sc, play_count, idx, track))

    pass1.sort(key=lambda item: (-item[0], -item[1], item[2]))
    results = [item[3] for item in pass1]
    return results[:limit] if limit else results
