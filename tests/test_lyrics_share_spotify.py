import os
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import app as app_mod
import config
import routes.api as api_mod
from services.auth import create_token, hash_password
import services.database as db_mod
import services.offline_template as offline_tpl_mod
import state


class _MockResp:
    def __init__(self, status_code=200, payload=None, text=''):
        self.status_code = status_code
        self._payload = payload if payload is not None else {}
        self.text = text
        self.headers = {}

    def json(self):
        return self._payload


class TestLyricsShareAndSpotifyFixes(unittest.TestCase):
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
            'RUNTIME_CONFIG_FILE': api_mod._RUNTIME_CONFIG_FILE,
            'BIB_CACHE_BY_OWNER': dict(api_mod.BIB_CACHE_BY_OWNER),
        }

        media_dir = os.path.join(self.tmpdir, 'media')
        os.makedirs(media_dir, exist_ok=True)
        db_mod.DB_PATH = os.path.join(self.tmpdir, 'test_lss.db')
        db_mod.USERS_VAULT_PATH = os.path.join(self.tmpdir, 'users_vault.json')
        config.DOWNLOAD_FOLDER = media_dir
        config.THUMBNAILS_FOLDER = os.path.join(self.tmpdir, 'thumbs')
        config.TEMP_FOLDER = os.path.join(self.tmpdir, 'temp')
        config.HISTORY_FILE = os.path.join(self.tmpdir, 'history.json')
        api_mod._RUNTIME_CONFIG_FILE = os.path.join(self.tmpdir, 'runtime_config.json')
        api_mod._clear_library_caches()
        api_mod._reset_spotify_token_cache()
        db_mod.init_db(sync_vault=False)

        now = time.time()
        conn = db_mod.get_db()
        conn.execute(
            "INSERT INTO users (email, sid, username, avatar_url, is_superadmin, pin_hash, created_at, role, trial_expires_at) "
            "VALUES ('admin@kraken.local', 'sid_adm', 'Admin', '/avatars/a.png', 1, ?, ?, 'admin', NULL)",
            (hash_password('admin12345'), now),
        )
        conn.commit()
        conn.close()

        self.client = app_mod.app.test_client()
        self.admin_token = create_token('admin@kraken.local', 'Admin', True, role='admin')

    def tearDown(self):
        api_mod._reset_spotify_token_cache()
        db_mod.DB_PATH = self._saved['DB_PATH']
        db_mod.USERS_VAULT_PATH = self._saved['USERS_VAULT_PATH']
        config.DOWNLOAD_FOLDER = self._saved['DOWNLOAD_FOLDER']
        config.THUMBNAILS_FOLDER = self._saved['THUMBNAILS_FOLDER']
        config.TEMP_FOLDER = self._saved['TEMP_FOLDER']
        config.HISTORY_FILE = self._saved['HISTORY_FILE']
        api_mod._RUNTIME_CONFIG_FILE = self._saved['RUNTIME_CONFIG_FILE']
        api_mod.BIB_CACHE_BY_OWNER.clear()
        api_mod.BIB_CACHE_BY_OWNER.update(self._saved['BIB_CACHE_BY_OWNER'])
        self._tmpdir_obj.cleanup()

    def test_spotify_foreign_playlist_vs_broken_oauth(self):
        # 1. Valid OAuth (/v1/me -> 200), but playlist items returns 403 -> foreign_playlist
        def _sess_get_foreign(_self, url, headers=None, timeout=12):
            if url.endswith('/v1/playlists/pl_other'):
                return _MockResp(200, {
                    'name': 'Tonton clasico',
                    'owner': {'id': 'other_user', 'display_name': 'Otro Usuario'},
                    'items': {'total': 260, 'items': []},
                })
            if '/v1/playlists/pl_other/items' in url:
                return _MockResp(403, {'error': {'status': 403, 'message': 'Forbidden'}})
            if url.endswith('/v1/me'):
                return _MockResp(200, {'id': 'my_user', 'display_name': 'Skaso'})
            return _MockResp(404)

        with patch.object(api_mod, '_get_spotify_credentials', return_value=('cid', 'csec')), \
             patch.object(api_mod, '_get_spotify_user_token', return_value='tok_valid'), \
             patch('requests.Session.get', new=_sess_get_foreign):
            name, tracks = api_mod._extract_spotify_api_tracks('playlist', 'pl_other')
            self.assertIsNone(name)
            self.assertIsNone(tracks)
            self.assertEqual(getattr(api_mod._SPOTIFY_TLS, 'last_api_note', ''), 'foreign_playlist')
            self.assertEqual(getattr(api_mod._SPOTIFY_TLS, 'last_owner_name', ''), 'Otro Usuario')
            self.assertEqual(getattr(api_mod._SPOTIFY_TLS, 'last_total_hint', 0), 260)

        # 2. Invalid OAuth (/v1/me -> 403) -> api_forbidden
        api_mod._reset_spotify_token_cache()

        def _sess_get_forbidden(_self, url, headers=None, timeout=12):
            if url.endswith('/v1/playlists/pl_bad'):
                return _MockResp(403, {})
            if url.endswith('/v1/me'):
                return _MockResp(403, {})
            return _MockResp(404)

        with patch.object(api_mod, '_get_spotify_credentials', return_value=('cid', 'csec')), \
             patch.object(api_mod, '_get_spotify_user_token', return_value='tok_bad'), \
             patch('requests.Session.get', new=_sess_get_forbidden):
            name, tracks = api_mod._extract_spotify_api_tracks('playlist', 'pl_bad')
            self.assertIsNone(name)
            self.assertIsNone(tracks)
            self.assertEqual(getattr(api_mod._SPOTIFY_TLS, 'last_api_note', ''), 'api_forbidden')

        # 3. /playlists/{id} -> 200 and /items -> 403 even if /v1/me -> 403 -> still foreign_playlist
        api_mod._reset_spotify_token_cache()

        def _sess_get_foreign_no_me_scope(_self, url, headers=None, timeout=12):
            if url.endswith('/v1/playlists/pl_other2'):
                return _MockResp(200, {'name': 'Tonton 2', 'owner': {'display_name': 'Ajeno'}, 'items': {'total': 180, 'items': []}})
            if '/v1/playlists/pl_other2/items' in url:
                return _MockResp(403, {})
            if url.endswith('/v1/me'):
                return _MockResp(403, {})
            return _MockResp(404)

        with patch.object(api_mod, '_get_spotify_credentials', return_value=('cid', 'csec')), \
             patch.object(api_mod, '_get_spotify_user_token', return_value='tok_pl_only'), \
             patch('requests.Session.get', new=_sess_get_foreign_no_me_scope):
            name, tracks = api_mod._extract_spotify_api_tracks('playlist', 'pl_other2')
            self.assertIsNone(name)
            self.assertEqual(getattr(api_mod._SPOTIFY_TLS, 'last_api_note', ''), 'foreign_playlist')

        # 4. /playlists/{id} -> 403 and /v1/me -> 403, but /v1/me/playlists -> 200 -> foreign_playlist
        api_mod._reset_spotify_token_cache()

        def _sess_get_me_playlists_ok(_self, url, headers=None, timeout=12):
            if url.endswith('/v1/playlists/pl_restricted'):
                return _MockResp(403, {})
            if '/v1/me/playlists' in url:
                return _MockResp(200, {'items': []})
            if url.endswith('/v1/me'):
                return _MockResp(403, {})
            return _MockResp(404)

        with patch.object(api_mod, '_get_spotify_credentials', return_value=('cid', 'csec')), \
             patch.object(api_mod, '_get_spotify_user_token', return_value='tok_pl_scope'), \
             patch('requests.Session.get', new=_sess_get_me_playlists_ok):
            name, tracks = api_mod._extract_spotify_api_tracks('playlist', 'pl_restricted')
            self.assertIsNone(name)
            self.assertEqual(getattr(api_mod._SPOTIFY_TLS, 'last_api_note', ''), 'foreign_playlist')

    def test_lyrics_lrc_sidecar_and_save_preserves_timestamps(self):
        song_dir = os.path.join(config.DOWNLOAD_FOLDER, 'Musica')
        os.makedirs(song_dir, exist_ok=True)
        flac_path = os.path.join(song_dir, 'test_song.flac')
        lrc_path = os.path.join(song_dir, 'test_song.lrc')
        with open(flac_path, 'wb') as f:
            f.write(b'fLaC')
        with open(lrc_path, 'w', encoding='utf-8') as f:
            f.write('[00:01.00] Primera linea\n[00:05.50] Segunda linea\n')

        res = self.client.get('/lyrics/Musica/test_song.flac')
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertTrue(data['found'])
        self.assertEqual(data['source'], 'local_lrc')
        self.assertTrue(data['has_sync'])
        self.assertIn('[00:01.00]', data['synced_text'])
        self.assertEqual(data['plain_text'], 'Primera linea\nSegunda linea')

        # Save synced lyrics onto an ogg file -> creates .lrc sidecar preserving timestamps
        ogg_path = os.path.join(song_dir, 'another.ogg')
        with open(ogg_path, 'wb') as f:
            f.write(b'OggS')
        save_res = self.client.post(
            '/save_lyrics_to_file',
            headers={'Authorization': f'Bearer {self.admin_token}'},
            json={
                'path': 'Musica/another.ogg',
                'text': 'Linea A\nLinea B',
                'synced_text': '[00:10.20] Linea A\n[00:14.00] Linea B',
            },
        )
        self.assertEqual(save_res.status_code, 200)
        sdata = save_res.get_json()
        self.assertTrue(sdata['ok'])
        self.assertTrue(sdata['has_sync'])
        self.assertTrue(sdata['lrc_written'])
        with open(os.path.join(song_dir, 'another.lrc'), 'r', encoding='utf-8') as f:
            self.assertIn('[00:10.20] Linea A', f.read())

        # Saving plain lyrics onto an MP3 with an existing .lrc removes stale .lrc
        from mutagen.id3 import ID3
        mp3_stale = os.path.join(song_dir, 'stale_sync.mp3')
        lrc_stale = os.path.join(song_dir, 'stale_sync.lrc')
        ID3().save(mp3_stale)
        with open(lrc_stale, 'w', encoding='utf-8') as f:
            f.write('[00:01.00] Viejo verso\n')

        r_plain = self.client.post(
            '/save_lyrics_to_file',
            headers={'Authorization': f'Bearer {self.admin_token}'},
            json={'path': 'Musica/stale_sync.mp3', 'text': 'Nuevo verso plano', 'synced_text': ''},
        )
        self.assertEqual(r_plain.status_code, 200)
        self.assertTrue(r_plain.get_json()['tag_saved'])
        self.assertFalse(os.path.exists(lrc_stale))
        r_get_plain = self.client.get('/lyrics/Musica/stale_sync.mp3')
        self.assertEqual(r_get_plain.get_json()['plain_text'], 'Nuevo verso plano')

        # Reject saving lyrics on non-audio files (.mp4 / .db)
        for bad_ext in ('movie.mp4', 'kraken.db'):
            r_bad = self.client.post(
                '/save_lyrics_to_file',
                headers={'Authorization': f'Bearer {self.admin_token}'},
                json={'path': bad_ext, 'text': 'hacked'},
            )
            self.assertIn(r_bad.status_code, (400, 403))

    def test_share_player_opengraph_and_offline_template_hooks(self):
        song_dir = os.path.join(config.DOWNLOAD_FOLDER, 'Musica')
        os.makedirs(song_dir, exist_ok=True)
        mp3_path = os.path.join(song_dir, 'share_track.mp3')
        with open(mp3_path, 'wb') as f:
            f.write(b'ID3')

        conn = db_mod.get_db()
        conn.execute(
            "INSERT INTO media (title, artist, album, tmdb_year, rel_path, filename, folder, full_folder, media_type, is_adult, is_hidden, duration_sec) "
            "VALUES ('Track Demo', 'Artist Demo', 'Album Demo', '2025', 'Musica/share_track.mp3', 'share_track.mp3', 'Musica', 'Musica', 'audio', 0, 0, 200)"
        )
        conn.commit()
        conn.close()

        create_res = self.client.post(
            '/api/share/create',
            headers={'Authorization': f'Bearer {self.admin_token}'},
            json={'path': 'Musica/share_track.mp3', 'expires_in_hours': 24},
        )
        self.assertEqual(create_res.status_code, 200)
        tok = create_res.get_json()['token']

        page = self.client.get(f'/share/{tok}')
        self.assertEqual(page.status_code, 200)
        html = page.get_data(as_text=True)
        self.assertIn('property="og:image"', html)
        self.assertIn(f'/share/{tok}/cover', html)
        self.assertIn('/assets/fontawesome.min.css', html)
        self.assertNotIn('cdnjs.cloudflare.com', html)

        # Verify inject_offline_template still injects mobile & desktop offline buttons cleanly
        tpl_path = os.path.join(config.BASE_DIR, 'templates', 'index.html')
        with open(tpl_path, 'r', encoding='utf-8') as f:
            raw_html = f.read()
        injected = offline_tpl_mod.inject_offline_template(raw_html)
        self.assertIn('id="btn-offline-save"', injected)
        self.assertIn('id="btn-offline-save-desktop"', injected)
        self.assertIn('id="story-card-modal"', injected)


if __name__ == '__main__':
    unittest.main()
