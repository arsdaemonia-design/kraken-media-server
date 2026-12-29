"""Corrige portadas de música equivocadas: busca la oficial, muestra antes y después, y permite deshacer."""
import hashlib
import io
import json
import os
import shutil
import threading
import time

from flask import Blueprint, jsonify, request
from PIL import Image

import config
import routes.api as api
import state
from services import cover_match
from services.database import get_db

covers_bp = Blueprint('covers', __name__)
AUDIO = ('.mp3', '.m4a', '.flac')
KEEP_RUNS = 3
_LOCK = threading.Lock()
_found = {}  # ruta -> propuesta


def _root():
    return os.path.join(config.THUMBNAILS_FOLDER, 'cover_backup')


def _runs():
    root = _root()
    return sorted(d for d in os.listdir(root) if os.path.isfile(os.path.join(root, d, 'hecho.jsonl'))) if os.path.isdir(root) else []


def _save_found():
    os.makedirs(_root(), exist_ok=True)
    path = os.path.join(_root(), 'pendientes.json')
    with open(path + '.tmp', 'w', encoding='utf-8') as f:
        json.dump(list(_found.values()), f, ensure_ascii=False)
    os.replace(path + '.tmp', path)


def _load_found():
    """Recupera lo encontrado en una revisión anterior si Kraken se reinició."""
    path = os.path.join(_root(), 'pendientes.json')
    if _found or state.COVER_JOB['active'] or not os.path.isfile(path):
        return
    try:
        with open(path, encoding='utf-8') as f:
            _found.update({i['path']: i for i in json.load(f)})
    except (OSError, ValueError, KeyError, TypeError):
        pass


def _full(rel):
    return str(api.validar_path(rel, base=config.DOWNLOAD_FOLDER))


def _small(rel):
    digest = hashlib.md5(rel.replace('\\', '/').lstrip('/').lower().encode('utf-8', errors='ignore')).hexdigest()
    return digest, os.path.join(config.THUMBNAILS_FOLDER, 'audio_cache', f'{digest}.jpg')


def _start(kind, total, work):
    with _LOCK:
        if api._library_task_running():
            return jsonify({'error': 'Ya hay un proceso de biblioteca en marcha. Espera a que termine o detenlo.'}), 409
        state.COVER_JOB.update(active=True, cancel_requested=False, kind=kind, total=total, done=0, changed=0, failed=0, missing=[], current='', message='')

    def run():
        job = state.COVER_JOB
        try:
            work(job)
        except Exception as exc:
            print(f'[Portadas] {exc}')
            job['message'] = f'Se detuvo por un error: {exc}'
        finally:
            try:
                _save_found()
            except OSError as exc:
                print(f'[Portadas] No se guardó la lista: {exc}')
            job['active'] = False
    threading.Thread(target=run, daemon=True).start()
    return jsonify({'ok': True})


def _kind(raw):
    """missing, wide o square según la imagen que lleva dentro el archivo."""
    if not raw:
        return 'missing'
    try:
        with Image.open(io.BytesIO(raw)) as img:
            return 'square' if min(img.size) / max(img.size) >= 0.88 else 'wide'
    except Exception:
        return 'missing'


def _already(raw, preview_url):
    """La canción ya lleva esa portada."""
    new = api._download_square_cover_from_url(preview_url, max_size=300)
    if not new:
        return False
    with Image.open(io.BytesIO(raw)) as current:
        tmp = io.BytesIO(new)
        return api._same_picture(current.convert('RGB'), tmp)


def _scan(rows, only_broken, chosen):
    def work(job):
        down = 0
        _found.clear()
        for row in rows:
            if job['cancel_requested']:
                break
            rel = str(row['rel_path']).replace('\\', '/').lstrip('/')
            job['done'] += 1
            job['current'] = f"{row['artist'] or ''} - {row['title'] or ''}".strip(' -')
            try:
                full = _full(rel)
            except ValueError:
                continue
            if not os.path.isfile(full) or not full.lower().endswith(AUDIO):
                continue
            raw = api._get_audio_embedded_cover_bytes(full)
            kind = _kind(raw)
            if (only_broken and kind == 'square') or (row['locked'] and raw and not chosen):
                continue
            title = row['title'] or os.path.splitext(os.path.basename(rel))[0]
            try:
                hit = cover_match.find_official(row['artist'], title, row['album'], row['duration_sec'])
                down = 0
            except cover_match.SourceUnavailable:
                down += 1
                job['failed'] += 1
                if down >= 5:
                    job['message'] = 'Deezer e iTunes no responden. Revisa la conexión y vuelve a intentarlo.'
                    break
                continue
            if not hit:
                if kind != 'square' or chosen:
                    job['missing'].append({'path': rel, 'title': title, 'artist': row['artist'] or ''})
            elif kind != 'square' or not _already(raw, hit['preview']):
                _found[rel] = {'path': rel, 'title': title, 'artist': row['artist'] or '', 'kind': kind, 'url': hit['url'],
                               'preview': hit['preview'], 'album': hit['album'] or '', 'source': hit['source']}
                job['changed'] = len(_found)
                if len(_found) % 25 == 0:
                    _save_found()
            time.sleep(0.12)  # Deezer admite 50 consultas cada 5 segundos
    return work


def _store_stat(conn, rel, full, before):
    st = api._keep_file_date(full, before)
    conn.execute('UPDATE media SET size_bytes = ?, date_added = ? WHERE rel_path = ?', (st.st_size, st.st_mtime, rel))
    conn.commit()


def _apply(items):
    def work(job):
        run = os.path.join(_root(), time.strftime('%Y%m%d_%H%M%S') + f'_{time.time_ns() % 1000:03d}')
        os.makedirs(run, exist_ok=True)
        conn = get_db()
        try:
            with open(os.path.join(run, 'hecho.jsonl'), 'a', encoding='utf-8') as log:
                for item in items:
                    if job['cancel_requested']:
                        break
                    rel = item['path']
                    job['done'] += 1
                    job['current'] = f"{item['artist']} - {item['title']}".strip(' -')
                    new = api._download_square_cover_from_url(item['url'], max_size=1080)
                    full = _full(rel)
                    if not new or not os.path.isfile(full):
                        job['failed'] += 1
                        continue
                    digest, small = _small(rel)
                    old = api._get_audio_embedded_cover_bytes(full)
                    if old:
                        with open(os.path.join(run, f'{digest}.img'), 'wb') as f:
                            f.write(old)
                    if os.path.isfile(small):
                        shutil.copyfile(small, os.path.join(run, f'{digest}.small.jpg'))
                    log.write(json.dumps({'path': rel, 'had': bool(old)}, ensure_ascii=False) + '\n')
                    log.flush()
                    before = os.stat(full)
                    if not api._embed_cover_jpeg_into_audio(full, new):
                        job['failed'] += 1
                        continue
                    _store_stat(conn, rel, full, before)
                    api._write_cached_audio_cover(rel, new)
                    _found.pop(rel, None)
                    job['changed'] += 1
        finally:
            conn.close()
        if job['changed']:
            for extra in _runs()[:-KEEP_RUNS]:
                shutil.rmtree(os.path.join(_root(), extra), ignore_errors=True)
        else:
            shutil.rmtree(run, ignore_errors=True)
    return work


def _drop_cover(full):
    if full.lower().endswith('.mp3'):
        tags = api.ID3(full)
        tags.delall('APIC')
        tags.save(full, v2_version=3)
    elif full.lower().endswith('.m4a'):
        tags = api.MP4(full)
        tags.pop('covr', None)
        tags.save()
    else:
        from mutagen.flac import FLAC
        tags = FLAC(full)
        tags.clear_pictures()
        tags.save()


def _undo(run):
    folder = os.path.join(_root(), run)

    def work(job):
        with open(os.path.join(folder, 'hecho.jsonl'), encoding='utf-8') as f:
            entries = [json.loads(line) for line in f if line.strip()]
        job['total'] = len(entries)
        conn = get_db()
        try:
            for entry in entries:
                rel = entry['path']
                job['done'] += 1
                job['current'] = os.path.basename(rel)
                try:
                    full = _full(rel)
                    before = os.stat(full)
                    digest, small = _small(rel)
                    if entry['had']:
                        with open(os.path.join(folder, f'{digest}.img'), 'rb') as f:
                            old = f.read()
                        with Image.open(io.BytesIO(old)) as img:
                            if img.format != 'JPEG':
                                buf = io.BytesIO()
                                img.convert('RGB').save(buf, format='JPEG', quality=93)
                                old = buf.getvalue()
                        if not api._embed_cover_jpeg_into_audio(full, old):
                            raise OSError('no se pudo escribir en el archivo')
                        api._write_cached_audio_cover(rel, old)
                    else:
                        _drop_cover(full)
                        for path in (small, small[:-4] + '_hd.jpg'):
                            if os.path.isfile(path):
                                os.remove(path)
                    saved = os.path.join(folder, f'{digest}.small.jpg')
                    if os.path.isfile(saved):
                        shutil.copyfile(saved, small)
                    _store_stat(conn, rel, full, before)
                    job['changed'] += 1
                except Exception as exc:
                    job['failed'] += 1
                    print(f'[Portadas] No se pudo deshacer {rel}: {exc}')
        finally:
            conn.close()
        if not job['failed']:
            shutil.rmtree(folder, ignore_errors=True)
    return work


@covers_bp.route('/api/covers/scan', methods=['POST'])
def covers_scan():
    data = request.get_json(silent=True) or {}
    err = api._admin_error(data)
    if err:
        return err
    paths = data.get('paths')
    conn = get_db()
    try:
        rows = conn.execute("SELECT rel_path, title, artist, album, duration_sec, COALESCE(metadata_locked, 0) AS locked "
                            "FROM media WHERE media_type = 'audio' ORDER BY artist, title").fetchall()
    finally:
        conn.close()
    chosen = isinstance(paths, list)
    if chosen:
        wanted = {str(p).replace('\\', '/').lstrip('/') for p in paths}
        rows = [r for r in rows if str(r['rel_path']).replace('\\', '/').lstrip('/') in wanted]
    if not rows:
        return jsonify({'error': 'No hay canciones que revisar'}), 400
    return _start('scan', len(rows), _scan(rows, bool(data.get('only_broken')) and not chosen, chosen))


@covers_bp.route('/api/covers/status')
def covers_status():
    err = api._admin_error({})
    if err:
        return err
    _load_found()
    job = dict(state.COVER_JOB)
    if request.args.get('list') == '1' and not job['active']:
        job['items'] = list(_found.values())
    else:
        job['missing'] = len(job['missing'])
    job['found'] = len(_found)
    job['can_undo'] = bool(_runs())
    job['busy'] = bool(api._library_task_running()) and not job['active']
    return jsonify(job)


@covers_bp.route('/api/covers/apply', methods=['POST'])
def covers_apply():
    data = request.get_json(silent=True) or {}
    err = api._admin_error(data)
    if err:
        return err
    _load_found()
    paths = data.get('paths')
    items = [dict(_found[p]) for p in (paths if isinstance(paths, list) else []) if p in _found]
    if not items:
        return jsonify({'error': 'Marca al menos una portada'}), 400
    return _start('apply', len(items), _apply(items))


@covers_bp.route('/api/covers/undo', methods=['POST'])
def covers_undo():
    err = api._admin_error(request.get_json(silent=True) or {})
    if err:
        return err
    runs = _runs()
    if not runs:
        return jsonify({'error': 'No hay cambios que deshacer'}), 400
    return _start('undo', 0, _undo(runs[-1]))


@covers_bp.route('/api/covers/stop', methods=['POST'])
def covers_stop():
    err = api._admin_error(request.get_json(silent=True) or {})
    if err:
        return err
    if state.COVER_JOB['active']:
        state.COVER_JOB['cancel_requested'] = True
    return jsonify({'ok': True})
