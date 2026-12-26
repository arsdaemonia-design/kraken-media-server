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
import services.database as db_mod
import services.library as lib_mod
from services.auth import create_token, hash_password
from services.nfo_reader import parse_video_nfo_and_artwork
from services.podcasts import parse_rss_xml
import state


class TestPhase1VaultsWatchlistPodcastsNfo(unittest.TestCase):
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
            'TEMP_FOLDER': config.TEMP_FOLDER,
            'HLS_TEMP_DIR': config.HLS_TEMP_DIR,
            'HISTORY_FILE': config.HISTORY_FILE,
        }

        self.media_dir = os.path.join(self.tmpdir, 'media')
        self.thumbs_dir = os.path.join(self.tmpdir, 'thumbs')
        self.hls_dir = os.path.join(self.tmpdir, 'hls_tmp')
        os.makedirs(self.media_dir, exist_ok=True)
        os.makedirs(self.thumbs_dir, exist_ok=True)
        os.makedirs(self.hls_dir, exist_ok=True)

        db_mod.DB_PATH = os.path.join(self.tmpdir, 'test_phase1.db')
        db_mod.USERS_VAULT_PATH = os.path.join(self.tmpdir, 'users_vault.json')
        config.DOWNLOAD_FOLDER = self.media_dir
        config.THUMBNAILS_FOLDER = self.thumbs_dir
        api_mod.THUMBNAILS_FOLDER = self.thumbs_dir
        api_mod.DOWNLOAD_FOLDER = self.media_dir
        lib_mod.DOWNLOAD_FOLDER = self.media_dir
        lib_mod.THUMBNAILS_FOLDER = self.thumbs_dir
        config.TEMP_FOLDER = os.path.join(self.tmpdir, 'temp')
        config.HLS_TEMP_DIR = self.hls_dir
        config.HISTORY_FILE = os.path.join(self.tmpdir, 'history.json')

        api_mod._clear_library_caches()
        db_mod.init_db(sync_vault=False)

        with state.USERS_LOCK:
            self._saved_users = dict(state.ACTIVE_USERS)
            state.ACTIVE_USERS.clear()

        now = time.time()
        conn = db_mod.get_db()
        conn.execute(
            "INSERT INTO users (email, sid, username, avatar_url, is_superadmin, pin_hash, created_at, role) "
            "VALUES (?, ?, ?, '/avatars/a.png', 1, ?, ?, 'superadmin')",
            ('admin@kraken.local', 'sid_admin', 'AdminEder', hash_password('Pass1234!'), now),
        )
        conn.execute(
            "INSERT INTO users (email, sid, username, avatar_url, is_superadmin, pin_hash, created_at, role) "
            "VALUES (?, ?, ?, '/avatars/a.png', 0, ?, ?, 'user')",
            ('viewer@kraken.local', 'sid_viewer', 'Viewer', hash_password('Pass1234!'), now),
        )
        conn.commit()
        conn.close()

        self.admin_token = create_token('admin@kraken.local', 'AdminEder', True, role='superadmin')
        self.viewer_token = create_token('viewer@kraken.local', 'Viewer', False, role='user')
        self.admin_headers = {'Authorization': f'Bearer {self.admin_token}'}
        self.viewer_headers = {'Authorization': f'Bearer {self.viewer_token}'}
        self.client = app_mod.app.test_client()

    def tearDown(self):
        api_mod._clear_library_caches()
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
        config.TEMP_FOLDER = self._saved['TEMP_FOLDER']
        config.HLS_TEMP_DIR = self._saved['HLS_TEMP_DIR']
        config.HISTORY_FILE = self._saved['HISTORY_FILE']
        self._tmpdir_obj.cleanup()

    def test_audio_vault_classification_and_tv_section_filter(self):
        self.assertEqual(api_mod.classify_audio_vault({'path': 'Music/Rock/Song.mp3', 'genre': 'Rock'}), 'music')
        self.assertEqual(api_mod.classify_audio_vault({'path': 'OSTs/Zelda/Main.mp3', 'genre': 'Soundtrack'}), 'nerd')
        self.assertEqual(api_mod.classify_audio_vault({'path': 'Music/Track.mp3', 'genre': 'Anime OST'}), 'nerd')
        self.assertEqual(api_mod.classify_audio_vault({'path': 'Audiolibros/Dune/ch01.mp3', 'genre': 'Sci-Fi'}), 'audiobook')
        self.assertEqual(api_mod.classify_audio_vault({'path': 'Music/Libro.m4b', 'genre': 'Spoken'}), 'audiobook')

        conn = db_mod.get_db()
        now = time.time()
        rows = [
            ('Music/Indie/TrackA.mp3', 'Indie', 'Music/Indie', 'TrackA.mp3', 'audio', 'TrackA', 'BandA', 'AlbumA', 'Indie'),
            ('OSTs/Zelda/SongOfTime.mp3', 'Zelda', 'OSTs/Zelda', 'SongOfTime.mp3', 'audio', 'Song of Time', 'Koji Kondo', 'OoT', 'Video Game Music'),
            ('Audiolibros/Dune/Cap1.m4b', 'Dune', 'Audiolibros/Dune', 'Cap1.m4b', 'audio', 'Cap 1', 'Frank Herbert', 'Dune', 'Audiobook'),
        ]
        for rel, fld, ffld, fn, mtype, title, art, alb, genre in rows:
            conn.execute(
                "INSERT INTO media (rel_path, folder, full_folder, filename, media_type, title, artist, album, genre, duration_sec, is_adult, is_hidden) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 180, 0, 0)",
                (rel, fld, ffld, fn, mtype, title, art, alb, genre),
            )
        conn.commit()
        conn.close()

        res_music = self.client.get('/api/tv/music/library?section=music', headers=self.viewer_headers)
        self.assertEqual(res_music.status_code, 200)
        titles_music = [t['title'] for t in res_music.get_json()['items']]
        self.assertEqual(titles_music, ['TrackA'])

        res_nerd = self.client.get('/api/tv/music/library?section=nerd', headers=self.viewer_headers)
        self.assertEqual(res_nerd.status_code, 200)
        titles_nerd = [t['title'] for t in res_nerd.get_json()['items']]
        self.assertEqual(titles_nerd, ['Song of Time'])

        res_all = self.client.get('/api/tv/music/library?section=all', headers=self.viewer_headers)
        self.assertEqual(res_all.status_code, 200)
        titles_all = sorted([t['title'] for t in res_all.get_json()['items']])
        self.assertEqual(titles_all, ['Song of Time', 'TrackA'])

    def test_video_watchlist_toggle_library_and_auto_remove_on_finish(self):
        conn = db_mod.get_db()
        cur = conn.execute(
            "INSERT INTO media (rel_path, folder, full_folder, filename, media_type, title, folder_type, duration_sec, is_adult, is_hidden) "
            "VALUES (?, 'Peliculas', 'Video/Peliculas', ?, 'video', ?, 'movie', 7440, 0, 0)",
            ('Video/Peliculas/Akira (1988).mkv', 'Akira (1988).mkv', 'Akira'),
        )
        media_id = cur.lastrowid
        conn.commit()
        conn.close()

        # Toggle ON via web API
        res = self.client.post(
            '/api/watchlist/toggle',
            json={'item_key': 'Video/Peliculas/Akira (1988).mkv', 'media_path': 'Video/Peliculas/Akira (1988).mkv', 'media_type': 'video'},
            headers=self.viewer_headers,
        )
        self.assertEqual(res.status_code, 200)
        self.assertTrue(res.get_json()['in_watchlist'])

        # Library reflects in_watchlist=True
        lib_data = lib_mod.generar_biblioteca_viva(owner_email='viewer@kraken.local')
        vid = next(f for f in lib_data['files'] if f['path'] == 'Video/Peliculas/Akira (1988).mkv')
        self.assertTrue(vid['in_watchlist'])

        # TV Watchlist endpoint returns the item
        tv_wl = self.client.get('/api/tv/watchlist', headers=self.viewer_headers)
        self.assertEqual(tv_wl.status_code, 200)
        self.assertIn('Video/Peliculas/Akira (1988).mkv', tv_wl.get_json()['keys'])

        # Finishing the video auto-removes it from user_watchlist
        prog_res = self.client.post(
            '/api/progress',
            json={'media_id': media_id, 'progress_seconds': 7400, 'duration_seconds': 7440, 'force_finished': True},
            headers=self.viewer_headers,
        )
        self.assertEqual(prog_res.status_code, 200)

        wl_after = self.client.get('/api/watchlist', headers=self.viewer_headers)
        self.assertEqual(wl_after.status_code, 200)
        self.assertEqual(wl_after.get_json()['keys'], [])

    def test_tinymediamanager_nfo_reader_and_metadata_locked_protection(self):
        movie_dir = os.path.join(self.media_dir, 'Video', 'Peliculas', 'Macario (1960)')
        os.makedirs(movie_dir, exist_ok=True)
        video_file = os.path.join(movie_dir, 'Macario (1960).mkv')
        with open(video_file, 'wb') as f:
            f.write(b'\x00' * 1024)

        # Create local poster.jpg and fanart.jpg
        Image.new('RGB', (400, 600), (25, 180, 120)).save(os.path.join(movie_dir, 'poster.jpg'), 'JPEG')
        Image.new('RGB', (1280, 720), (30, 60, 150)).save(os.path.join(movie_dir, 'fanart.jpg'), 'JPEG')

        nfo_xml = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<movie>
  <title>Macario</title>
  <originaltitle>Macario</originaltitle>
  <year>1960</year>
  <rating>8.5</rating>
  <mpaa>B-15</mpaa>
  <tagline>La muerte también tiene hambre</tagline>
  <plot>Un humilde leñador mexicano hace un trato con la Muerte.</plot>
  <genre>Drama</genre>
  <genre>Fantasía</genre>
  <country>México</country>
  <director>Roberto Gavaldón</director>
  <actor><name>Ignacio López Tarso</name></actor>
  <tmdbid>52391</tmdbid>
</movie>
"""
        with open(os.path.join(movie_dir, 'Macario (1960).nfo'), 'w', encoding='utf-8') as f:
            f.write(nfo_xml)

        parsed = parse_video_nfo_and_artwork(video_file, self.thumbs_dir)
        self.assertIsNotNone(parsed)
        self.assertEqual(parsed['tmdb_title'], 'Macario')
        self.assertEqual(parsed['tmdb_year'], '1960')
        self.assertEqual(parsed['tmdb_country'], 'MX')
        self.assertIn('Drama', parsed['tmdb_genres'])
        self.assertTrue(parsed['tmdb_poster'].startswith('custom_poster_'))
        self.assertTrue(parsed['tmdb_backdrop'].startswith('custom_backdrop_'))
        self.assertTrue(os.path.exists(os.path.join(self.thumbs_dir, parsed['tmdb_poster'])))

        # Upsert into DB as real scanner does (picks up .nfo and local poster/fanart automatically)
        rel_path = 'Video/Peliculas/Macario (1960)/Macario (1960).mkv'
        conn = db_mod.get_db()
        lib_mod._upsert_media_file(conn.cursor(), video_file)
        conn.commit()
        nfo_row = conn.execute("SELECT tmdb_title, tmdb_country, tmdb_poster, tmdb_backdrop FROM media WHERE rel_path = ?", (rel_path,)).fetchone()
        conn.close()
        self.assertEqual(nfo_row['tmdb_title'], 'Macario')
        self.assertEqual(nfo_row['tmdb_country'], 'MX')
        self.assertTrue(nfo_row['tmdb_poster'].startswith('custom_poster_'))
        self.assertTrue(nfo_row['tmdb_backdrop'].startswith('custom_backdrop_'))

        # SuperAdmin edits manual ficha + locks it (no PIN needed)
        upd = self.client.post(
            '/library/update_video_meta',
            json={
                'path': rel_path,
                'tmdb_title': 'Macario Edición Restaurada',
                'tmdb_year': '1960',
                'tmdb_genres': 'Drama, Clásico Mexicano',
                'tmdb_country': 'MX',
                'metadata_locked': True,
            },
            headers=self.admin_headers,
        )
        self.assertEqual(upd.status_code, 200)
        self.assertTrue(upd.get_json()['success'])

        # Upload manual artwork via SuperAdmin JWT
        buf = io.BytesIO()
        Image.new('RGB', (800, 1200), (200, 40, 60)).save(buf, format='JPEG')
        buf.seek(0)
        up_res = self.client.post(
            '/api/video/upload_artwork',
            data={'file': (buf, 'manual_poster.jpg'), 'path': rel_path, 'kind': 'poster'},
            headers=self.admin_headers,
            content_type='multipart/form-data',
        )
        self.assertEqual(up_res.status_code, 200)
        uploaded_fn = up_res.get_json()['filename']
        self.assertTrue(uploaded_fn.startswith('custom_poster_'))

        # Modify .nfo title externally and re-run scanner upsert -> metadata_locked=1 must protect manual title & artwork
        with open(os.path.join(movie_dir, 'Macario (1960).nfo'), 'w', encoding='utf-8') as f:
            f.write('<movie><title>Overwritten External Title</title></movie>')
        conn = db_mod.get_db()
        lib_mod._upsert_media_file(conn.cursor(), video_file)
        conn.commit()
        row = conn.execute("SELECT tmdb_title, tmdb_poster, metadata_locked FROM media WHERE rel_path = ?", (rel_path,)).fetchone()
        conn.close()
        self.assertEqual(row['metadata_locked'], 1)
        self.assertEqual(row['tmdb_title'], 'Macario Edición Restaurada')
        self.assertEqual(row['tmdb_poster'], uploaded_fn)

    def test_podcasts_rss_parser_subscribe_and_progress(self):
        sample_rss = """<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:itunes="http://www.itunes.com/dtds/podcast-1.0.dtd">
  <channel>
    <title>Café Tech MX</title>
    <itunes:author>Kraken Cast</itunes:author>
    <description>Charlas técnicas semanales.</description>
    <itunes:image href="https://example.com/podcast-cover.jpg"/>
    <item>
      <guid>ep-001</guid>
      <title>Episodio 1: Self-Hosting</title>
      <itunes:duration>01:02:05</itunes:duration>
      <enclosure url="https://cdn.example.com/ep1.mp3" type="audio/mpeg" length="12345"/>
      <description><![CDATA[<p>Guía práctica de servidores caseros.</p>]]></description>
    </item>
  </channel>
</rss>""".encode('utf-8')
        parsed = parse_rss_xml(sample_rss, 'https://example.com/feed.xml')
        self.assertEqual(parsed['feed']['title'], 'Café Tech MX')
        self.assertEqual(parsed['feed']['author'], 'Kraken Cast')
        self.assertEqual(len(parsed['episodes']), 1)
        self.assertEqual(parsed['episodes'][0]['duration_seconds'], 3725)
        self.assertEqual(parsed['episodes'][0]['audio_url'], 'https://cdn.example.com/ep1.mp3')

        with patch('services.podcasts.fetch_and_parse_rss', return_value=parsed):
            sub_res = self.client.post(
                '/api/podcasts/subscribe',
                json={'feed_url': 'https://example.com/feed.xml'},
                headers=self.viewer_headers,
            )
            self.assertEqual(sub_res.status_code, 200)
            self.assertEqual(sub_res.get_json()['title'], 'Café Tech MX')

            prog_res = self.client.post(
                '/api/podcasts/progress',
                json={
                    'episode_uid': 'ep-001',
                    'feed_url': 'https://example.com/feed.xml',
                    'episode_title': 'Episodio 1: Self-Hosting',
                    'audio_url': 'https://cdn.example.com/ep1.mp3',
                    'artwork_url': 'https://example.com/podcast-cover.jpg',
                    'progress_seconds': 320,
                    'duration_seconds': 3725,
                    'playback_rate': 1.5,
                },
                headers=self.viewer_headers,
            )
            self.assertEqual(prog_res.status_code, 200)

            subs = self.client.get('/api/podcasts/subscriptions', headers=self.viewer_headers)
            self.assertEqual(subs.status_code, 200)
            data = subs.get_json()
            self.assertEqual(len(data['subscriptions']), 1)
            self.assertEqual(len(data['continue_listening']), 1)
            self.assertEqual(data['continue_listening'][0]['playback_rate'], 1.5)

    def test_quick_kid_mode_query_param(self):
        conn = db_mod.get_db()
        conn.execute(
            "INSERT INTO media (rel_path, folder, full_folder, filename, media_type, title, folder_type, tmdb_rating, is_adult, is_hidden) "
            "VALUES ('Video/Peliculas/ToyStory.mkv', 'Peliculas', 'Video/Peliculas', 'ToyStory.mkv', 'video', 'Toy Story', 'movie', 'G', 0, 0)"
        )
        conn.execute(
            "INSERT INTO media (rel_path, folder, full_folder, filename, media_type, title, folder_type, tmdb_rating, is_adult, is_hidden) "
            "VALUES ('Video/Peliculas/Deadpool.mkv', 'Peliculas', 'Video/Peliculas', 'Deadpool.mkv', 'video', 'Deadpool', 'movie', 'R', 0, 0)"
        )
        conn.execute(
            "INSERT INTO media (rel_path, folder, full_folder, filename, media_type, title, folder_type, tmdb_rating, is_adult, is_hidden) "
            "VALUES ('Video/Adult/Secret.mkv', 'Adult', 'Video/Adult', 'Secret.mkv', 'video', 'Secret', 'movie', '18', 1, 0)"
        )
        conn.commit()
        conn.close()

        full_res = self.client.get('/biblioteca?fresh=1', headers=self.viewer_headers).get_json()
        self.assertFalse(full_res['is_kid_mode'])
        full_titles = {f['title'] for f in full_res['files']}
        self.assertIn('Toy Story', full_titles)
        self.assertIn('Deadpool', full_titles)

        kid_res = self.client.get('/biblioteca?fresh=1&kid=1', headers=self.viewer_headers).get_json()
        self.assertTrue(kid_res['is_kid_mode'])
        self.assertFalse(kid_res['account_kid_locked'])
        kid_titles = {f['title'] for f in kid_res['files']}
        self.assertIn('Toy Story', kid_titles)
        self.assertNotIn('Deadpool', kid_titles)
        self.assertNotIn('Secret', kid_titles)

    def test_kid_rating_normalization_and_repair_endpoint(self):
        from services.video_tagger import normalize_rating, is_kid_safe_video

        self.assertEqual(normalize_rating('Rated R for strong horror violence'), 'R')
        self.assertEqual(normalize_rating('MX:B15'), 'B-15')
        self.assertEqual(normalize_rating('AA'), 'G')
        self.assertEqual(normalize_rating('TV-Y7'), 'PG')
        self.assertEqual(normalize_rating('FSK 16'), '16+')
        self.assertIsNone(normalize_rating('Not Rated'))
        self.assertIsNone(normalize_rating('NR'))
        self.assertEqual(normalize_rating('18+'), '18+')

        # Reglas Netflix Kids
        self.assertFalse(is_kid_safe_video({'title': '13 fantasmas', 'tmdb_genres': 'Terror, Suspense', 'tmdb_rating': 'R'}))
        self.assertFalse(is_kid_safe_video({'title': '300', 'tmdb_genres': 'Acción, Bélica', 'tmdb_rating': 'R'}))
        self.assertFalse(is_kid_safe_video({'title': '4bia', 'tmdb_genres': 'Terror', 'tmdb_rating': None}))
        self.assertFalse(is_kid_safe_video({'title': '8 Mile', 'tmdb_genres': 'Drama, Música', 'tmdb_rating': ''}))
        self.assertFalse(is_kid_safe_video({'title': '99 Moons', 'tmdb_genres': 'Drama, Romance', 'tmdb_rating': ''}))
        self.assertFalse(is_kid_safe_video({'title': 'A Kite', 'tmdb_genres': 'Animación, Acción, Drama', 'tmdb_rating': ''}))
        self.assertFalse(is_kid_safe_video({'title': 'Gore PG', 'tmdb_genres': 'Comedia', 'tmdb_rating': 'PG', 'tmdb_keywords': 'gore, slasher'}))

        self.assertTrue(is_kid_safe_video({'title': 'Toy Story', 'tmdb_genres': 'Animación, Familia, Comedia', 'tmdb_rating': 'G'}))
        self.assertTrue(is_kid_safe_video({'title': 'Alicia a través del espejo', 'tmdb_genres': 'Familia, Fantasía, Aventura', 'tmdb_rating': ''}))
        self.assertTrue(is_kid_safe_video({'title': 'Shrek', 'tmdb_genres': 'Animación, Comedia, Familia', 'tmdb_rating': 'PG'}))
        self.assertTrue(is_kid_safe_video({'title': 'Bluey', 'rel_path': 'Infantil/Caricaturas/Bluey.mp4'}))

        conn = db_mod.get_db()
        conn.executemany(
            "INSERT INTO media (rel_path, folder, full_folder, filename, media_type, title, folder_type, tmdb_genres, tmdb_rating, is_adult, is_hidden) "
            "VALUES (?, 'Peliculas', 'Video/Peliculas', ?, 'video', ?, 'movie', ?, ?, 0, 0)",
            [
                ('Video/Peliculas/4bia.mkv', '4bia.mkv', '4bia', 'Terror', ''),
                ('Video/Peliculas/8Mile.mkv', '8Mile.mkv', '8 Mile', 'Drama, Música', 'Not Rated'),
                ('Video/Peliculas/AKite.mkv', 'AKite.mkv', 'A Kite', 'Animación, Acción, Drama', ''),
                ('Video/Peliculas/Alicia.mkv', 'Alicia.mkv', 'Alicia a través del espejo', 'Familia, Fantasía, Aventura', 'MX:AA'),
                ('Video/Peliculas/Fantasmas.mkv', 'Fantasmas.mkv', '13 fantasmas', 'Terror, Suspense', 'Rated R for horror violence'),
            ],
        )
        conn.commit()
        conn.close()

        rep_res = self.client.post('/api/admin/repair_kid_classifications', json={}, headers=self.admin_headers)
        self.assertEqual(rep_res.status_code, 200)
        rep_json = rep_res.get_json()
        self.assertTrue(rep_json['ok'])
        self.assertGreaterEqual(rep_json['normalized'], 3)

        conn = db_mod.get_db()
        alicia = conn.execute("SELECT tmdb_rating FROM media WHERE title = 'Alicia a través del espejo'").fetchone()
        fantasmas = conn.execute("SELECT tmdb_rating FROM media WHERE title = '13 fantasmas'").fetchone()
        mile = conn.execute("SELECT tmdb_rating FROM media WHERE title = '8 Mile'").fetchone()
        conn.close()
        self.assertEqual(alicia['tmdb_rating'], 'G')
        self.assertEqual(fantasmas['tmdb_rating'], 'R')
        self.assertIsNone(mile['tmdb_rating'])

        kid_web = self.client.get('/biblioteca?fresh=1&kid=1', headers=self.viewer_headers).get_json()
        web_titles = {f['title'] for f in kid_web['files']}
        self.assertIn('Alicia a través del espejo', web_titles)
        for blocked in ('4bia', '8 Mile', 'A Kite', '13 fantasmas'):
            self.assertNotIn(blocked, web_titles)

        kid_tv = self.client.get('/api/tv/library?kid=1', headers=self.viewer_headers).get_json()
        tv_titles = {it['title'] for it in kid_tv['items']}
        self.assertIn('Alicia a través del espejo', tv_titles)
        for blocked in ('4bia', '8 Mile', 'A Kite', '13 fantasmas'):
            self.assertNotIn(blocked, tv_titles)

    def test_apple_podcasts_top_charts_and_discover(self):
        from services import podcasts as pod_mod

        class _FakeResp:
            def __init__(self, payload):
                self._payload = payload
                self.content = b'1'
                self.status_code = 200

            def raise_for_status(self):
                return None

            def json(self):
                return self._payload

        def _fake_get(url, params=None, headers=None, timeout=10):
            if 'genre=1483' in url:
                return _FakeResp({
                    'feed': {
                        'entry': [
                            {
                                'id': {'attributes': {'im:id': '101'}},
                                'im:name': {'label': 'Relatos de la Noche'},
                                'im:artist': {'label': 'Uriel Reyes'},
                                'summary': {'label': 'Historias reales de terror.'},
                                'im:image': [{'label': 'https://img.example/101.jpg'}],
                                'category': {'attributes': {'label': 'Ficción'}},
                            }
                        ]
                    }
                })
            if 'genre=1488' in url:
                return _FakeResp({
                    'feed': {
                        'entry': [
                            {
                                'id': {'attributes': {'im:id': '202'}},
                                'im:name': {'label': 'Criminalista Nocturno'},
                                'im:artist': {'label': 'CN Studio'},
                                'summary': {'label': 'Casos de misterio real.'},
                                'im:image': [{'label': 'https://img.example/202.jpg'}],
                                'category': {'attributes': {'label': 'True Crime'}},
                            }
                        ]
                    }
                })
            if 'itunes.apple.com/lookup' in url:
                return _FakeResp({
                    'results': [
                        {
                            'collectionId': 101,
                            'collectionName': 'Relatos de la Noche',
                            'artistName': 'Uriel Reyes',
                            'feedUrl': 'https://feeds.example.com/relatos.xml',
                            'artworkUrl600': 'https://img.example/relatos600.jpg',
                            'primaryGenreName': 'Ficción',
                            'trackCount': 450,
                        },
                        {
                            'collectionId': 202,
                            'collectionName': 'Criminalista Nocturno',
                            'artistName': 'CN Studio',
                            'feedUrl': 'https://feeds.example.com/criminalista.xml',
                            'artworkUrl600': 'https://img.example/crim600.jpg',
                            'primaryGenreName': 'True Crime',
                            'trackCount': 210,
                        },
                    ]
                })
            return _FakeResp({
                'results': [
                    {
                        'collectionName': 'Relatos de la Noche',
                        'artistName': 'Uriel Reyes',
                        'feedUrl': 'https://feeds.example.com/relatos.xml',
                        'artworkUrl600': 'https://img.example/relatos600.jpg',
                        'primaryGenreName': 'Ficción',
                        'trackCount': 450,
                    },
                    {
                        'collectionName': 'Miedos Extra',
                        'artistName': 'Host X',
                        'feedUrl': 'https://feeds.example.com/miedos.xml',
                        'artworkUrl600': 'https://img.example/miedos600.jpg',
                        'primaryGenreName': 'Society & Culture',
                        'trackCount': 55,
                    },
                ]
            })

        with patch.dict(pod_mod._CHARTS_CACHE, {}, clear=True), patch.dict(pod_mod._SEARCH_CACHE, {}, clear=True):
            with patch('services.podcasts.requests.get', side_effect=_fake_get):
                charts = pod_mod.fetch_apple_top_podcasts(genre_ids=['1483', '1488'], country='MX', limit=10)
                self.assertEqual([c['title'] for c in charts], ['Relatos de la Noche', 'Criminalista Nocturno'])
                self.assertEqual([c['rank'] for c in charts], [1, 2])

                disc = pod_mod.discover_podcasts(preset='terror', country='MX', limit=20)
                self.assertEqual(len(disc['recommended']), 2)
                self.assertEqual([x['title'] for x in disc['items']], ['Relatos de la Noche', 'Criminalista Nocturno', 'Miedos Extra'])

                resp = self.client.get('/api/podcasts/search?preset=terror', headers=self.viewer_headers)
                self.assertEqual(resp.status_code, 200)
                payload = resp.get_json()
                self.assertTrue(payload['ok'])
                self.assertEqual(len(payload['recommended']), 2)
                self.assertEqual(len(payload['items']), 3)

    def test_manifest_orientation_phone_vs_tablet(self):
        phone_res = self.client.get(
            '/manifest.json',
            headers={'User-Agent': 'Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 Chrome/125.0 Mobile Safari/537.36'},
        )
        self.assertEqual(phone_res.status_code, 200)
        self.assertEqual(phone_res.get_json().get('orientation'), 'any')

        ipad_res = self.client.get(
            '/manifest.json',
            headers={'User-Agent': 'Mozilla/5.0 (iPad; CPU OS 17_0 like Mac OS X) AppleWebKit/605.1.15 Safari/604.1'},
        )
        self.assertEqual(ipad_res.status_code, 200)
        self.assertEqual(ipad_res.get_json().get('orientation'), 'any')

        android_tablet_res = self.client.get(
            '/manifest.json',
            headers={'User-Agent': 'Mozilla/5.0 (Linux; Android 14; SM-X710) AppleWebKit/537.36 Chrome/125.0 Safari/537.36'},
        )
        self.assertEqual(android_tablet_res.status_code, 200)
        self.assertEqual(android_tablet_res.get_json().get('orientation'), 'any')

    def test_artist_info_endpoint_resilient_fallback(self):
        # 1. Sin Spotify ni TheAudioDB y con Deezer offline/mínimo -> debe responder 200 seguro con arrays
        with patch('services.artist_metadata.fetch_spotify_artist', return_value=None), \
             patch('services.artist_metadata.fetch_theaudiodb_artist', return_value=None), \
             patch('services.artist_metadata.fetch_wikipedia_bio', return_value=''), \
             patch('services.artist_metadata.fetch_deezer_artist_and_related', return_value={'name': 'Nirvana', 'image_url': 'https://img.example/nirvana.jpg', 'similar': []}), \
             patch('services.artist_metadata._download_and_save_artist_webp', return_value=''):
            res = self.client.get('/api/artist/Nirvana', headers=self.viewer_headers)
            self.assertEqual(res.status_code, 200)
            data = res.get_json()
            self.assertEqual(data['name'], 'Nirvana')
            self.assertEqual(data['image'], 'https://img.example/nirvana.jpg')
            self.assertEqual(data['similar'], [])
            self.assertEqual(data['tags'], [])

        # 2. Proveedores devuelven datos parciales/vacíos -> no debe tronar 500 y respeta tipos
        with patch('services.artist_metadata.fetch_spotify_artist', return_value=None), \
             patch('services.artist_metadata.fetch_theaudiodb_artist', return_value={'name': 'Daft Punk', 'bio_es': '', 'bio_en': '', 'image_url': '', 'tags': ['electronic']}), \
             patch('services.artist_metadata.fetch_wikipedia_bio', return_value=''), \
             patch('services.artist_metadata.fetch_deezer_artist_and_related', return_value={'name': 'Daft Punk', 'image_url': '', 'similar': ['Justice']}):
            res2 = self.client.get('/api/artist/Daft%20Punk', headers=self.viewer_headers)
            self.assertEqual(res2.status_code, 200)
            data2 = res2.get_json()
            self.assertEqual(data2['name'], 'Daft Punk')
            self.assertEqual(data2['similar'], ['Justice'])
            self.assertEqual(data2['tags'], ['electronic'])


if __name__ == '__main__':
    unittest.main()
