import io
import os
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import app as app_mod
import config
import routes.api as api_mod
import services.artist_metadata as am_mod
import services.database as db_mod
import services.library as lib_mod
from services.auth import create_token, hash_password
import state


class _FakeHttpResp:
    def __init__(self, status_code=200, json_data=None, content=b''):
        self.status_code = status_code
        self._json = json_data
        self.content = content

    def json(self):
        return self._json


def _sample_png_bytes():
    buf = io.BytesIO()
    Image.new('RGB', (800, 800), (16, 185, 129)).save(buf, format='PNG')
    return buf.getvalue()


class TestArtistMetadataWithoutLastfm(unittest.TestCase):
    def setUp(self):
        self._tmpdir_obj = tempfile.TemporaryDirectory()
        self.tmpdir = self._tmpdir_obj.name
        self._saved = {
            'DB_PATH': db_mod.DB_PATH,
            'USERS_VAULT_PATH': db_mod.USERS_VAULT_PATH,
            'DOWNLOAD_FOLDER': config.DOWNLOAD_FOLDER,
            'THUMBNAILS_FOLDER': config.THUMBNAILS_FOLDER,
            'API_THUMBNAILS_FOLDER': getattr(api_mod, 'THUMBNAILS_FOLDER', config.THUMBNAILS_FOLDER),
            'API_DOWNLOAD_FOLDER': getattr(api_mod, 'DOWNLOAD_FOLDER', config.DOWNLOAD_FOLDER),
            'LIB_DOWNLOAD_FOLDER': getattr(lib_mod, 'DOWNLOAD_FOLDER', config.DOWNLOAD_FOLDER),
            'LIB_THUMBNAILS_FOLDER': getattr(lib_mod, 'THUMBNAILS_FOLDER', config.THUMBNAILS_FOLDER),
        }
        self.media_dir = os.path.join(self.tmpdir, 'media')
        self.thumbs_dir = os.path.join(self.tmpdir, 'thumbs')
        os.makedirs(self.media_dir, exist_ok=True)
        os.makedirs(self.thumbs_dir, exist_ok=True)

        db_mod.DB_PATH = os.path.join(self.tmpdir, 'test_artist.db')
        db_mod.USERS_VAULT_PATH = os.path.join(self.tmpdir, 'users_vault.json')
        config.DOWNLOAD_FOLDER = self.media_dir
        config.THUMBNAILS_FOLDER = self.thumbs_dir
        api_mod.THUMBNAILS_FOLDER = self.thumbs_dir
        api_mod.DOWNLOAD_FOLDER = self.media_dir
        lib_mod.DOWNLOAD_FOLDER = self.media_dir
        lib_mod.THUMBNAILS_FOLDER = self.thumbs_dir

        db_mod.init_db(sync_vault=False)
        with state.USERS_LOCK:
            self._saved_users = dict(state.ACTIVE_USERS)
            state.ACTIVE_USERS.clear()

        now = time.time()
        conn = db_mod.get_db()
        conn.execute(
            "INSERT INTO users (email, sid, username, avatar_url, is_superadmin, pin_hash, created_at, role) "
            "VALUES (?, ?, ?, '/avatars/a.png', 0, ?, ?, 'user')",
            ('viewer@kraken.local', 'sid_viewer', 'Viewer', hash_password('Pass1234!'), now),
        )
        # Artista local con género propio que NO debe ser sobrescrito aunque Spotify devuelva spotify_tags = []
        conn.execute(
            "INSERT INTO media (rel_path, filename, folder, full_folder, media_type, title, artist, album, genre, play_count, is_hidden) "
            "VALUES (?, ?, 'Music', 'Music', 'audio', ?, ?, ?, ?, 10, 0)",
            ('Music/Zoé - Labios Rotos.mp3', 'Zoé - Labios Rotos.mp3', 'Labios Rotos', 'Zoé', 'MTV Unplugged', 'Rock en Español'),
        )
        conn.execute(
            "INSERT INTO media (rel_path, filename, folder, full_folder, media_type, title, artist, album, genre, play_count, is_hidden) "
            "VALUES (?, ?, 'Music', 'Music', 'audio', ?, ?, ?, ?, 8, 0)",
            ('Music/Enjambre - Visita.mp3', 'Enjambre - Visita.mp3', 'Visita', 'Enjambre', 'Daltónico', 'Rock en Español'),
        )
        conn.commit()
        conn.close()

        self.viewer_token = create_token('viewer@kraken.local', 'Viewer', False, role='user')
        self.viewer_headers = {'Authorization': f'Bearer {self.viewer_token}'}
        self.client = app_mod.app.test_client()

    def tearDown(self):
        with state.USERS_LOCK:
            state.ACTIVE_USERS.clear()
            state.ACTIVE_USERS.update(self._saved_users)
        db_mod.DB_PATH = self._saved['DB_PATH']
        db_mod.USERS_VAULT_PATH = self._saved['USERS_VAULT_PATH']
        config.DOWNLOAD_FOLDER = self._saved['DOWNLOAD_FOLDER']
        config.THUMBNAILS_FOLDER = self._saved['THUMBNAILS_FOLDER']
        api_mod.THUMBNAILS_FOLDER = self._saved['API_THUMBNAILS_FOLDER']
        api_mod.DOWNLOAD_FOLDER = self._saved['API_DOWNLOAD_FOLDER']
        lib_mod.DOWNLOAD_FOLDER = self._saved['LIB_DOWNLOAD_FOLDER']
        lib_mod.THUMBNAILS_FOLDER = self._saved['LIB_THUMBNAILS_FOLDER']
        self._tmpdir_obj.cleanup()

    def test_spotify_webp_cache_and_separate_spotify_tags(self):
        img_bytes = _sample_png_bytes()
        calls = {'spotify': 0, 'wiki': 0, 'deezer': 0}

        def fake_get(url, params=None, headers=None, timeout=4):
            if 'api.spotify.com/v1/search' in url:
                calls['spotify'] += 1
                return _FakeHttpResp(200, {
                    'artists': {
                        'items': [{
                            'id': 'sp123',
                            'name': 'Zoé',
                            'popularity': 75,
                            'followers': {'total': 4200000},
                            'genres': [],  # Simula Spotify vacío sin tocar media.genre
                            'images': [{'url': 'https://cdn.example/zoe.png', 'width': 640}],
                        }]
                    }
                })
            if 'theaudiodb.com' in url:
                return _FakeHttpResp(200, {'artists': None})
            if 'wikipedia.org' in url:
                calls['wiki'] += 1
                return _FakeHttpResp(200, {
                    'type': 'standard',
                    'extract': 'Zoé es una banda mexicana de rock alternativo formada en Cuernavaca en 1994.',
                })
            if 'api.deezer.com/search/artist' in url:
                calls['deezer'] += 1
                return _FakeHttpResp(200, {'data': [{'id': 99, 'name': 'Zoé', 'picture_xl': 'https://dz.example/zoe.jpg'}]})
            if 'api.deezer.com/artist/99/related' in url:
                return _FakeHttpResp(200, {'data': [{'name': 'Siddhartha'}, {'name': 'Enjambre'}]})
            if 'cdn.example/zoe.png' in url:
                return _FakeHttpResp(200, content=img_bytes)
            return _FakeHttpResp(404, {})

        with patch.object(am_mod.requests, 'get', side_effect=fake_get):
            prof1 = am_mod.get_artist_profile('Zoé', spotify_token_fn=lambda: 'fake-token')

        self.assertFalse(prof1['cached'])
        self.assertEqual(prof1['followers'], 4200000)
        self.assertEqual(prof1['spotify_tags'], [])
        self.assertIn('Rock en Español', prof1['tags'])
        self.assertIn('Siddhartha', prof1['similar'])
        self.assertIn('Cuernavaca', prof1['bio'])
        self.assertTrue(prof1['image'].startswith('/caratula/artist_'))
        self.assertTrue(prof1['image'].endswith('.webp'))

        webp_name = os.path.basename(prof1['image'])
        self.assertTrue(os.path.isfile(os.path.join(self.thumbs_dir, webp_name)))

        # Verificar que media.genre NO fue sobrescrito y spotify_tags quedó en su propia columna
        conn = db_mod.get_db()
        m_row = conn.execute("SELECT genre FROM media WHERE LOWER(TRIM(artist)) = 'zoé'").fetchone()
        self.assertEqual(m_row['genre'], 'Rock en Español')
        c_row = conn.execute("SELECT spotify_tags, spotify_followers FROM artist_cache WHERE artist_key = 'zoe'").fetchone()
        self.assertEqual(c_row['spotify_tags'], '[]')
        self.assertEqual(c_row['spotify_followers'], 4200000)
        conn.close()

        # Segunda llamada: debe leer 100% desde SQLite + WebP local sin tocar la red
        def fail_get(*args, **kwargs):
            raise AssertionError("No debía llamar a red con caché activo")

        with patch.object(am_mod.requests, 'get', side_effect=fail_get):
            res = self.client.get('/api/artist/Zo%C3%A9', headers=self.viewer_headers)
            self.assertEqual(res.status_code, 200)
            data = res.get_json()
            self.assertTrue(data['cached'])
            self.assertEqual(data['image'], prof1['image'])
            self.assertEqual(data['followers'], 4200000)

            img_res = self.client.get(prof1['image'])
            self.assertEqual(img_res.status_code, 200)
            self.assertEqual(img_res.mimetype, 'image/webp')
            img_res.close()

    def test_free_providers_without_spotify_and_local_radio_fallback(self):
        # Usuario sin credenciales de Spotify y sin internet en Deezer -> cae a fallback local de género
        with patch.object(am_mod, 'fetch_spotify_artist', return_value=None), \
             patch.object(am_mod, 'fetch_theaudiodb_artist', return_value=None), \
             patch.object(am_mod, 'fetch_wikipedia_bio', return_value=''), \
             patch.object(am_mod, 'fetch_deezer_artist_and_related', return_value=None):
            sim = am_mod.get_similar_artists_free('Zoé')
        self.assertIn('Enjambre', sim)


if __name__ == '__main__':
    unittest.main()
