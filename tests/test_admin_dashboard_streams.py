import json
import os
import sys
import tempfile
import time
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import app as app_mod
import config
import routes.api as api_mod
from services.auth import create_token, hash_password
import services.database as db_mod
import state


class _FakeFFmpegProc:
    def __init__(self):
        self._alive = True
        self.terminated = False
        self.killed = False

    def poll(self):
        return None if self._alive else 0

    def terminate(self):
        self.terminated = True
        self._alive = False

    def kill(self):
        self.killed = True
        self._alive = False

    def wait(self, timeout=None):
        self._alive = False
        return 0


class TestAdminDashboardAndStreams(unittest.TestCase):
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

        self.media_dir = os.path.join(self.tmpdir, 'media')
        os.makedirs(self.media_dir, exist_ok=True)
        with open(os.path.join(self.media_dir, 'song.mp3'), 'wb') as f:
            f.write(b'ID3' + b'\x00' * 128)
        with open(os.path.join(self.media_dir, 'movie.mp4'), 'wb') as f:
            f.write(b'\x00\x00\x00\x18ftypmp42' + b'\x00' * 128)

        db_mod.DB_PATH = os.path.join(self.tmpdir, 'test_dash.db')
        db_mod.USERS_VAULT_PATH = os.path.join(self.tmpdir, 'users_vault.json')
        config.DOWNLOAD_FOLDER = self.media_dir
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
        with state.HLS_LOCK:
            self._saved_hls = dict(state.HLS_SESSIONS)
            state.HLS_SESSIONS.clear()
        with state.WATCH_PARTY_LOCK:
            self._saved_wp = dict(state.WATCH_PARTY_ROOMS)
            state.WATCH_PARTY_ROOMS.clear()
        with state.BLACKLIST_LOCK:
            self._saved_revoked_users = dict(state.REVOKED_USERS)
            self._saved_revoked_streams = dict(state.REVOKED_STREAM_KEYS)
            state.REVOKED_USERS.clear()
            state.REVOKED_STREAM_KEYS.clear()
        self._saved_tokens = dict(state.STREAM_TOKENS)
        state.STREAM_TOKENS.clear()

        now = time.time()
        conn = db_mod.get_db()
        conn.execute(
            "INSERT INTO users (email, sid, username, avatar_url, is_superadmin, pin_hash, created_at, role) "
            "VALUES ('admin@kraken.local', 'sid_adm', 'Admin', '/avatars/a.png', 1, ?, ?, 'admin')",
            (hash_password('admin12345'), now),
        )
        conn.execute(
            "INSERT INTO users (email, sid, username, avatar_url, is_superadmin, pin_hash, created_at, role) "
            "VALUES ('ederzu@kraken.local', 'sid_u1', 'Ederzu', '/avatars/u1.png', 0, ?, ?, 'user')",
            (hash_password('user12345'), now),
        )
        conn.execute(
            "INSERT INTO users (email, sid, username, avatar_url, is_superadmin, pin_hash, created_at, role) "
            "VALUES ('areli@kraken.local', 'sid_u2', 'Areli', '/avatars/u2.png', 0, ?, ?, 'user')",
            (hash_password('user54321'), now),
        )
        conn.execute(
            "INSERT INTO media (rel_path, folder, full_folder, filename, title, artist, album, media_type, size_bytes, duration_sec) "
            "VALUES ('song.mp3', 'root', ?, 'song.mp3', 'Cancion Test', 'Banda X', 'Disco', 'audio', 2048, 180)",
            (self.media_dir,),
        )
        conn.execute(
            "INSERT INTO media (rel_path, folder, full_folder, filename, title, artist, album, media_type, size_bytes, duration_sec) "
            "VALUES ('movie.mp4', 'root', ?, 'movie.mp4', 'Pelicula Test', '', '', 'video', 4096, 3600)",
            (self.media_dir,),
        )
        conn.commit()
        conn.close()

        self.client = app_mod.app.test_client()
        self.admin_token = create_token('admin@kraken.local', 'Admin', True, role='admin')
        self.user_token = create_token('ederzu@kraken.local', 'Ederzu', False, role='user')
        self.user2_token = create_token('areli@kraken.local', 'Areli', False, role='user')

    def tearDown(self):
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
        with state.WATCH_PARTY_LOCK:
            state.WATCH_PARTY_ROOMS.clear()
            state.WATCH_PARTY_ROOMS.update(self._saved_wp)
        with state.BLACKLIST_LOCK:
            state.REVOKED_USERS.clear()
            state.REVOKED_USERS.update(self._saved_revoked_users)
            state.REVOKED_STREAM_KEYS.clear()
            state.REVOKED_STREAM_KEYS.update(self._saved_revoked_streams)
        state.STREAM_TOKENS.clear()
        state.STREAM_TOKENS.update(self._saved_tokens)

        db_mod.DB_PATH = self._saved['DB_PATH']
        db_mod.USERS_VAULT_PATH = self._saved['USERS_VAULT_PATH']
        config.DOWNLOAD_FOLDER = self._saved['DOWNLOAD_FOLDER']
        config.THUMBNAILS_FOLDER = self._saved['THUMBNAILS_FOLDER']
        config.TEMP_FOLDER = self._saved['TEMP_FOLDER']
        config.HISTORY_FILE = self._saved['HISTORY_FILE']
        api_mod.BIB_CACHE_BY_OWNER.clear()
        api_mod.BIB_CACHE_BY_OWNER.update(self._saved['BIB_CACHE_BY_OWNER'])
        self._tmpdir_obj.cleanup()

    def _auth_hdr(self, token):
        return {'Authorization': f'Bearer {token}'}

    def test_rbac_blocks_non_admin_dashboard_and_stop(self):
        for method, url, payload in (
            ('GET', '/api/admin/dashboard', None),
            ('POST', '/api/admin/streams/stop', {'session_id': 'x'}),
            ('POST', '/api/admin/streams/stop-all', {}),
        ):
            r_anon = self.client.open(url, method=method, json=payload)
            self.assertIn(r_anon.status_code, (401, 403))
            r_usr = self.client.open(url, method=method, headers=self._auth_hdr(self.user_token), json=payload)
            self.assertEqual(r_usr.status_code, 403)

    def test_global_activity_tracking_and_filters(self):
        # 1. Login event
        r_login = self.client.post(
            '/api/auth/login',
            json={'email': 'ederzu@kraken.local', 'password': 'user12345'},
            headers={'User-Agent': 'Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X)'},
        )
        self.assertEqual(r_login.status_code, 200)

        # 2. Active radar session -> /log_play captures exact device info
        r_stat = self.client.get(
            '/status?sid=sid_iphone_1&device_name=iPhone%20Ederzu&device_type=mobile&is_playing=true&song=Cancion%20Test&media_type=audio&path=song.mp3',
            headers=self._auth_hdr(self.user_token),
        )
        self.assertEqual(r_stat.status_code, 200)

        r_log = self.client.post(
            '/log_play',
            json={'path': 'song.mp3', 'sid': 'sid_iphone_1'},
            headers=self._auth_hdr(self.user_token),
        )
        self.assertEqual(r_log.status_code, 200)

        # 3. Second user creates Watch Party & opens Share link
        r_wp = self.client.post(
            '/api/watch-party/create',
            json={'path': 'movie.mp4', 'title': 'Pelicula Test', 'host_sid': 'sid_tv_2'},
            headers=self._auth_hdr(self.user2_token),
        )
        self.assertEqual(r_wp.status_code, 200)

        r_share = self.client.post(
            '/api/share/create',
            json={'path': 'song.mp3', 'expires_in_hours': 24},
            headers=self._auth_hdr(self.user_token),
        )
        self.assertEqual(r_share.status_code, 200)
        share_tok = r_share.get_json()['token']
        r_open = self.client.get(f'/share/{share_tok}')
        self.assertEqual(r_open.status_code, 200)

        # Fetch all activity from dashboard
        r_dash = self.client.get('/api/admin/dashboard', headers=self._auth_hdr(self.admin_token))
        self.assertEqual(r_dash.status_code, 200)
        d = r_dash.get_json()
        events = d['recent_activity']
        ev_types = {e['event_type'] for e in events}
        self.assertTrue({'login', 'play_audio', 'watch_party', 'share_open'}.issubset(ev_types))

        # Device metadata captured on play_audio
        audio_evs = [e for e in events if e['event_type'] == 'play_audio']
        self.assertEqual(audio_evs[0]['device_name'], 'iPhone Ederzu')
        self.assertEqual(audio_evs[0]['device_type'], 'mobile')

        # Filter by activity_type & activity_user
        r_f_login = self.client.get('/api/admin/dashboard?activity_type=login', headers=self._auth_hdr(self.admin_token))
        self.assertEqual(r_f_login.status_code, 200)
        self.assertTrue(all(e['event_type'] == 'login' for e in r_f_login.get_json()['recent_activity']))

        r_f_user = self.client.get('/api/admin/dashboard?activity_user=areli@kraken.local', headers=self._auth_hdr(self.admin_token))
        self.assertEqual(r_f_user.status_code, 200)
        areli_evs = r_f_user.get_json()['recent_activity']
        self.assertTrue(len(areli_evs) >= 1)
        self.assertTrue(all(e['user_email'] == 'areli@kraken.local' for e in areli_evs))

    def _dash(self):
        return self.client.get('/api/admin/dashboard', headers=self._auth_hdr(self.admin_token)).get_json()

    def test_dashboard_week_summary_and_alerts(self):
        now = time.time()
        conn = db_mod.get_db()
        for title, user, age in [('Uno', 'ana', 60), ('Uno', 'leo', 120), ('Dos', 'ana', 180), ('Vieja', 'ana', 9 * 86400)]:
            conn.execute("""INSERT INTO user_activity_log (created_at, user_email, username, event_type, title, media_path)
                            VALUES (?, ?, ?, 'play_audio', ?, ?)""", (now - age, user + '@t.t', user, title, title + '.mp3'))
        conn.commit()
        conn.close()
        week = self._dash()['week']
        self.assertEqual(week['days'], 7)
        self.assertEqual([(r['title'], r['plays']) for r in week['top']], [('Uno', 2), ('Dos', 1)])
        self.assertEqual([(r['username'], r['plays']) for r in week['people']], [('ana', 2), ('leo', 1)])

        # Con el disco desconectado avisa y no muestra el espacio de otro disco
        folder = config.DOWNLOAD_FOLDER
        config.DOWNLOAD_FOLDER = os.path.join(self.tmpdir, 'disco_que_no_esta')
        try:
            dash = self._dash()
        finally:
            config.DOWNLOAD_FOLDER = folder
        self.assertFalse(dash['storage']['media_online'])
        self.assertEqual(dash['storage']['disk_free_gb'], 0.0)
        self.assertEqual(dash['alerts'][0]['level'], 'error')

    def test_dashboard_hls_matching_orphans_and_stop_single_stream(self):
        now = time.time()
        hls_dir = os.path.join(self.tmpdir, 'hls_1')
        orphan_dir = os.path.join(self.tmpdir, 'hls_orphan')
        os.makedirs(hls_dir, exist_ok=True)
        os.makedirs(orphan_dir, exist_ok=True)
        with open(os.path.join(hls_dir, 'playlist.m3u8'), 'w', encoding='utf-8') as f:
            f.write('#EXTM3U\n#EXT-X-VERSION:3\n')

        proc1 = _FakeFFmpegProc()
        proc_orphan = _FakeFFmpegProc()

        # Generate real stream token bound to radar sid_tv_1
        r_tok = self.client.post(
            '/api/stream/token',
            json={'path': 'movie.mp4', 'caller_sid': 'sid_tv_1'},
            headers=self._auth_hdr(self.user_token),
        )
        self.assertEqual(r_tok.status_code, 200)
        stoken = r_tok.get_json()['token']

        # Verify stream works before admin stop
        r_ok = self.client.get(f'/descargas/movie.mp4?stoken={stoken}')
        self.assertEqual(r_ok.status_code, 200)

        with state.USERS_LOCK:
            state.ACTIVE_USERS['sid_tv_1'] = {
                'last_ping': now,
                'name': 'Ederzu',
                'email': 'ederzu@kraken.local',
                'device_name': 'Samsung TV Sala',
                'device_type': 'tv',
                'ip': '192.168.1.55',
                'is_playing': True,
                'song': 'Pelicula Test',
                'artist': '',
                'path': 'movie.mp4',
                'media_type': 'video',
                'time': 120.0,
                'duration': 3600.0,
            }

        with state.HLS_LOCK:
            state.HLS_SESSIONS['hls_s1'] = {
                'process': proc1,
                'path': hls_dir,
                'current_video': os.path.join(self.media_dir, 'movie.mp4'),
                'current_title': 'Pelicula Test',
                'last_activity': now,
                'duration': 3600.0,
                'caller_sid': 'sid_tv_1',
                'user_email': 'ederzu@kraken.local',
                'username': 'Ederzu',
                'device_name': 'Samsung TV Sala',
                'device_type': 'tv',
                'ip_address': '192.168.1.55',
                'stream_token': stoken,
                'started_at': now,
            }
            state.HLS_SESSIONS['hls_orphan'] = {
                'process': proc_orphan,
                'path': orphan_dir,
                'current_video': os.path.join(self.media_dir, 'movie.mp4'),
                'current_title': 'Huérfano HLS',
                'last_activity': now - 25,
                'duration': 1800.0,
                'caller_sid': 'sid_dead',
                'user_email': 'areli@kraken.local',
                'username': 'Areli',
                'device_name': 'Chrome Desktop',
                'device_type': 'desktop',
                'ip_address': '192.168.1.99',
                'started_at': now - 100,
            }

        with state.WATCH_PARTY_LOCK:
            state.WATCH_PARTY_ROOMS['wp123'] = {
                'room_id': 'wp123',
                'host_sid': 'sid_tv_1',
                'host_name': 'Ederzu',
                'hls_sid': 'hls_s1',
                'media_path': 'movie.mp4',
                'title': 'Pelicula Test',
                'members': {
                    'sid_tv_1': {'sid': 'sid_tv_1', 'name': 'Ederzu', 'role': 'host'},
                    'sid_guest_1': {'sid': 'sid_guest_1', 'name': 'Areli', 'role': 'guest'},
                },
                'updated_at': now,
            }

        r_dash = self.client.get('/api/admin/dashboard', headers=self._auth_hdr(self.admin_token))
        self.assertEqual(r_dash.status_code, 200)
        dash = r_dash.get_json()
        self.assertEqual(dash['summary']['hls_transcoding'], 2)
        self.assertEqual(len(dash['streams']), 2)
        self.assertEqual(len(dash['online_devices']), 1)

        tv_stream = next(s for s in dash['streams'] if s['session_id'] == 'sid_tv_1')
        self.assertTrue(tv_stream['is_transcoding'])
        self.assertEqual(tv_stream['hls_session_id'], 'hls_s1')
        self.assertEqual(tv_stream['device_name'], 'Samsung TV Sala')
        self.assertEqual(tv_stream['ip_address'], '192.168.1.55')
        self.assertEqual(tv_stream['watch_party_viewers'], 2)
        self.assertFalse(tv_stream['is_orphan'])

        orphan_stream = next(s for s in dash['streams'] if s['hls_session_id'] == 'hls_orphan')
        self.assertTrue(orphan_stream['is_orphan'])

        # Stop sid_tv_1 via admin API
        r_stop = self.client.post(
            '/api/admin/streams/stop',
            json={'session_id': 'sid_tv_1', 'hls_session_id': 'hls_s1', 'reason': 'Saturación CPU'},
            headers=self._auth_hdr(self.admin_token),
        )
        self.assertEqual(r_stop.status_code, 200)
        stop_info = r_stop.get_json()['stopped']
        self.assertEqual(stop_info['killed_hls'], 1)
        self.assertEqual(stop_info['closed_rooms'], 1)
        self.assertTrue(proc1.terminated)
        self.assertFalse(os.path.exists(hls_dir))
        self.assertNotIn('hls_s1', state.HLS_SESSIONS)
        self.assertNotIn('wp123', state.WATCH_PARTY_ROOMS)

        # Token & Direct Play blocked (403) + HLS playlist blocked (403)
        r_blocked = self.client.get(f'/descargas/movie.mp4?stoken={stoken}')
        self.assertEqual(r_blocked.status_code, 403)
        r_hls_blocked = self.client.get('/hls/hls_s1/playlist.m3u8', headers=self._auth_hdr(self.user_token))
        self.assertEqual(r_hls_blocked.status_code, 403)

        # Radar queue received admin_force_stop_ + TV fallback pause + msg_
        with state.USERS_LOCK:
            tv_cmds = [c['action'] for c in state.PENDING_COMMANDS.get('sid_tv_1', [])]
            guest_cmds = [c['action'] for c in state.PENDING_COMMANDS.get('sid_guest_1', [])]
            self.assertFalse(state.ACTIVE_USERS['sid_tv_1']['is_playing'])
        self.assertTrue(any(a.startswith('admin_force_stop_') for a in tv_cmds))
        stop_cmd = next(a for a in tv_cmds if a.startswith('admin_force_stop_'))
        self.assertEqual(json.loads(stop_cmd[len('admin_force_stop_'):])['reason'], 'Saturación CPU')
        self.assertIn('pause', tv_cmds)
        self.assertTrue(any(a.startswith('msg_') for a in tv_cmds))
        self.assertTrue(any(a.startswith('watch_party_closed_') for a in guest_cmds))

        # Stopped event logged in user_activity_log & orphan HLS exposes relative path (not fs abs path)
        self.assertNotIn(self.media_dir, orphan_stream['path'])
        r_dash_after = self.client.get('/api/admin/dashboard?activity_type=stream_stopped', headers=self._auth_hdr(self.admin_token))
        stopped_evs = r_dash_after.get_json()['recent_activity']
        self.assertEqual(len(stopped_evs), 1)
        self.assertEqual(stopped_evs[0]['subtitle'], 'Saturación CPU')
        self.assertEqual(stopped_evs[0]['title'], 'Pelicula Test')

    def test_mixed_case_direct_play_revocation_and_multi_device_isolation(self):
        now = time.time()
        upper_dir = os.path.join(self.media_dir, 'Peliculas')
        os.makedirs(upper_dir, exist_ok=True)
        with open(os.path.join(upper_dir, 'MatrixReloaded.mp4'), 'wb') as f:
            f.write(b'\x00\x00\x00\x18ftypmp42' + b'\x00' * 128)

        state.STREAM_TOKENS['tok_dev_a'] = {
            'user_email': 'ederzu@kraken.local', 'caller_sid': 'dev_a',
            'rel_path': 'Peliculas/MatrixReloaded.mp4', 'expires': now + 300,
        }
        state.STREAM_TOKENS['tok_dev_b'] = {
            'user_email': 'ederzu@kraken.local', 'caller_sid': 'dev_b',
            'rel_path': 'song.mp3', 'expires': now + 300,
        }
        with state.USERS_LOCK:
            state.ACTIVE_USERS['dev_a'] = {
                'last_ping': now, 'name': 'Ederzu', 'email': 'ederzu@kraken.local',
                'device_name': 'iPhone', 'device_type': 'mobile', 'ip': '203.0.113.10',
                'is_playing': True, 'song': 'Matrix Reloaded',
                'path': 'Peliculas/MatrixReloaded.mp4', 'media_type': 'video',
            }
            state.ACTIVE_USERS['dev_b'] = {
                'last_ping': now, 'name': 'Ederzu', 'email': 'ederzu@kraken.local',
                'device_name': 'Desktop', 'device_type': 'desktop', 'ip': '203.0.113.20',
                'is_playing': True, 'song': 'Cancion Test', 'path': 'song.mp3', 'media_type': 'audio',
            }

        # Stop dev_a only
        r_stop = self.client.post(
            '/api/admin/streams/stop',
            json={'session_id': 'dev_a', 'reason': 'Corte dev_a'},
            headers=self._auth_hdr(self.admin_token),
        )
        self.assertEqual(r_stop.status_code, 200)
        # dev_b stream token must stay alive
        self.assertIn('tok_dev_b', state.STREAM_TOKENS)
        self.assertFalse(state.is_stream_key_revoked('token:tok_dev_b'))
        # Mixed-case Direct Play blocked both with Bearer/token and by IP without token
        r_blk_tok = self.client.get(
            '/descargas/Peliculas/MatrixReloaded.mp4?token=tok_dev_a',
            headers=self._auth_hdr(self.user_token),
        )
        self.assertEqual(r_blk_tok.status_code, 403)
        r_blk_ip = self.client.get(
            '/descargas/Peliculas/MatrixReloaded.mp4',
            headers={'CF-Connecting-IP': '203.0.113.10'},
        )
        self.assertEqual(r_blk_ip.status_code, 403)

    def test_security_tunnel_bypass_and_reserved_control_actions(self):
        # Spoofed Host or CF-Connecting-IP cannot bypass _is_direct_local_request()
        for hdrs in (
            {'CF-Connecting-IP': '198.51.100.2'},
            {'Host': 'kraken.example.com'},
        ):
            r_dl = self.client.get('/descargas/song.mp3', headers={**hdrs, 'X-Forwarded-For': '198.51.100.2'})
            if 'CF-Connecting-IP' in hdrs:
                self.assertEqual(r_dl.status_code, 401)
            r_hls_leg = self.client.get('/api/hls/play?file=movie.mp4&sid=sec1', headers=hdrs)
            self.assertEqual(r_hls_leg.status_code, 401)
            r_an = self.client.post('/analizar', json={'url': 'https://example.com'}, headers=hdrs)
            self.assertEqual(r_an.status_code, 403)

        # Standard user cannot inject admin_force_stop_ in /control
        r_ctrl = self.client.post(
            '/control',
            json={'target': 'other_sid', 'action': 'admin_force_stop_{"reason":"spoof"}', 'from_sid': 'u_sid'},
            headers=self._auth_hdr(self.user_token),
        )
        self.assertEqual(r_ctrl.status_code, 403)

    def test_stop_all_streams_clears_everything(self):
        now = time.time()
        proc_a = _FakeFFmpegProc()
        proc_b = _FakeFFmpegProc()
        with state.USERS_LOCK:
            state.ACTIVE_USERS['s1'] = {
                'last_ping': now, 'name': 'Ederzu', 'email': 'ederzu@kraken.local',
                'device_name': 'Chrome', 'device_type': 'desktop', 'is_playing': True,
                'song': 'Cancion Test', 'path': 'song.mp3', 'media_type': 'audio',
            }
        with state.HLS_LOCK:
            state.HLS_SESSIONS['ha'] = {'process': proc_a, 'path': '', 'current_video': 'movie.mp4', 'last_activity': now}
            state.HLS_SESSIONS['hb'] = {'process': proc_b, 'path': '', 'current_video': 'movie.mp4', 'last_activity': now}
        state.STREAM_TOKENS['tok_rem'] = {'user_email': 'ederzu@kraken.local', 'rel_path': 'song.mp3', 'expires': now + 300}

        r_all = self.client.post('/api/admin/streams/stop-all', json={}, headers=self._auth_hdr(self.admin_token))
        self.assertEqual(r_all.status_code, 200)
        res = r_all.get_json()
        self.assertTrue(res['ok'])
        self.assertEqual(res['killed_hls'], 2)
        self.assertTrue(proc_a.terminated and proc_b.terminated)
        self.assertEqual(len(state.HLS_SESSIONS), 0)
        self.assertEqual(len(state.STREAM_TOKENS), 0)
        self.assertTrue(state.is_stream_key_revoked('token:tok_rem'))


if __name__ == '__main__':
    unittest.main()
