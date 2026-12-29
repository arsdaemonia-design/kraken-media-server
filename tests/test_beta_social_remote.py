import json
import os
import sys
import tempfile
import time
import unittest
from unittest import mock
from urllib.parse import urlparse, parse_qs

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import app as app_mod
import config
import routes.api as api_mod
from services.auth import create_token, hash_password
import services.database as db_mod
import state


class TestBetaSocialAndRealtimeRemote(unittest.TestCase):
    def setUp(self):
        self._tmpdir_obj = tempfile.TemporaryDirectory()
        self.tmpdir = self._tmpdir_obj.name
        self._saved = {
            'DB_PATH': db_mod.DB_PATH,
            'USERS_VAULT_PATH': db_mod.USERS_VAULT_PATH,
            'DOWNLOAD_FOLDER': config.DOWNLOAD_FOLDER,
            'THUMBNAILS_FOLDER': config.THUMBNAILS_FOLDER,
            'TEMP_FOLDER': config.TEMP_FOLDER,
            'HISTORY_FILE': config.HISTORY_FILE,
            'BIB_CACHE_BY_OWNER': dict(api_mod.BIB_CACHE_BY_OWNER),
        }

        media_dir = os.path.join(self.tmpdir, 'media')
        os.makedirs(media_dir, exist_ok=True)
        db_mod.DB_PATH = os.path.join(self.tmpdir, 'test_beta.db')
        db_mod.USERS_VAULT_PATH = os.path.join(self.tmpdir, 'users_vault.json')
        config.DOWNLOAD_FOLDER = media_dir
        config.THUMBNAILS_FOLDER = os.path.join(self.tmpdir, 'thumbs')
        config.TEMP_FOLDER = os.path.join(self.tmpdir, 'temp')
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
        with state.BLACKLIST_LOCK:
            self._saved_revoked = dict(state.REVOKED_USERS)
            state.REVOKED_USERS.clear()

        now = time.time()
        conn = db_mod.get_db()
        conn.execute(
            "INSERT INTO users (email, sid, username, avatar_url, is_superadmin, pin_hash, created_at, role, trial_expires_at) "
            "VALUES ('skaso@kraken.local', 'sid_admin_1', 'Skaso', '/avatars/a.png', 1, ?, ?, 'admin', NULL)",
            (hash_password('admin12345'), now),
        )
        conn.execute(
            "INSERT INTO users (email, sid, username, avatar_url, is_superadmin, pin_hash, created_at, role, trial_expires_at) "
            "VALUES ('areli@kraken.local', 'sid_beta_1', 'Areli', '/avatars/b.png', 0, ?, ?, 'beta', ?)",
            (hash_password('beta12345'), now, now + 3600),
        )
        conn.execute(
            "INSERT INTO users (email, sid, username, avatar_url, is_superadmin, pin_hash, created_at, role, trial_expires_at) "
            "VALUES ('expired@kraken.local', 'sid_exp_1', 'ExpiredBeta', '/avatars/c.png', 0, ?, ?, 'beta', ?)",
            (hash_password('exp12345'), now - 7200, now - 60),
        )
        conn.execute(
            "INSERT INTO users (email, sid, username, avatar_url, is_superadmin, pin_hash, created_at, role, trial_expires_at) "
            "VALUES ('ederzu@kraken.local', 'sid_user_1', 'Ederzu', '/avatars/d.png', 0, ?, ?, 'user', NULL)",
            (hash_password('user12345'), now),
        )
        conn.commit()
        conn.close()

        self.client = app_mod.app.test_client()
        self.admin_token = create_token('skaso@kraken.local', 'Skaso', True, role='admin')
        self.beta_token = create_token('areli@kraken.local', 'Areli', False, expires_at=now + 3600, role='beta')
        self.expired_jwt = create_token('expired@kraken.local', 'ExpiredBeta', False, expires_at=now - 60, role='beta')
        # Valid JWT signature/exp, but DB trial_expires_at already expired
        self.db_expired_jwt = create_token('expired@kraken.local', 'ExpiredBeta', False, expires_at=now + 3600, role='beta')
        self.user_token = create_token('ederzu@kraken.local', 'Ederzu', False, role='user')

    def tearDown(self):
        with state.USERS_LOCK:
            state.ACTIVE_USERS.clear()
            state.ACTIVE_USERS.update(self._saved_users)
            state.PENDING_COMMANDS.clear()
            state.PENDING_COMMANDS.update(self._saved_cmds)
            state.REMOTE_CONTROL_LINKS.clear()
            state.REMOTE_CONTROL_LINKS.update(self._saved_links)
            state.EVENT_SUBSCRIBERS.pop('sid_sse_test', None)
        with state.BLACKLIST_LOCK:
            state.REVOKED_USERS.clear()
            state.REVOKED_USERS.update(self._saved_revoked)
        db_mod.DB_PATH = self._saved['DB_PATH']
        db_mod.USERS_VAULT_PATH = self._saved['USERS_VAULT_PATH']
        config.DOWNLOAD_FOLDER = self._saved['DOWNLOAD_FOLDER']
        config.THUMBNAILS_FOLDER = self._saved['THUMBNAILS_FOLDER']
        config.TEMP_FOLDER = self._saved['TEMP_FOLDER']
        config.HISTORY_FILE = self._saved['HISTORY_FILE']
        api_mod.BIB_CACHE_BY_OWNER.clear()
        api_mod.BIB_CACHE_BY_OWNER.update(self._saved['BIB_CACHE_BY_OWNER'])
        self._tmpdir_obj.cleanup()

    def test_expired_beta_blocked_across_status_biblioteca_and_control(self):
        # Expired JWT blocked on /status, /biblioteca, /control, /device/control/link
        for tok in (self.expired_jwt, self.db_expired_jwt):
            headers = {'Authorization': f'Bearer {tok}'}
            r_st = self.client.get('/status?sid=sid_exp_1&user=ExpiredBeta', headers=headers)
            self.assertEqual(r_st.status_code, 403)
            self.assertTrue(r_st.get_json().get('expired'))

            r_bib = self.client.get('/biblioteca?fresh=1&owner=expired@kraken.local', headers=headers)
            self.assertEqual(r_bib.status_code, 403)
            self.assertTrue(r_bib.get_json().get('auth_expired'))

            r_ctrl = self.client.post('/control', json={'target': 'sid_admin_1', 'action': 'emoji_🔥'}, headers=headers)
            self.assertEqual(r_ctrl.status_code, 403)

            r_link = self.client.post('/device/control/link', json={'controller_sid': 'sid_exp_1', 'target_sid': 'sid_exp_2'}, headers=headers)
            self.assertEqual(r_link.status_code, 403)

        # Active Beta token succeeds
        ok_headers = {'Authorization': f'Bearer {self.beta_token}'}
        r_ok = self.client.get('/status?sid=sid_beta_1&user=Areli', headers=ok_headers)
        self.assertEqual(r_ok.status_code, 200)
        r_bib_ok = self.client.get('/biblioteca?fresh=1&owner=areli@kraken.local', headers=ok_headers)
        self.assertEqual(r_bib_ok.status_code, 200)

    def test_admin_delete_user_kicks_active_session_over_sse(self):
        with state.USERS_LOCK:
            state.ACTIVE_USERS['sid_user_1'] = {'email': 'ederzu@kraken.local', 'name': 'Ederzu', 'is_superadmin': False}
        sub_q = state.subscribe_session_events('sid_user_1')
        try:
            r = self.client.delete(
                '/api/admin/users/ederzu%40kraken.local',
                headers={'Authorization': f'Bearer {self.admin_token}'},
            )
            self.assertEqual(r.status_code, 200)
            ev = sub_q.get_nowait()
            self.assertEqual(ev.get('action'), 'auth_expired')
            with state.USERS_LOCK:
                self.assertNotIn('sid_user_1', state.ACTIVE_USERS)
        finally:
            state.unsubscribe_session_events('sid_user_1', sub_q)

    def test_social_actions_from_beta_to_admin_and_users_plus_multidevice_delivery(self):
        with state.USERS_LOCK:
            state.ACTIVE_USERS['sid_admin_mac'] = {'email': 'skaso@kraken.local', 'name': 'Skaso', 'is_superadmin': True}
            state.ACTIVE_USERS['sid_admin_phone'] = {'email': 'skaso@kraken.local', 'name': 'Skaso', 'is_superadmin': True}
            state.ACTIVE_USERS['sid_beta_1'] = {'email': 'areli@kraken.local', 'name': 'Areli', 'is_superadmin': False}
            state.ACTIVE_USERS['sid_user_1'] = {'email': 'ederzu@kraken.local', 'name': 'Ederzu', 'is_superadmin': False}

        beta_headers = {'Authorization': f'Bearer {self.beta_token}'}

        # All social actions from Beta -> Admin must succeed AND reach BOTH admin sessions
        for act in (
            'msg_Hola%20Skaso',
            'recommend_{"title":"Test","artist":"Band","path":"a.mp3"}',
            'invite_watch_party_{"title":"Matrix","path":"v.mp4"}',
            'emoji_🔥',
        ):
            res = self.client.post(
                '/control',
                json={
                    'target': 'sid_admin_mac',
                    'action': act,
                    'from_name': 'Areli',
                    'from_email': 'areli@kraken.local',
                    'from_sid': 'sid_beta_1',
                },
                headers=beta_headers,
            )
            self.assertEqual(res.status_code, 200, f"Failed social action {act}")
            data = res.get_json()
            self.assertEqual(data.get('status'), 'sent')
            self.assertEqual(data.get('delivered_to'), 2)

        # party_joined_ and watch_party_sync_ from Beta -> User also allowed
        for act in ('party_joined_{"sid":"sid_beta_1"}', 'watch_party_sync_{"action":"play","time":10}'):
            res = self.client.post(
                '/control',
                json={
                    'target': 'sid_user_1',
                    'action': act,
                    'from_name': 'Areli',
                    'from_email': 'areli@kraken.local',
                    'from_sid': 'sid_beta_1',
                },
                headers=beta_headers,
            )
            self.assertEqual(res.status_code, 200)

        # Hardware / playback hijacking from Beta -> Admin MUST remain blocked (403)
        for blocked_act in ('play', 'pause', 'seek_to_25', 'set_volume_0.5', 'play_media_{"path":"x.mp3"}'):
            res = self.client.post(
                '/control',
                json={
                    'target': 'sid_admin_mac',
                    'action': blocked_act,
                    'from_name': 'Areli',
                    'from_email': 'areli@kraken.local',
                    'from_sid': 'sid_beta_1',
                },
                headers=beta_headers,
            )
            self.assertEqual(res.status_code, 403, f"Expected 403 for {blocked_act}")

        # Verify both admin sessions received commands in PENDING_COMMANDS
        with state.USERS_LOCK:
            mac_actions = [c['action'] for c in state.PENDING_COMMANDS.get('sid_admin_mac', [])]
            phone_actions = [c['action'] for c in state.PENDING_COMMANDS.get('sid_admin_phone', [])]
        self.assertEqual(len(mac_actions), 4)
        self.assertEqual(len(phone_actions), 4)
        self.assertEqual(mac_actions, phone_actions)

    def test_sse_events_stream_delivers_and_cleans_up(self):
        state.enqueue_session_command('sid_sse_test', {'action': 'emoji_🎉', 'from_name': 'Skaso'})
        resp = self.client.get('/api/events?sid=sid_sse_test')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.mimetype, 'text/event-stream')
        self.assertIn('no-cache', resp.headers.get('Cache-Control', ''))
        self.assertEqual(resp.headers.get('X-Accel-Buffering'), 'no')

        it = iter(resp.response)
        # Lo primero es un saludo: así la pantalla sabe al instante que la conexión sirve.
        self.assertTrue(next(it).decode('utf-8').startswith(':'))
        chunk = next(it).decode('utf-8')
        resp.close()

        self.assertTrue(chunk.startswith('data: '))
        payload = json.loads(chunk[len('data: '):].strip())
        self.assertEqual(payload['action'], 'emoji_🎉')
        self.assertIn('id', payload)

        with state.USERS_LOCK:
            # La orden sigue pendiente para /status: si el aviso en vivo se pierde, llega igual.
            pending = state.PENDING_COMMANDS.get('sid_sse_test', [])
            self.assertEqual([c['id'] for c in pending], [payload['id']])
            self.assertNotIn('sid_sse_test', state.EVENT_SUBSCRIBERS)

    def test_event_streams_are_capped_and_released(self):
        with mock.patch.object(state, 'MAX_EVENT_STREAMS', 2):
            opened = [self.client.get(f'/api/events?sid=sid_cap_{i}') for i in range(2)]
            self.assertEqual([r.status_code for r in opened], [200, 200])
            self.assertEqual(self.client.get('/api/events?sid=sid_cap_x').status_code, 503)
            # Cerrar sin haber leído nada también debe liberar el sitio.
            opened[0].close()
            again = self.client.get('/api/events?sid=sid_cap_x')
            self.assertEqual(again.status_code, 200)
            again.close()
            opened[1].close()
        with state.USERS_LOCK:
            self.assertFalse([k for k in state.EVENT_SUBSCRIBERS if k.startswith('sid_cap_')])

    def test_deleted_user_jwt_immediately_blocked_and_no_ghost_session(self):
        # User holds a freshly issued JWT before being deleted
        del_res = self.client.delete(
            '/api/admin/users/ederzu%40kraken.local',
            headers={'Authorization': f'Bearer {self.admin_token}'},
        )
        self.assertEqual(del_res.status_code, 200)

        user_headers = {'Authorization': f'Bearer {self.user_token}'}
        r_st = self.client.get('/status?sid=sid_ghost_1&user=Ederzu', headers=user_headers)
        self.assertEqual(r_st.status_code, 403)
        self.assertTrue(r_st.get_json().get('auth_expired'))

        r_bib = self.client.get('/biblioteca?fresh=1&owner=ederzu@kraken.local', headers=user_headers)
        self.assertEqual(r_bib.status_code, 403)
        self.assertTrue(r_bib.get_json().get('auth_expired'))

        r_ctrl = self.client.post('/control', json={'target': 'sid_admin_1', 'action': 'emoji_🔥'}, headers=user_headers)
        self.assertEqual(r_ctrl.status_code, 403)

        r_link = self.client.post('/device/control/link', json={'controller_sid': 'sid_ghost_1', 'target_sid': 'sid_admin_1'}, headers=user_headers)
        self.assertEqual(r_link.status_code, 403)

        with state.USERS_LOCK:
            self.assertNotIn('sid_ghost_1', state.ACTIVE_USERS)

    def test_beta_invite_zero_hours_defaults_to_72h(self):
        res = self.client.post(
            '/api/admin/invite',
            headers={'Authorization': f'Bearer {self.admin_token}'},
            json={'is_beta': True, 'trial_hours': 0, 'duration_minutes': 60},
        )
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertTrue(data.get('is_beta'))
        self.assertEqual(data.get('trial_hours'), 72.0)

        reg = self.client.post(
            '/api/auth/register',
            json={'username': 'Nuevo Beta', 'password': 'MiClaveSegura99', 'invite_code': data['code']},
        )
        self.assertEqual(reg.status_code, 200)
        reg_data = reg.get_json()
        self.assertEqual(reg_data.get('role'), 'beta')
        # Should expire ~72 hours in the future, not 0 seconds
        self.assertGreater(reg_data.get('trial_expires_at', 0), time.time() + 70 * 3600)

    def test_unauthenticated_sender_cannot_control_or_link_and_party_joined_forwards(self):
        with state.USERS_LOCK:
            state.ACTIVE_USERS['sid_target_tv'] = {'email': 'skaso@kraken.local', 'name': 'Skaso', 'is_superadmin': True}
            state.ACTIVE_USERS['sid_ctrl_phone'] = {'email': 'skaso@kraken.local', 'name': 'Skaso', 'is_superadmin': True}
            state.ACTIVE_USERS['sid_anon'] = {'email': '', 'name': 'Invitado', 'is_superadmin': False}
            state.REMOTE_CONTROL_LINKS['sid_ctrl_phone'] = 'sid_target_tv'

        r_ctrl = self.client.post('/control', json={
            'target': 'sid_target_tv',
            'action': 'pause',
            'from_sid': 'sid_anon',
            'from_email': '',
        })
        self.assertEqual(r_ctrl.status_code, 403)

        r_link = self.client.post('/device/control/link', json={
            'controller_sid': 'sid_anon',
            'target_sid': 'sid_target_tv',
        })
        self.assertEqual(r_link.status_code, 403)

        r_join = self.client.post(
            '/control',
            json={
                'target': 'sid_target_tv',
                'action': 'party_joined_{"sid":"sid_beta_1","name":"Areli"}',
                'from_sid': 'sid_beta_1',
                'from_email': 'areli@kraken.local',
                'from_name': 'Areli',
            },
            headers={'Authorization': f'Bearer {self.beta_token}'},
        )
        self.assertEqual(r_join.status_code, 200)
        self.assertEqual(r_join.get_json().get('delivered_to'), 2)
        with state.USERS_LOCK:
            self.assertTrue(any(c['action'].startswith('party_joined_') for c in state.PENDING_COMMANDS.get('sid_ctrl_phone', [])))

    def test_status_exposes_download_completed_at_field(self):
        self.assertIn('completed_at', state.progress_status)
        prev_status = dict(state.progress_status)
        try:
            state.progress_status['percent'] = '100%'
            state.progress_status['active'] = False
            state.progress_status['completed_at'] = 123456.78
            res = self.client.get(
                '/status?sid=sid_user_1&user=Ederzu',
                headers={'Authorization': f'Bearer {self.user_token}'},
            )
            self.assertEqual(res.status_code, 200)
            payload = res.get_json()
            self.assertEqual(payload.get('percent'), '100%')
            self.assertAlmostEqual(float(payload.get('completed_at', 0)), 123456.78, places=2)
        finally:
            state.progress_status.clear()
            state.progress_status.update(prev_status)

    def test_admin_dashboard_rbac_and_telemetry(self):
        # 1. Sin autenticación -> 401
        r_unauth = self.client.get('/api/admin/dashboard')
        self.assertEqual(r_unauth.status_code, 401)

        # 2. Usuario normal y usuario beta -> 403
        r_user = self.client.get('/api/admin/dashboard', headers={'Authorization': f'Bearer {self.user_token}'})
        self.assertEqual(r_user.status_code, 403)
        r_beta = self.client.get('/api/admin/dashboard', headers={'Authorization': f'Bearer {self.beta_token}'})
        self.assertEqual(r_beta.status_code, 403)

        # 3. Insertar actividad reciente en play_history y reportar stream activo
        conn = db_mod.get_db()
        try:
            conn.execute(
                "INSERT INTO play_history (user_email, media_path, played_at, duration_watched) VALUES (?, ?, ?, ?)",
                ('user@test.local', 'Music/DemoTrack.mp3', 1763740000.0, 95),
            )
            conn.commit()
        finally:
            conn.close()

        self.client.get(
            '/status?sid=sid_user_stream&user=Ederzu&song=PeliculaDemo&is_playing=true&media_type=video&time=120&duration=600&device_name=Pixel',
            headers={'Authorization': f'Bearer {self.user_token}'},
        )
        r_admin = self.client.get('/api/admin/dashboard', headers={'Authorization': f'Bearer {self.admin_token}'})
        self.assertEqual(r_admin.status_code, 200)
        d = r_admin.get_json()
        self.assertTrue(d.get('ok'))
        for key in ('summary', 'streams', 'storage', 'system', 'beta_alerts', 'recent_activity'):
            self.assertIn(key, d)
        self.assertEqual(d['summary'].get('playing_streams'), 1)
        self.assertEqual(len(d['streams']), 1)
        self.assertEqual(d['streams'][0].get('playback_mode'), 'Direct Play')
        self.assertGreaterEqual(len(d['beta_alerts']), 2)
        self.assertGreaterEqual(len(d['recent_activity']), 1)
        self.assertEqual(d['recent_activity'][0].get('title'), 'DemoTrack.mp3')

    def test_security_hardening_tv_favorites_and_windows_parity(self):
        # 1. Bloquear descarga de kraken.db, archivos .py/.json u ocultos en /descargas/
        db_file = os.path.join(config.DOWNLOAD_FOLDER, 'kraken.db')
        with open(db_file, 'wb') as f:
            f.write(b'SQLite format 3\x00')
        r_db = self.client.get('/descargas/kraken.db')
        self.assertEqual(r_db.status_code, 403)

        # 2. Bloquear SSRF en /proxy_thumb hacia localhost / red privada
        r_ssrf = self.client.get('/proxy_thumb?url=http://127.0.0.1:7777/api/status')
        self.assertEqual(r_ssrf.status_code, 403)

        # 3. Aislamiento de perfil, playlists y endpoints admin por usuario
        user_headers = {'Authorization': f'Bearer {self.user_token}'}
        r_prof_other = self.client.post(
            '/api/user/profile',
            json={'email': 'skaso@kraken.local', 'username': 'Hack'},
            headers=user_headers,
        )
        self.assertEqual(r_prof_other.status_code, 403)

        r_prof_bad_avatar = self.client.post(
            '/api/user/profile',
            json={'email': 'ederzu@kraken.local', 'avatar_url': 'https://evil.example/x.png'},
            headers=user_headers,
        )
        self.assertEqual(r_prof_bad_avatar.status_code, 400)

        r_prof_ok = self.client.post(
            '/api/user/profile',
            json={'email': 'ederzu@kraken.local', 'username': 'Ederzu2', 'avatar_url': '/avatars/d.png'},
            headers=user_headers,
        )
        self.assertEqual(r_prof_ok.status_code, 200)

        r_pl_create_other = self.client.post(
            '/playlist/create',
            json={'name': 'HijackList', 'owner': 'skaso@kraken.local'},
            headers=user_headers,
        )
        self.assertEqual(r_pl_create_other.status_code, 403)

        r_pl_del_other = self.client.post(
            '/playlist/delete',
            json={'name': 'PublicList', 'owner': 'public'},
            headers=user_headers,
        )
        self.assertEqual(r_pl_del_other.status_code, 403)

        self.assertEqual(self.client.get('/api/logs', headers=user_headers).status_code, 403)
        self.assertEqual(self.client.post('/analizar', json={'url': 'https://example.com'}, headers=user_headers).status_code, 403)

        # 4. Android TV: playlist virtual Mis Favoritos y bloqueo beta expirado
        conn = db_mod.get_db()
        try:
            conn.execute(
                "INSERT INTO media (rel_path, filename, folder, full_folder, media_type, title, artist, album, duration_sec, rating) "
                "VALUES ('Musica/FavSong.mp3', 'FavSong.mp3', 'Musica', 'Musica', 'audio', 'Fav Song', 'Fav Artist', 'Fav Album', 180, 1)"
            )
            conn.commit()
        finally:
            conn.close()

        r_tv_lib = self.client.get('/api/tv/music/library?offset=0&limit=20', headers=user_headers)
        self.assertEqual(r_tv_lib.status_code, 200)
        tv_playlists = r_tv_lib.get_json().get('playlists', [])
        self.assertTrue(any(p.get('id') == '__favorites__' and p.get('track_count') == 1 for p in tv_playlists))

        r_tv_fav = self.client.get('/api/tv/music/playlists/__favorites__', headers=user_headers)
        self.assertEqual(r_tv_fav.status_code, 200)
        self.assertEqual(r_tv_fav.get_json().get('playlist_name'), '❤️ Mis Favoritos')
        self.assertEqual(len(r_tv_fav.get_json().get('items', [])), 1)

        r_tv_exp = self.client.get('/api/tv/music/library', headers={'Authorization': f'Bearer {self.db_expired_jwt}'})
        self.assertEqual(r_tv_exp.status_code, 401)

        # 5. Paridad Offline en GET / (sin filtrar SUPERADMIN_EMAIL) y Dashboard load_label estilo Windows
        r_idx = self.client.get('/')
        self.assertEqual(r_idx.status_code, 200)
        html_body = r_idx.get_data(as_text=True)
        from services.offline_template import OFFLINE_VERSION as _offline_ver
        self.assertIn('id="view-offline"', html_body)
        self.assertRegex(html_body, r'OFFLINE_VERSION = (window\.OFFLINE_VERSION \|\| )?"' + _offline_ver.replace('.', r'\.') + '"')
        self.assertIn('window.MY_EMAIL = window.MY_EMAIL || ""', html_body)

        orig_getloadavg = getattr(os, 'getloadavg', None)
        if hasattr(os, 'getloadavg'):
            delattr(os, 'getloadavg')
        try:
            r_dash = self.client.get('/api/admin/dashboard', headers={'Authorization': f'Bearer {self.admin_token}'})
            self.assertEqual(r_dash.status_code, 200)
            dash_sys = r_dash.get_json().get('system', {})
            self.assertTrue(dash_sys.get('load_label'))
        finally:
            if orig_getloadavg is not None:
                os.getloadavg = orig_getloadavg

    def test_v50220_startup_none_guards_spotify_api_and_setup_status_flags(self):
        """recalcular_mixes con None no crashea, Spotify API pagina >100 y /api/setup/status solo expone flags."""
        from services.library import recalcular_mixes
        import routes.api as api_mod
        from unittest.mock import patch, MagicMock

        # 1. NoneType guardado en SQLite no debe lanzar TypeError en recalcular_mixes
        mock_files = [
            {
                'type': 'audio',
                'path': f'Musica/Track_{i}.mp3',
                'artist': f'Artist {i % 3}',
                'genre': 'Rock',
                'rating': 1 if i == 0 else None,
                'play_count': None if i % 2 == 0 else 3,
                'last_played': None,
                'date': None if i == 1 else 1700000000.0 + i,
                'bpm': None,
                'energy': None,
            }
            for i in range(12)
        ]
        mixes = recalcular_mixes(mock_files)
        self.assertIsInstance(mixes, list)
        self.assertTrue(any(m.get('id') == 'smart_gems' for m in mixes))

        # 2. Guardar credenciales/keys en runtime_config y verificar que /api/setup/status solo expone booleanos
        orig_runtime_file = api_mod._RUNTIME_CONFIG_FILE
        tmp_cfg = os.path.join(self.tmpdir, 'runtime_cfg_v50220.json')
        api_mod._RUNTIME_CONFIG_FILE = tmp_cfg
        api_mod._reset_spotify_token_cache()
        try:
            api_mod._save_runtime_config('pin', '3041')
            r_save = self.client.post(
                '/api/settings',
                json={
                    'pin': '3041',
                    'spotify_client_id': 'sp_id_secret_xyz',
                    'spotify_client_secret': 'sp_sec_secret_xyz',
                    'tmdb_api_key': 'tmdb_secret_xyz',
                    'lastfm_api_key': 'lastfm_secret_xyz',
                    'subdl_api_key': 'subdl_secret_xyz',
                },
            )
            self.assertEqual(r_save.status_code, 200)

            r_st = self.client.get('/api/setup/status')
            self.assertEqual(r_st.status_code, 200)
            st_text = r_st.get_data(as_text=True)
            st_json = r_st.get_json()
            self.assertTrue(st_json.get('has_spotify_api'))
            self.assertTrue(st_json.get('has_tmdb_api_key'))
            self.assertTrue(st_json.get('has_lastfm_api_key'))
            self.assertTrue(st_json.get('has_subdl_api_key'))
            for leaked in ('sp_id_secret_xyz', 'sp_sec_secret_xyz', 'tmdb_secret_xyz', 'lastfm_secret_xyz', 'subdl_secret_xyz'):
                self.assertNotIn(leaked, st_text)

            # 3. OAuth init -> callback guarda spotify_refresh_token sin filtrar secretos en /api/setup/status
            oauth_init_res = self.client.post(
                '/api/spotify/oauth/init',
                json={'pin': '3041'},
                headers={'Authorization': f'Bearer {self.admin_token}'},
            )
            self.assertEqual(oauth_init_res.status_code, 200)
            init_json = oauth_init_res.get_json()
            self.assertTrue(init_json.get('ok'))
            parsed_auth = urlparse(init_json.get('auth_url', ''))
            state_val = parse_qs(parsed_auth.query).get('state', [''])[0]
            self.assertTrue(state_val)

            oauth_tok_resp = MagicMock(status_code=200)
            oauth_tok_resp.json.return_value = {
                'access_token': 'user_tok_init',
                'refresh_token': 'refresh_tok_secret_xyz',
                'expires_in': 3600,
            }
            with patch.object(api_mod.requests, 'post', return_value=oauth_tok_resp):
                cb_res = self.client.get(f'/api/spotify/oauth/callback?code=code_abc&state={state_val}')
                self.assertEqual(cb_res.status_code, 200)

            r_st2 = self.client.get('/api/setup/status')
            self.assertTrue(r_st2.get_json().get('has_spotify_oauth'))
            self.assertNotIn('refresh_tok_secret_xyz', r_st2.get_data(as_text=True))

            # 4. Paginación Spotify API 2026 /v1/playlists/{id}/items > 100 tracks (100 con schema 'item' + 35 con 'track')
            page1_items = [
                {
                    'item': {
                        'name': f'Track {idx}',
                        'artists': [{'name': 'Artist A'}],
                        'duration_ms': 180000,
                        'uri': f'spotify:track:{idx:022d}',
                        'id': f'{idx:022d}',
                        'album': {'images': [{'url': 'https://img.local/cover.jpg'}]},
                    }
                }
                for idx in range(100)
            ]
            page2_items = [
                {
                    'track': {
                        'name': f'Track {idx}',
                        'artists': [{'name': 'Artist B'}],
                        'duration_ms': 200000,
                        'uri': f'spotify:track:{idx:022d}',
                        'id': f'{idx:022d}',
                        'album': {'images': [{'url': 'https://img.local/cover2.jpg'}]},
                    }
                }
                for idx in range(100, 135)
            ]

            meta_resp = MagicMock(status_code=200)
            meta_resp.json.return_value = {
                'name': 'Big Playlist 135',
                'images': [{'url': 'https://img.local/pl.jpg'}],
            }
            items_p1_resp = MagicMock(status_code=200)
            items_p1_resp.json.return_value = {
                'items': page1_items,
                'next': 'https://api.spotify.com/v1/playlists/PL123/items?offset=100&limit=100',
            }
            items_p2_resp = MagicMock(status_code=200)
            items_p2_resp.json.return_value = {'items': page2_items, 'next': None}

            fake_sess = MagicMock()
            fake_sess.get.side_effect = [meta_resp, items_p1_resp, items_p2_resp]

            with patch.object(api_mod.requests, 'Session', return_value=fake_sess):
                pl_name, tracks, mode, unresolved = api_mod._extract_spotify_embed_tracks(
                    url='https://open.spotify.com/playlist/PL123'
                )
                self.assertEqual(pl_name, 'Big Playlist 135')
                self.assertEqual(mode, 'spotify_api_playlist')
                self.assertEqual(unresolved, 0)
                self.assertEqual(len(tracks), 135)
                called_urls = [c.args[0] for c in fake_sess.get.call_args_list]
                self.assertIn('https://api.spotify.com/v1/playlists/PL123/items?limit=100', called_urls)

            # 5. Evitar falsos positivos por artista largo en fallback de filename y contar duplicadas
            conn = db_mod.get_db()
            try:
                conn.execute(
                    "INSERT INTO media (rel_path, filename, folder, full_folder, media_type, title, artist, album, duration_sec, bit_rate) "
                    "VALUES ('Musica/Indie/Caramelos De Cianuro - Verano.mp3', 'Caramelos De Cianuro - Verano.mp3', 'Indie', 'Musica/Indie', 'audio', 'Verano', 'Caramelos De Cianuro', 'Singles', 210, 320000)"
                )
                conn.commit()
            finally:
                conn.close()

            compared_fp, found_fp = api_mod._match_spotify_tracks_with_library([
                {'title': 'Verano', 'artist': 'Caramelos De Cianuro', 'uri': 'spotify:track:aaaaaaaaaaaaaaaaaaaaaa'},
                {'title': 'Verano', 'artist': 'Caramelos De Cianuro', 'uri': 'spotify:track:aaaaaaaaaaaaaaaaaaaaaa'},
                {'title': 'Veneno', 'artist': 'Caramelos De Cianuro', 'uri': 'spotify:track:bbbbbbbbbbbbbbbbbbbbbb'},
                {'title': 'Veneno', 'artist': 'Caramelos De Cianuro', 'uri': 'spotify:track:bbbbbbbbbbbbbbbbbbbbbb'},
                {'title': 'Delineador', 'artist': 'Caramelos De Cianuro', 'uri': 'spotify:track:cccccccccccccccccccccc'},
            ])
            self.assertEqual(found_fp, 2)
            self.assertTrue(compared_fp[0]['found'])
            self.assertFalse(compared_fp[0]['is_duplicate_in_playlist'])
            self.assertTrue(compared_fp[1]['found'])
            self.assertTrue(compared_fp[1]['is_duplicate_in_playlist'])
            self.assertFalse(compared_fp[2]['found'])
            self.assertFalse(compared_fp[2]['is_duplicate_in_playlist'])
            self.assertFalse(compared_fp[3]['found'])
            self.assertTrue(compared_fp[3]['is_duplicate_in_playlist'])
            self.assertFalse(compared_fp[4]['found'])
            self.assertFalse(compared_fp[4]['is_duplicate_in_playlist'])

            # 6. Paridad de /analizar en Descargador: Spotify API + detección de duplicadas encontradas y faltantes
            analizar_tracks = [
                {
                    'title': 'Verano',
                    'artist': 'Caramelos De Cianuro',
                    'spotify_url': 'https://open.spotify.com/track/aaaaaaaaaaaaaaaaaaaaaa',
                    'uri': 'spotify:track:aaaaaaaaaaaaaaaaaaaaaa',
                    'thumbnail': '',
                },
                {
                    'title': 'Verano',
                    'artist': 'Caramelos De Cianuro',
                    'spotify_url': 'https://open.spotify.com/track/aaaaaaaaaaaaaaaaaaaaaa',
                    'uri': 'spotify:track:aaaaaaaaaaaaaaaaaaaaaa',
                    'thumbnail': '',
                },
                {
                    'title': 'Veneno',
                    'artist': 'Caramelos De Cianuro',
                    'spotify_url': 'https://open.spotify.com/track/bbbbbbbbbbbbbbbbbbbbbb',
                    'uri': 'spotify:track:bbbbbbbbbbbbbbbbbbbbbb',
                    'thumbnail': '',
                },
                {
                    'title': 'Veneno',
                    'artist': 'Caramelos De Cianuro',
                    'spotify_url': 'https://open.spotify.com/track/bbbbbbbbbbbbbbbbbbbbbb',
                    'uri': 'spotify:track:bbbbbbbbbbbbbbbbbbbbbb',
                    'thumbnail': '',
                },
            ]
            with patch.object(
                api_mod,
                '_extract_spotify_embed_tracks',
                return_value=('Mix Indie', analizar_tracks, 'spotify_api_playlist', 0),
            ):
                r_an = self.client.post(
                    '/analizar',
                    json={'url': 'https://open.spotify.com/playlist/PL_ANALIZAR_DUP'},
                    headers={'Authorization': f'Bearer {self.admin_token}'},
                )
            self.assertEqual(r_an.status_code, 200)
            an_json = r_an.get_json()
            entries = an_json.get('entries') or []
            self.assertEqual(len(entries), 4)
            self.assertTrue(entries[0]['in_library'])
            self.assertFalse(entries[0]['is_duplicate_in_list'])
            self.assertTrue(entries[1]['in_library'])
            self.assertTrue(entries[1]['is_duplicate_in_list'])
            self.assertFalse(entries[2]['in_library'])
            self.assertFalse(entries[2]['is_duplicate_in_list'])
            self.assertFalse(entries[3]['in_library'])
            self.assertTrue(entries[3]['is_duplicate_in_list'])
            self.assertEqual(an_json.get('duplicate_count'), 2)
            self.assertEqual(an_json.get('unique_owned_count'), 1)
            self.assertEqual(an_json.get('unique_new_count'), 1)
            self.assertTrue(an_json.get('spotify_api_used'))
            self.assertFalse(an_json.get('possibly_truncated_100'))
        finally:
            api_mod._RUNTIME_CONFIG_FILE = orig_runtime_file
            api_mod._reset_spotify_token_cache()

    def test_v50226_continue_watching_multiuser_and_series_next_episode(self):
        """Seguir viendo aisla progreso por usuario, agrupa series (1 tarjeta) y propone siguiente episodio en orden natural."""
        conn = db_mod.get_db()
        try:
            conn.execute(
                "INSERT INTO media (rel_path, filename, folder, full_folder, media_type, title, duration_sec, folder_type, tmdb_id, tmdb_title) "
                "VALUES ('Pelis/Movie A.mp4', 'Movie A.mp4', 'Pelis', 'Pelis', 'video', 'Movie A', 6000, 'movie', 9001, 'Movie A')"
            )
            movie_id = conn.execute("SELECT id FROM media WHERE rel_path = 'Pelis/Movie A.mp4'").fetchone()['id']

            conn.execute(
                "INSERT INTO media (rel_path, filename, folder, full_folder, media_type, title, duration_sec, folder_type, tmdb_id, tmdb_title) "
                "VALUES ('Series/MiSerie/Cap 1.mkv', 'Cap 1.mkv', 'MiSerie', 'Series/MiSerie', 'video', 'MiSerie Ep 1', 1500, 'series', 9002, 'Mi Serie')"
            )
            ep1_id = conn.execute("SELECT id FROM media WHERE rel_path = 'Series/MiSerie/Cap 1.mkv'").fetchone()['id']

            conn.execute(
                "INSERT INTO media (rel_path, filename, folder, full_folder, media_type, title, duration_sec, folder_type, tmdb_id, tmdb_title) "
                "VALUES ('Series/MiSerie/Cap 10.mkv', 'Cap 10.mkv', 'MiSerie', 'Series/MiSerie', 'video', 'MiSerie Ep 10', 1500, 'series', 9002, 'Mi Serie')"
            )
            ep10_id = conn.execute("SELECT id FROM media WHERE rel_path = 'Series/MiSerie/Cap 10.mkv'").fetchone()['id']

            conn.execute(
                "INSERT INTO media (rel_path, filename, folder, full_folder, media_type, title, duration_sec, folder_type, tmdb_id, tmdb_title) "
                "VALUES ('Series/MiSerie/Cap 2.mkv', 'Cap 2.mkv', 'MiSerie', 'Series/MiSerie', 'video', 'MiSerie Ep 2', 1500, 'series', 9002, 'Mi Serie')"
            )
            ep2_id = conn.execute("SELECT id FROM media WHERE rel_path = 'Series/MiSerie/Cap 2.mkv'").fetchone()['id']
            conn.commit()
        finally:
            conn.close()

        user_a_hdrs = {'Authorization': f'Bearer {self.admin_token}'}
        user_b_hdrs = {'Authorization': f'Bearer {self.user_token}'}

        # 1. Usuario A guarda 40% en película y 50% en Cap 1; Usuario B no debe ver progreso de Usuario A
        self.assertEqual(
            self.client.post('/api/progress', json={'media_id': movie_id, 'progress_seconds': 2400, 'duration_seconds': 6000}, headers=user_a_hdrs).status_code,
            200,
        )
        self.assertEqual(
            self.client.post('/api/progress', json={'media_id': ep1_id, 'progress_seconds': 750, 'duration_seconds': 1500}, headers=user_a_hdrs).status_code,
            200,
        )

        cw_b = self.client.get('/api/progress/continue-watching', headers=user_b_hdrs).get_json()
        self.assertEqual(cw_b.get('items'), [])

        cw_a = self.client.get('/api/progress/continue-watching', headers=user_a_hdrs).get_json()
        items_a = cw_a.get('items', [])
        self.assertEqual(len(items_a), 2)
        ep1_item = next(it for it in items_a if it['id'] == ep1_id)
        self.assertEqual(ep1_item.get('episode_label'), 'Ep. 1')
        self.assertFalse(ep1_item.get('is_next_episode'))

        # 2. Usuario A termina Cap 1 -> "Seguir viendo" (Web y TV) mantiene la serie apuntando a Cap 2 (no Cap 10)
        r_fin1 = self.client.post(
            '/api/progress',
            json={'media_id': ep1_id, 'progress_seconds': 1420, 'duration_seconds': 1500, 'force_finished': True},
            headers=user_a_hdrs,
        )
        self.assertTrue(r_fin1.get_json().get('is_finished'))

        cw_a2 = self.client.get('/api/progress/continue-watching', headers=user_a_hdrs).get_json().get('items', [])
        series_cards = [it for it in cw_a2 if it.get('tmdb_id') == 9002]
        self.assertEqual(len(series_cards), 1)
        self.assertEqual(series_cards[0]['id'], ep2_id)
        self.assertEqual(series_cards[0]['episode_label'], 'Ep. 2')
        self.assertTrue(series_cards[0]['is_next_episode'])

        tv_cw = self.client.get('/api/tv/continue-watching', headers=user_a_hdrs).get_json().get('items', [])
        tv_series = [it for it in tv_cw if it['id'] == ep2_id]
        self.assertEqual(len(tv_series), 1)
        self.assertTrue(tv_series[0]['is_next_episode'])
        self.assertIn('Ep. 2', tv_series[0]['title'])

        # 3. Usuario A deja Cap 2 al 30% -> sigue habiendo exactamente 1 tarjeta de la serie (en Cap 2, 30%)
        self.client.post('/api/progress', json={'media_id': ep2_id, 'progress_seconds': 450, 'duration_seconds': 1500}, headers=user_a_hdrs)
        cw_a3 = self.client.get('/api/progress/continue-watching', headers=user_a_hdrs).get_json().get('items', [])
        series_cards_3 = [it for it in cw_a3 if it.get('tmdb_id') == 9002]
        self.assertEqual(len(series_cards_3), 1)
        self.assertEqual(series_cards_3[0]['id'], ep2_id)
        self.assertFalse(series_cards_3[0]['is_next_episode'])
        self.assertEqual(series_cards_3[0]['progress_seconds'], 450)

        # 4. Terminar Cap 10 (último episodio) quita la serie de "Seguir viendo"
        self.client.post(
            '/api/progress',
            json={'media_id': ep10_id, 'progress_seconds': 1500, 'duration_seconds': 1500, 'force_finished': True},
            headers=user_a_hdrs,
        )
        cw_a4 = self.client.get('/api/progress/continue-watching', headers=user_a_hdrs).get_json().get('items', [])
        self.assertEqual([it for it in cw_a4 if it.get('tmdb_id') == 9002], [])

    def test_anti_wipe_scanner_guard_preserves_db(self):
        import unittest.mock as _mock
        import services.library as library_mod

        conn = db_mod.get_db()
        try:
            for i in range(20):
                conn.execute(
                    "INSERT INTO media (rel_path, filename, folder, full_folder, media_type, title, artist, duration_sec) "
                    "VALUES (?, ?, 'Rock', 'Musica/Rock', 'audio', ?, 'Band', 180)",
                    (f"Musica/Rock/track_{i}.mp3", f"track_{i}.mp3", f"Track {i}"),
                )
            conn.commit()
        finally:
            conn.close()

        with _mock.patch.object(config.sys, 'platform', 'darwin'):
            self.assertTrue(config.is_unmounted_external_root('/Volumes/MissingOricoDrive999/Media'))

        # config.DOWNLOAD_FOLDER points to an empty temp directory; zero-drop protection must keep all 20 rows
        library_mod.escanear_archivos_fisicos(finalize_status=False)

        conn = db_mod.get_db()
        try:
            count_after = conn.execute("SELECT COUNT(*) FROM media").fetchone()[0]
        finally:
            conn.close()
        self.assertEqual(count_after, 20)

    def test_log_play_and_api_stats_migrated_schema(self):
        conn = db_mod.get_db()
        try:
            conn.execute(
                "INSERT INTO media (rel_path, filename, folder, full_folder, media_type, title, artist, duration_sec) "
                "VALUES ('Musica/Rock/test_stat.mp3', 'test_stat.mp3', 'Rock', 'Musica/Rock', 'audio', 'Test Track', 'Test Band', 210)"
            )
            conn.commit()
        finally:
            conn.close()

        hdrs = {'Authorization': f'Bearer {self.admin_token}'}
        r_log = self.client.post(
            '/log_play',
            json={'path': 'Musica/Rock/test_stat.mp3', 'title': 'Test Track', 'artist': 'Test Band', 'duration_sec': 210},
            headers=hdrs,
        )
        self.assertEqual(r_log.status_code, 200)
        self.assertTrue((r_log.get_json() or {}).get('ok'))

        conn = db_mod.get_db()
        try:
            ph_row = conn.execute(
                "SELECT track_path, title, artist, duration_sec FROM play_history WHERE track_path = 'Musica/Rock/test_stat.mp3'"
            ).fetchone()
        finally:
            conn.close()
        self.assertIsNotNone(ph_row)
        self.assertEqual(ph_row['title'], 'Test Track')
        self.assertEqual(ph_row['artist'], 'Test Band')
        self.assertEqual(ph_row['duration_sec'], 210)

        r_stats = self.client.get('/api/stats', headers=hdrs)
        self.assertEqual(r_stats.status_code, 200)
        stats_json = r_stats.get_json() or {}
        self.assertTrue(stats_json.get('ok'))
        self.assertGreaterEqual(int(stats_json.get('total_plays', 0)), 1)

    def test_per_user_favorites_isolation_and_fallback(self):
        conn = db_mod.get_db()
        try:
            conn.execute(
                "INSERT INTO media (rel_path, filename, folder, full_folder, media_type, title, artist, rating) "
                "VALUES ('Musica/LegacyFav.mp3', 'LegacyFav.mp3', 'Musica', 'Musica', 'audio', 'Legacy Fav', 'Artist L', 1)"
            )
            conn.execute(
                "INSERT INTO media (rel_path, filename, folder, full_folder, media_type, title, artist, rating) "
                "VALUES ('Musica/PrivateFav.mp3', 'PrivateFav.mp3', 'Musica', 'Musica', 'audio', 'Private Fav', 'Artist P', 0)"
            )
            conn.commit()
        finally:
            conn.close()

        hdr_a = {'Authorization': f'Bearer {self.admin_token}'}
        hdr_b = {'Authorization': f'Bearer {self.user_token}'}

        # User A favorites PrivateFav -> visible only for User A, not User B
        r_tog = self.client.post('/api/favorite/toggle', json={'path': 'Musica/PrivateFav.mp3'}, headers=hdr_a)
        self.assertEqual(r_tog.status_code, 200)

        bib_a = {f['path']: f['rating'] for f in (self.client.get('/biblioteca?fresh=1', headers=hdr_a).get_json() or {}).get('files', [])}
        bib_b = {f['path']: f['rating'] for f in (self.client.get('/biblioteca?fresh=1', headers=hdr_b).get_json() or {}).get('files', [])}
        self.assertEqual(bib_a.get('Musica/PrivateFav.mp3'), 1)
        self.assertEqual(bib_a.get('Musica/LegacyFav.mp3'), 1)
        self.assertEqual(bib_b.get('Musica/PrivateFav.mp3'), 0)
        self.assertEqual(bib_b.get('Musica/LegacyFav.mp3'), 1)

        # User A un-favorites LegacyFav -> User A sees 0, User B keeps fallback 1
        r_tog2 = self.client.post('/api/favorite/toggle', json={'path': 'Musica/LegacyFav.mp3'}, headers=hdr_a)
        self.assertEqual(r_tog2.status_code, 200)
        bib_a2 = {f['path']: f['rating'] for f in (self.client.get('/biblioteca?fresh=1', headers=hdr_a).get_json() or {}).get('files', [])}
        bib_b2 = {f['path']: f['rating'] for f in (self.client.get('/biblioteca?fresh=1', headers=hdr_b).get_json() or {}).get('files', [])}
        self.assertEqual(bib_a2.get('Musica/LegacyFav.mp3'), 0)
        self.assertEqual(bib_b2.get('Musica/LegacyFav.mp3'), 1)

    def test_hls_path_traversal_and_virtual_vod_playlist(self):
        import routes.hls as hls_mod

        hls_dir = os.path.join(self.tmpdir, 'hls_vod_unit')
        os.makedirs(hls_dir, exist_ok=True)
        total_segs = hls_mod._write_virtual_vod_playlist(hls_dir, 10.0, seg_ext='ts', hls_segment_type='mpegts')
        self.assertEqual(total_segs, 3)

        sid = 'hls_test_vod_1'
        with state.HLS_LOCK:
            state.HLS_SESSIONS[sid] = {'path': hls_dir, 'virtual_vod': True, 'total_segs': total_segs}
        try:
            r_bad_sid = self.client.get('/hls/bad..sid/playlist.m3u8')
            self.assertIn(r_bad_sid.status_code, (400, 403, 404))

            r_trav = self.client.get(f'/hls/{sid}/..%2Fsecret.txt')
            self.assertEqual(r_trav.status_code, 403)

            r_pl = self.client.get(f'/hls/{sid}/playlist.m3u8')
            self.assertEqual(r_pl.status_code, 200)
            body = r_pl.get_data(as_text=True)
            self.assertIn('#EXT-X-PLAYLIST-TYPE:VOD', body)
            self.assertIn('#EXT-X-ENDLIST', body)
            self.assertIn('seg_00000.ts', body)
            self.assertIn('seg_00002.ts', body)
        finally:
            with state.HLS_LOCK:
                state.HLS_SESSIONS.pop(sid, None)

    def test_large_audio_cover_matches_the_one_already_shown(self):
        import hashlib
        import io
        from mutagen.id3 import APIC, ID3
        from PIL import Image

        def picture(size, color):
            img = Image.new('RGB', size, color)
            img.paste((255, 255, 255), (0, 0, size[0] // 2, size[1] // 3))
            buf = io.BytesIO()
            img.save(buf, format='JPEG')
            return buf.getvalue()

        def song(name, embedded, shown):
            path = os.path.join(config.DOWNLOAD_FOLDER, name)
            tags = ID3()
            tags.add(APIC(encoding=3, mime='image/jpeg', type=3, desc='Cover', data=embedded))
            tags.save(path)
            h = hashlib.md5(name.lower().encode()).hexdigest()
            with open(os.path.join(cache, f'{h}.jpg'), 'wb') as f:
                f.write(shown)

        saved_api_thumbs = api_mod.THUMBNAILS_FOLDER
        api_mod.THUMBNAILS_FOLDER = config.THUMBNAILS_FOLDER
        cache = os.path.join(config.THUMBNAILS_FOLDER, 'audio_cache')
        os.makedirs(cache, exist_ok=True)
        try:
            song('ancha.mp3', picture((1280, 720), (200, 200, 200)), picture((360, 360), (180, 30, 30)))
            song('otra.mp3', picture((900, 900), (10, 10, 60)), picture((360, 360), (240, 200, 40)))
            song('igual.mp3', picture((900, 900), (180, 30, 30)), picture((360, 360), (180, 30, 30)))
            for name, width in (('ancha.mp3', 360), ('otra.mp3', 360), ('igual.mp3', 900)):
                res = self.client.get(f'/caratula/{name}?size=hd')
                self.assertEqual(res.status_code, 200)
                self.assertEqual(Image.open(io.BytesIO(res.get_data())).size, (width, width), name)
        finally:
            api_mod.THUMBNAILS_FOLDER = saved_api_thumbs

    def test_caratula_video_frames_collision_free_and_descargas_access(self):
        import hashlib

        saved_api_thumbs = api_mod.THUMBNAILS_FOLDER
        api_mod.THUMBNAILS_FOLDER = config.THUMBNAILS_FOLDER
        try:
            ep_a = os.path.join(config.DOWNLOAD_FOLDER, 'Series', 'ShowA', 'S01E01.mkv')
            ep_b = os.path.join(config.DOWNLOAD_FOLDER, 'Series', 'ShowB', 'S01E01.mkv')
            os.makedirs(os.path.dirname(ep_a), exist_ok=True)
            os.makedirs(os.path.dirname(ep_b), exist_ok=True)
            with open(ep_a, 'wb') as f:
                f.write(b'FAKEVIDEOA')
            with open(ep_b, 'wb') as f:
                f.write(b'FAKEVIDEOB')

            frame_dir = os.path.join(config.THUMBNAILS_FOLDER, 'video_frames')
            os.makedirs(frame_dir, exist_ok=True)
            h_a = hashlib.md5(b'series/showa/s01e01.mkv').hexdigest()
            h_b = hashlib.md5(b'series/showb/s01e01.mkv').hexdigest()
            self.assertNotEqual(h_a, h_b)
            with open(os.path.join(frame_dir, f'{h_a}.jpg'), 'wb') as f:
                f.write(b'FRAME_SHOW_A')
            with open(os.path.join(frame_dir, f'{h_b}.jpg'), 'wb') as f:
                f.write(b'FRAME_SHOW_B')

            ra = self.client.get('/caratula/Series/ShowA/S01E01.mkv?frame=1')
            rb = self.client.get('/caratula/Series/ShowB/S01E01.mkv?frame=1')
            self.assertEqual(ra.status_code, 200)
            self.assertEqual(rb.status_code, 200)
            self.assertEqual(ra.get_data(), b'FRAME_SHOW_A')
            self.assertEqual(rb.get_data(), b'FRAME_SHOW_B')

            # Underscore-prefixed public audio filename is allowed on /descargas/
            bonus = os.path.join(config.DOWNLOAD_FOLDER, '_Bonus.mp3')
            with open(bonus, 'wb') as f:
                f.write(b'ID3BONUS')
            r_bonus = self.client.get('/descargas/_Bonus.mp3')
            self.assertEqual(r_bonus.status_code, 200)
            self.assertEqual(r_bonus.get_data(), b'ID3BONUS')

            # +18 media blocked on /descargas/ for non-admin user without PIN/adult token
            adult_dir = os.path.join(config.DOWNLOAD_FOLDER, 'Adult')
            os.makedirs(adult_dir, exist_ok=True)
            with open(os.path.join(adult_dir, 'Secret.mp4'), 'wb') as f:
                f.write(b'ADULTBYTES')
            conn = db_mod.get_db()
            try:
                conn.execute(
                    "INSERT INTO media (rel_path, filename, folder, full_folder, media_type, title, is_adult) "
                    "VALUES ('Adult/Secret.mp4', 'Secret.mp4', 'Adult', 'Adult', 'video', 'Secret', 1)"
                )
                conn.commit()
            finally:
                conn.close()

            r_adult = self.client.get('/descargas/Adult/Secret.mp4', headers={'Authorization': f'Bearer {self.user_token}'})
            self.assertEqual(r_adult.status_code, 403)
        finally:
            api_mod.THUMBNAILS_FOLDER = saved_api_thumbs

    def test_tv_cine_mixes_and_synapse(self):
        conn = db_mod.get_db()
        try:
            movies = [
                ('Cine/Vamp1.mp4', 'Vamp1.mp4', 'Cine', 'Cine', 'movie', 'Nosferatu Night', 'Terror', 'vampire,dracula', 'Robert Eggers', 8.1, 2024),
                ('Cine/Vamp2.mp4', 'Vamp2.mp4', 'Cine', 'Cine', 'movie', 'Dracula Untold', 'Terror', 'vampire,nosferatu', 'Robert Eggers', 7.6, 2014),
                ('Cine/Cyber1.mp4', 'Cyber1.mp4', 'Cine', 'Cine', 'movie', 'Neon Runner', 'Ciencia ficción', 'cyberpunk,android,neon', 'Denis Villeneuve', 8.4, 2017),
                ('Series/DarkShow/Season 1/E01.mp4', 'E01.mp4', 'Season 1', 'Series/DarkShow/Season 1', 'series', 'Dark Show Ep 1', 'Terror', 'vampire,mystery', 'Robert Eggers', 8.5, 2023),
                ('Series/DarkShow/Season 1/E02.mp4', 'E02.mp4', 'Season 1', 'Series/DarkShow/Season 1', 'series', 'Dark Show Ep 2', 'Terror', 'vampire,mystery', 'Robert Eggers', 8.5, 2023),
            ]
            for rel, fn, fld, ffld, ftype, title, genre, kws, director, vote, yr in movies:
                conn.execute(
                    "INSERT INTO media (rel_path, filename, folder, full_folder, media_type, folder_type, title, tmdb_title, genre, tmdb_genres, tmdb_keywords, tmdb_director, tmdb_vote_average, tmdb_year, is_adult) "
                    "VALUES (?, ?, ?, ?, 'video', ?, ?, ?, ?, ?, ?, ?, ?, ?, 0)",
                    (rel, fn, fld, ffld, ftype, title, title, genre, genre, kws, director, vote, yr),
                )
            conn.commit()
        finally:
            conn.close()

        headers = {'Authorization': f'Bearer {self.user_token}'}
        r_mix = self.client.get('/api/tv/cine-mixes', headers=headers)
        self.assertEqual(r_mix.status_code, 200)
        d_mix = r_mix.get_json()
        self.assertTrue(d_mix['ok'])
        self.assertEqual(d_mix['mode'], 'discovery')
        mix_ids = [m['id'] for m in d_mix['mixes']]
        self.assertIn('theme:vampires', mix_ids)
        vamp_mix = next(m for m in d_mix['mixes'] if m['id'] == 'theme:vampires')
        self.assertTrue(all(it.get('id') and it.get('poster') and it.get('kind') in ('movie', 'series') for it in vamp_mix['items']))
        series_item = next((it for it in vamp_mix['items'] if it.get('kind') == 'series'), None)
        self.assertIsNotNone(series_item)
        self.assertEqual(series_item['path'], 'Series/DarkShow')

        r_genre = self.client.get('/api/tv/cine-mixes?genre=Terror', headers=headers)
        self.assertEqual(r_genre.status_code, 200)
        d_genre = r_genre.get_json()
        self.assertTrue(d_genre['ok'])
        self.assertEqual(d_genre['mode'], 'adaptive_genre')
        self.assertTrue(any(m['title'] == 'Vampiros' for m in d_genre['mixes']))

        r_syn = self.client.post('/api/tv/synapse', headers=headers, json={
            'vibe': ['dark'],
            'ingredients': ['theme:vampires'],
            'format': ['movie'],
            'affinity': ['top_rated'],
        })
        self.assertEqual(r_syn.status_code, 200)
        d_syn = r_syn.get_json()
        self.assertTrue(d_syn['ok'])
        self.assertGreaterEqual(len(d_syn['results']), 1)
        self.assertEqual(d_syn['results'][0]['title'], 'Nosferatu Night')
        self.assertEqual(d_syn['results'][0]['kind'], 'movie')
        self.assertTrue(bool(d_syn['results'][0]['poster']))
        self.assertIn('last_watched', d_syn['results'][0])
        self.assertIn('country', d_syn['results'][0])


if __name__ == '__main__':
    unittest.main(verbosity=2)
