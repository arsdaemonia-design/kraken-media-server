import json
import os
import sys
import tempfile
import threading
import time
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import app as app_mod
import config
import routes.api as api_mod
from services.auth import create_token, hash_password
import services.database as db_mod
import state


class TestWatchPartyRoomsAndSharedStream(unittest.TestCase):
    def setUp(self):
        self._tmpdir_obj = tempfile.TemporaryDirectory()
        self.tmpdir = self._tmpdir_obj.name
        self._saved = {
            'DB_PATH': db_mod.DB_PATH,
            'USERS_VAULT_PATH': db_mod.USERS_VAULT_PATH,
            'DOWNLOAD_FOLDER': config.DOWNLOAD_FOLDER,
            'THUMBNAILS_FOLDER': config.THUMBNAILS_FOLDER,
            'TEMP_FOLDER': config.TEMP_FOLDER,
            'HLS_TEMP_DIR': config.HLS_TEMP_DIR,
            'HISTORY_FILE': config.HISTORY_FILE,
            'BIB_CACHE_BY_OWNER': dict(api_mod.BIB_CACHE_BY_OWNER),
        }

        self.media_dir = os.path.join(self.tmpdir, 'media')
        self.hls_dir = os.path.join(self.tmpdir, 'hls_tmp')
        os.makedirs(self.media_dir, exist_ok=True)
        os.makedirs(self.hls_dir, exist_ok=True)

        db_mod.DB_PATH = os.path.join(self.tmpdir, 'test_wp.db')
        db_mod.USERS_VAULT_PATH = os.path.join(self.tmpdir, 'users_vault.json')
        config.DOWNLOAD_FOLDER = self.media_dir
        config.THUMBNAILS_FOLDER = os.path.join(self.tmpdir, 'thumbs')
        config.TEMP_FOLDER = os.path.join(self.tmpdir, 'temp')
        config.HLS_TEMP_DIR = self.hls_dir
        config.HISTORY_FILE = os.path.join(self.tmpdir, 'history.json')
        api_mod._clear_library_caches()
        db_mod.init_db(sync_vault=False)

        with state.USERS_LOCK:
            self._saved_users = dict(state.ACTIVE_USERS)
            self._saved_cmds = dict(state.PENDING_COMMANDS)
            self._saved_links = dict(state.REMOTE_CONTROL_LINKS)
            state.ACTIVE_USERS.clear()
            state.PENDING_COMMANDS.clear()
            state.REMOTE_CONTROL_LINKS.clear()
        with state.HLS_LOCK:
            self._saved_hls = dict(state.HLS_SESSIONS)
            self._saved_tokens = dict(state.STREAM_TOKENS)
            state.HLS_SESSIONS.clear()
            state.STREAM_TOKENS.clear()
        with state.WATCH_PARTY_LOCK:
            self._saved_wp = dict(state.WATCH_PARTY_ROOMS)
            state.WATCH_PARTY_ROOMS.clear()

        now = time.time()
        self.movie_rel = 'Movies/Matrix.mkv'
        self.movie_full = os.path.join(self.media_dir, 'Movies', 'Matrix.mkv')
        os.makedirs(os.path.dirname(self.movie_full), exist_ok=True)
        with open(self.movie_full, 'wb') as fh:
            fh.write(b'\x00' * 1024)

        conn = db_mod.get_db()
        for email, sid, uname, is_admin in [
            ('host@kraken.local', 'sid_host', 'HostEder', 1),
            ('g1@kraken.local', 'sid_g1', 'AmigoUno', 0),
            ('g2@kraken.local', 'sid_g2', 'AmigoDos', 0),
            ('g3@kraken.local', 'sid_g3', 'AmigoTres', 0),
            ('stranger@kraken.local', 'sid_stranger', 'Curioso', 0),
        ]:
            conn.execute(
                "INSERT INTO users (email, sid, username, avatar_url, is_superadmin, pin_hash, created_at, role) "
                "VALUES (?, ?, ?, '/avatars/a.png', ?, ?, ?, 'user')",
                (email, sid, uname, is_admin, hash_password('pass12345'), now),
            )
            with state.USERS_LOCK:
                state.ACTIVE_USERS[sid] = {
                    'email': email,
                    'name': uname,
                    'avatar': '/avatars/a.png',
                    'is_superadmin': bool(is_admin),
                    'role': 'admin' if is_admin else 'user',
                    'last_ping': now,
                    'is_speaker': True,
                    'initial': uname[0],
                    'song': '',
                    'path': '',
                    'time': '0',
                    'duration': '7200',
                    'is_playing': False,
                    'media_type': 'video',
                }

        cur = conn.execute(
            "INSERT INTO media (rel_path, folder, full_folder, filename, title, media_type, duration_sec, is_adult, is_hidden) "
            "VALUES (?, 'Movies', 'Movies', 'Matrix.mkv', 'The Matrix', 'video', 7200, 0, 0)",
            (self.movie_rel,),
        )
        self.media_id = cur.lastrowid
        conn.commit()
        conn.close()

        self.client = app_mod.app.test_client()
        self.tok_host = create_token('host@kraken.local', 'HostEder', True, role='admin')
        self.tok_g1 = create_token('g1@kraken.local', 'AmigoUno', False, role='user')
        self.tok_g2 = create_token('g2@kraken.local', 'AmigoDos', False, role='user')
        self.tok_g3 = create_token('g3@kraken.local', 'AmigoTres', False, role='user')
        self.tok_stranger = create_token('stranger@kraken.local', 'Curioso', False, role='user')

    def tearDown(self):
        for k, v in self._saved.items():
            if k == 'DB_PATH':
                db_mod.DB_PATH = v
            elif k == 'USERS_VAULT_PATH':
                db_mod.USERS_VAULT_PATH = v
            elif k == 'BIB_CACHE_BY_OWNER':
                api_mod.BIB_CACHE_BY_OWNER.clear()
                api_mod.BIB_CACHE_BY_OWNER.update(v)
            else:
                setattr(config, k, v)
        with state.USERS_LOCK:
            state.ACTIVE_USERS.clear()
            state.ACTIVE_USERS.update(self._saved_users)
            state.PENDING_COMMANDS.clear()
            state.PENDING_COMMANDS.update(self._saved_cmds)
            state.REMOTE_CONTROL_LINKS.clear()
            state.REMOTE_CONTROL_LINKS.update(self._saved_links)
        with state.HLS_LOCK:
            state.HLS_SESSIONS.clear()
            state.HLS_SESSIONS.update(self._saved_hls)
            state.STREAM_TOKENS.clear()
            state.STREAM_TOKENS.update(self._saved_tokens)
        with state.WATCH_PARTY_LOCK:
            state.WATCH_PARTY_ROOMS.clear()
            state.WATCH_PARTY_ROOMS.update(self._saved_wp)
        self._tmpdir_obj.cleanup()

    def _hdr(self, token):
        return {'Authorization': f'Bearer {token}'}

    def test_invite_does_not_sync_until_guest_accepts(self):
        # 1. Host envía invitación privada a sid_g1
        r = self.client.post(
            '/api/watch-party/create',
            headers=self._hdr(self.tok_host),
            json={
                'mode': 'invite',
                'host_sid': 'sid_host',
                'media_id': self.media_id,
                'path': self.movie_rel,
                'title': 'The Matrix',
                'hls_sid': 'hls_shared_01',
                'time': 420,
                'invite_sid': 'sid_g1',
            },
        )
        self.assertEqual(r.status_code, 200)
        room = r.get_json()['room']
        room_id = room['room_id']
        # Solo el host está en members antes de aceptar
        self.assertEqual([m['sid'] for m in room['members']], ['sid_host'])

        # sid_g1 recibió únicamente invite_watch_party_
        cmds_g1 = state.PENDING_COMMANDS.get('sid_g1', [])
        self.assertTrue(any(c['action'].startswith('invite_watch_party_') for c in cmds_g1))
        state.PENDING_COMMANDS['sid_g1'] = []

        # 2. Si el host da play/seek ANTES de que sid_g1 acepte, NO le llega ningún watch_party_sync_
        r_sync = self.client.post(
            '/api/watch-party/control',
            headers=self._hdr(self.tok_host),
            json={'room_id': room_id, 'sid': 'sid_host', 'kind': 'sync', 'action': 'play', 'time': 425},
        )
        self.assertEqual(r_sync.status_code, 200)
        self.assertEqual(r_sync.get_json()['delivered'], 0)
        self.assertEqual(state.PENDING_COMMANDS.get('sid_g1', []), [])

        # 3. Un extraño no invitado NO puede entrar a una invitación privada
        r_stranger = self.client.post(
            '/api/watch-party/join',
            headers=self._hdr(self.tok_stranger),
            json={'room_id': room_id, 'sid': 'sid_stranger', 'name': 'Curioso'},
        )
        self.assertEqual(r_stranger.status_code, 403)

        # 4. Cuando sid_g1 acepta voluntariamente, ahora sí recibe los sync siguientes
        r_join = self.client.post(
            '/api/watch-party/join',
            headers=self._hdr(self.tok_g1),
            json={'room_id': room_id, 'sid': 'sid_g1', 'name': 'AmigoUno'},
        )
        self.assertEqual(r_join.status_code, 200)
        self.assertEqual(r_join.get_json()['room']['member_count'], 2)

        r_sync2 = self.client.post(
            '/api/watch-party/control',
            headers=self._hdr(self.tok_host),
            json={'room_id': room_id, 'sid': 'sid_host', 'kind': 'sync', 'action': 'pause', 'time': 430},
        )
        self.assertEqual(r_sync2.status_code, 200)
        self.assertEqual(r_sync2.get_json()['delivered'], 1)
        self.assertTrue(any(c['action'].startswith('watch_party_sync_') for c in state.PENDING_COMMANDS.get('sid_g1', [])))

    def test_room_mode_three_plus_viewers_share_single_hls_stream_and_prevent_collisions(self):
        # Preparar una única sesión HLS activa del organizador con playlist y segmento
        shared_sid = 'hls_room_master_1'
        sess_dir = os.path.join(self.hls_dir, shared_sid)
        os.makedirs(sess_dir, exist_ok=True)
        with open(os.path.join(sess_dir, 'playlist.m3u8'), 'w', encoding='utf-8') as pf:
            pf.write('#EXTM3U\n#EXT-X-VERSION:3\n#EXT-X-TARGETDURATION:5\n#EXTINF:4.000,\nseg_00000.ts\n#EXT-X-ENDLIST\n')
        with open(os.path.join(sess_dir, 'seg_00000.ts'), 'wb') as sf:
            sf.write(b'TS_SEGMENT_DATA_12345')

        with state.HLS_LOCK:
            state.HLS_SESSIONS[shared_sid] = {
                'path': sess_dir,
                'process': None,
                'lock': threading.Lock(),
                'last_activity': time.time(),
                'audio_tracks': [{'language': 'Inglés', 'title': 'Original'}, {'language': 'Español', 'title': 'Latino'}],
                'selected_audio_track': 0,
                'current_video': self.movie_full,
                'duration': 7200.0,
                'virtual_vod': True,
                'total_segs': 1800,
                'current_seg_base': 0,
                'seg_ext': 'ts',
                'analysis': {'embedded_subtitles': []},
            }

        # 1. Host abre Modo Sala pública (3+ personas) con control exclusivo del organizador
        r_open = self.client.post(
            '/api/watch-party/create',
            headers=self._hdr(self.tok_host),
            json={
                'mode': 'room',
                'host_sid': 'sid_host',
                'media_id': self.media_id,
                'path': self.movie_rel,
                'title': 'The Matrix',
                'hls_sid': shared_sid,
                'audio_track': 0,
                'time': 600,
                'host_only_control': True,
            },
        )
        self.assertEqual(r_open.status_code, 200)
        room_id = r_open.get_json()['room']['room_id']

        # Verificar que /status publica la Sala en watch_party_rooms
        r_status = self.client.get('/status?sid=sid_g1', headers=self._hdr(self.tok_g1))
        self.assertEqual(r_status.status_code, 200)
        pub_rooms = r_status.get_json().get('watch_party_rooms', [])
        self.assertEqual(len(pub_rooms), 1)
        self.assertEqual(pub_rooms[0]['room_id'], room_id)

        # 2. 3 amigos se unen a la Sala (total = 4 viendo) y se enganchan al MISMO stream HLS
        for g_sid, g_name, g_tok in [
            ('sid_g1', 'AmigoUno', self.tok_g1),
            ('sid_g2', 'AmigoDos', self.tok_g2),
            ('sid_g3', 'AmigoTres', self.tok_g3),
        ]:
            rj = self.client.post(
                '/api/watch-party/join',
                headers=self._hdr(g_tok),
                json={'room_id': room_id, 'sid': g_sid, 'name': g_name},
            )
            self.assertEqual(rj.status_code, 200)

            rt = self.client.post(
                '/api/stream/token',
                headers=self._hdr(g_tok),
                json={'id': self.media_id, 'session_id': shared_sid},
            )
            self.assertEqual(rt.status_code, 200)
            stream_tok = rt.get_json()['token']

            rp = self.client.get(
                f'/api/hls/play?id={self.media_id}&token={stream_tok}&sid={g_sid}&caller_sid={g_sid}&shared_sid={shared_sid}&start=600',
                headers=self._hdr(g_tok),
            )
            self.assertEqual(rp.status_code, 200)
            pdata = rp.get_json()
            self.assertTrue(pdata.get('shared_stream'))
            self.assertEqual(pdata.get('session_id'), shared_sid)

            # Cada invitado puede descargar playlist y el mismo segmento .ts con su propio token
            rm3u8 = self.client.get(f'/hls/{shared_sid}/playlist.m3u8?token={stream_tok}')
            self.assertEqual(rm3u8.status_code, 200)
            rseg = self.client.get(f'/hls/{shared_sid}/seg_00000.ts?token={stream_tok}')
            self.assertEqual(rseg.status_code, 200)
            self.assertEqual(rseg.data, b'TS_SEGMENT_DATA_12345')

        # Sigue habiendo exactamente 1 sola sesión HLS en el servidor
        self.assertEqual(len(state.HLS_SESSIONS), 1)

        # 3. Choque 1: Un invitado intentando pausar o cambiar audio es bloqueado (403)
        r_bad_sync = self.client.post(
            '/api/watch-party/control',
            headers=self._hdr(self.tok_g2),
            json={'room_id': room_id, 'sid': 'sid_g2', 'kind': 'sync', 'action': 'pause', 'time': 610},
        )
        self.assertEqual(r_bad_sync.status_code, 403)

        r_bad_aud = self.client.post(
            '/api/watch-party/control',
            headers=self._hdr(self.tok_g2),
            json={'room_id': room_id, 'sid': 'sid_g2', 'kind': 'stream_changed', 'hls_sid': 'hack', 'audio_track': 1},
        )
        self.assertEqual(r_bad_aud.status_code, 403)

        # 4. Choque 2: Un invitado cerrando su pestaña NO mata el stream compartido de los demás
        r_stop_guest = self.client.post(f'/api/hls/stop?sid={shared_sid}&caller_sid=sid_g1')
        self.assertEqual(r_stop_guest.status_code, 200)
        self.assertTrue(r_stop_guest.get_json().get('shared_kept'))
        self.assertIn(shared_sid, state.HLS_SESSIONS)

        # 5. Chat grupal llega a los otros 3 miembros de la Sala
        for s_k in ('sid_host', 'sid_g1', 'sid_g2', 'sid_g3'):
            state.PENDING_COMMANDS[s_k] = []

        r_chat = self.client.post(
            '/api/watch-party/control',
            headers=self._hdr(self.tok_g2),
            json={'room_id': room_id, 'sid': 'sid_g2', 'kind': 'chat', 'text': '¡Tremenda escena!', 'sender_name': 'AmigoDos'},
        )
        self.assertEqual(r_chat.status_code, 200)
        self.assertEqual(r_chat.get_json()['delivered'], 3)
        for target_k in ('sid_host', 'sid_g1', 'sid_g3'):
            self.assertTrue(any(c['action'].startswith('party_chat_') for c in state.PENDING_COMMANDS.get(target_k, [])))

        # 6. Organizador cambia idioma -> propaga watch_party_stream_changed_ a los 3 invitados
        r_aud = self.client.post(
            '/api/watch-party/control',
            headers=self._hdr(self.tok_host),
            json={
                'room_id': room_id,
                'sid': 'sid_host',
                'kind': 'stream_changed',
                'hls_sid': 'hls_room_es_2',
                'audio_track': 1,
                'audio_label': 'Español Latino',
                'time': 640,
            },
        )
        self.assertEqual(r_aud.status_code, 200)
        self.assertEqual(r_aud.get_json()['delivered'], 3)
        for target_k in ('sid_g1', 'sid_g2', 'sid_g3'):
            self.assertTrue(any(c['action'].startswith('watch_party_stream_changed_') for c in state.PENDING_COMMANDS.get(target_k, [])))

        # 7. Organizador cierra la Sala -> notifica watch_party_closed_ a los 3 invitados
        r_close = self.client.post(
            '/api/watch-party/leave',
            headers=self._hdr(self.tok_host),
            json={'room_id': room_id, 'sid': 'sid_host'},
        )
        self.assertEqual(r_close.status_code, 200)
        self.assertTrue(r_close.get_json().get('closed'))
        self.assertNotIn(room_id, state.WATCH_PARTY_ROOMS)
        for target_k in ('sid_g1', 'sid_g2', 'sid_g3'):
            self.assertTrue(any(c['action'].startswith('watch_party_closed_') for c in state.PENDING_COMMANDS.get(target_k, [])))

    def test_cineclub_guest_no_account_controls_and_single_stream(self):
        shared_sid = 'hls_cineclub_1'
        sess_dir = os.path.join(self.hls_dir, shared_sid)
        os.makedirs(sess_dir, exist_ok=True)
        with open(os.path.join(sess_dir, 'playlist.m3u8'), 'w', encoding='utf-8') as pf:
            pf.write('#EXTM3U\n#EXT-X-VERSION:3\n#EXT-X-TARGETDURATION:5\n#EXTINF:4.000,\nseg_00000.ts\n#EXT-X-ENDLIST\n')
        with open(os.path.join(sess_dir, 'seg_00000.ts'), 'wb') as sf:
            sf.write(b'CINECLUB_TS')

        with state.HLS_LOCK:
            state.HLS_SESSIONS[shared_sid] = {
                'path': sess_dir,
                'process': None,
                'lock': threading.Lock(),
                'last_activity': time.time(),
                'audio_tracks': [{'language': 'Español', 'title': 'Latino'}],
                'selected_audio_track': 0,
                'current_video': self.movie_full,
                'duration': 7200.0,
                'virtual_vod': True,
                'total_segs': 1800,
                'current_seg_base': 0,
                'seg_ext': 'ts',
                'analysis': {'embedded_subtitles': []},
            }

        # 1. Host crea Sala Cineclub con acceso sin cuenta
        r_create = self.client.post(
            '/api/watch-party/create',
            headers=self._hdr(self.tok_host),
            json={
                'mode': 'room',
                'host_sid': 'sid_host',
                'media_id': self.media_id,
                'path': self.movie_rel,
                'title': 'The Matrix',
                'hls_sid': shared_sid,
                'quality': '720p',
                'guest_access': True,
                'host_only_control': True,
            },
        )
        self.assertEqual(r_create.status_code, 200)
        room = r_create.get_json()['room']
        room_id = room['room_id']
        room_code = room['room_code']
        self.assertEqual(len(room_code), 6)

        # Página pública /sala/<code>
        r_page = self.client.get(f'/sala/{room_code}')
        self.assertEqual(r_page.status_code, 200)
        self.assertIn('Kraken Cineclub', r_page.get_data(as_text=True))

        # 2. Invitado sin cuenta entra con solo apodo
        r_gj = self.client.post('/api/watch-party/guest-join', json={'code': room_code, 'name': 'InvitadoSinCuenta'})
        self.assertEqual(r_gj.status_code, 200)
        gj = r_gj.get_json()
        guest_tok = gj['guest_token']
        stream_tok = gj['stream_token']
        guest_sid = gj['sid']
        self.assertEqual(gj['playback']['shared_sid'], shared_sid)
        self.assertEqual(len(state.HLS_SESSIONS), 1)

        # Segmento .ts de sala lleva Cache-Control: public, max-age=120
        r_seg = self.client.get(f'/hls/{shared_sid}/seg_00000.ts?token={stream_tok}')
        self.assertEqual(r_seg.status_code, 200)
        self.assertIn('max-age=120', r_seg.headers.get('Cache-Control', ''))

        # Si la sala no convierte el video, el invitado lee el archivo directamente
        direct = f'/api/watch-party/guest-direct-stream?code={room_code}&guest_token={guest_tok}'
        r_dir = self.client.get(direct, headers={'Range': 'bytes=0-3'})
        self.assertEqual((r_dir.status_code, len(r_dir.data)), (206, 4))
        self.assertTrue(r_dir.mimetype.startswith('video/'))
        self.assertEqual(self.client.get(direct + 'x').status_code, 403)

        # 3. Invitado intenta pausar (sin auth Kraken) -> bloqueado (401/403)
        r_bad = self.client.post('/api/watch-party/control', json={
            'room_id': room_id, 'sid': guest_sid, 'kind': 'sync', 'action': 'pause', 'time': 50,
        })
        self.assertIn(r_bad.status_code, (401, 403))

        # 4. Lock room rechaza nuevos invitados sin cuenta (403)
        r_lock = self.client.post('/api/watch-party/control', headers=self._hdr(self.tok_host), json={
            'room_id': room_id, 'sid': 'sid_host', 'kind': 'lock_room', 'locked': True,
        })
        self.assertEqual(r_lock.status_code, 200)
        r_gj2 = self.client.post('/api/watch-party/guest-join', json={'code': room_code, 'name': 'Tarde'})
        self.assertEqual(r_gj2.status_code, 403)

        # 5. change_media cambia al siguiente episodio y actualiza token del invitado
        r_cm = self.client.post('/api/watch-party/control', headers=self._hdr(self.tok_host), json={
            'room_id': room_id,
            'sid': 'sid_host',
            'kind': 'change_media',
            'path': 'Movies/Matrix2.mkv',
            'title': 'The Matrix Reloaded',
            'hls_sid': 'hls_cineclub_2',
            'quality': '720p',
        })
        self.assertEqual(r_cm.status_code, 200)
        self.assertEqual(r_cm.get_json()['room']['title'], 'The Matrix Reloaded')
        self.assertEqual(state.STREAM_TOKENS[stream_tok]['shared_sid'], 'hls_cineclub_2')

        # 6. kick expulsa al invitado y revoca su stream_token / guest_token
        r_kick = self.client.post('/api/watch-party/control', headers=self._hdr(self.tok_host), json={
            'room_id': room_id, 'sid': 'sid_host', 'kind': 'kick', 'target_sid': guest_sid,
        })
        self.assertEqual(r_kick.status_code, 200)
        self.assertEqual(self.client.get(f'/api/watch-party/guest-state?code={room_code}&guest_token={guest_tok}').status_code, 403)
        self.assertEqual(self.client.get(f'/hls/{shared_sid}/seg_00000.ts?token={stream_tok}').status_code, 403)

    def test_public_vs_private_room_visibility_and_code_join(self):
        # 1. Sala pública aparece en /status y permite join por room_id
        r_pub = self.client.post(
            '/api/watch-party/create',
            headers=self._hdr(self.tok_host),
            json={
                'mode': 'room',
                'host_sid': 'sid_host',
                'media_id': self.media_id,
                'path': self.movie_rel,
                'title': 'The Matrix Pública',
                'hls_sid': 'hls_pub_1',
                'is_private': False,
            },
        )
        self.assertEqual(r_pub.status_code, 200)
        pub_room = r_pub.get_json()['room']
        pub_id = pub_room['room_id']
        self.assertFalse(pub_room['is_private'])

        st_pub = self.client.get('/status?sid=sid_g1', headers=self._hdr(self.tok_g1)).get_json()
        self.assertTrue(any(r['room_id'] == pub_id for r in st_pub.get('watch_party_rooms', [])))

        r_join_pub = self.client.post(
            '/api/watch-party/join',
            headers=self._hdr(self.tok_g1),
            json={'room_id': pub_id, 'sid': 'sid_g1', 'name': 'AmigoUno'},
        )
        self.assertEqual(r_join_pub.status_code, 200)

        # 2. Cambiar sala a privada -> se oculta en /status para no invitados, bloquea join sin código y permite join con room_code
        r_priv = self.client.post(
            '/api/watch-party/control',
            headers=self._hdr(self.tok_host),
            json={'room_id': pub_id, 'sid': 'sid_host', 'kind': 'settings', 'is_private': True},
        )
        self.assertEqual(r_priv.status_code, 200)
        priv_room = r_priv.get_json()['room']
        priv_code = priv_room['room_code']
        self.assertTrue(priv_room['is_private'])

        # sid_g2 (no miembro ni invitado) NO la ve en /status
        st_g2 = self.client.get('/status?sid=sid_g2', headers=self._hdr(self.tok_g2)).get_json()
        self.assertFalse(any(r['room_id'] == pub_id for r in st_g2.get('watch_party_rooms', [])))

        # sid_g2 NO puede entrar solo con room_id
        r_join_id_only = self.client.post(
            '/api/watch-party/join',
            headers=self._hdr(self.tok_g2),
            json={'room_id': pub_id, 'sid': 'sid_g2', 'name': 'AmigoDos'},
        )
        self.assertEqual(r_join_id_only.status_code, 403)

        # sid_g2 SÍ puede entrar usando room_code
        r_join_code = self.client.post(
            '/api/watch-party/join',
            headers=self._hdr(self.tok_g2),
            json={'room_code': priv_code, 'sid': 'sid_g2', 'name': 'AmigoDos'},
        )
        self.assertEqual(r_join_code.status_code, 200)
        self.assertEqual(r_join_code.get_json()['room']['room_id'], pub_id)


if __name__ == '__main__':
    unittest.main()
