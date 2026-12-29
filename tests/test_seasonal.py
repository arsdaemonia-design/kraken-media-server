from datetime import datetime
import os
import sys
import tempfile
import time
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import app as app_mod
import config
import routes.api as api_mod
import services.database as db_mod
import services.library as lib_mod
from services.auth import create_token, hash_password
from services.seasonal import (
    build_seasonal_music_row,
    build_seasonal_video_row,
    get_active_season,
)
from services.video_tagger import is_kid_safe_video
import state


class TestSeasonalModuleAndEndpoint(unittest.TestCase):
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

        db_mod.DB_PATH = os.path.join(self.tmpdir, 'test_seasonal.db')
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
        conn.execute(
            "INSERT INTO media (rel_path, filename, folder, full_folder, media_type, title, genre, folder_type, tmdb_title, tmdb_genres, tmdb_rating, is_adult, is_hidden) "
            "VALUES (?, ?, 'Peliculas', 'Video/Peliculas', 'video', ?, ?, 'movie', ?, ?, ?, ?, 0)",
            ('Video/Peliculas/Klaus (2019).mp4', 'Klaus (2019).mp4', 'Klaus', 'Animación, Familia', 'Klaus', 'Animación, Familia', 'PG', 0),
        )
        conn.execute(
            "INSERT INTO media (rel_path, filename, folder, full_folder, media_type, title, genre, folder_type, tmdb_title, tmdb_genres, tmdb_rating, is_adult, is_hidden) "
            "VALUES (?, ?, 'Peliculas', 'Video/Peliculas', 'video', ?, ?, 'movie', ?, ?, ?, ?, 0)",
            ('Video/Peliculas/Violent Night (2022) Christmas.mp4', 'Violent Night (2022) Christmas.mp4', 'Violent Night', 'Terror, Acción', 'Violent Night Christmas', 'Terror, Acción', 'R', 0),
        )
        conn.execute(
            "INSERT INTO media (rel_path, filename, folder, full_folder, media_type, title, artist, album, genre, is_hidden) "
            "VALUES (?, ?, 'Music', 'Music', 'audio', ?, ?, ?, ?, 0)",
            ('Music/Feliz Navidad.mp3', 'Feliz Navidad.mp3', 'Feliz Navidad', 'Luis Miguel', 'Navidades', 'Pop'),
        )
        conn.execute(
            "INSERT INTO media (rel_path, filename, folder, full_folder, media_type, title, artist, album, genre, is_hidden) "
            "VALUES (?, ?, 'Music', 'Music', 'audio', ?, ?, ?, ?, 0)",
            ('Music/Blue Note.mp3', 'Blue Note.mp3', 'Blue Note', 'Miles Davis', 'Classics', 'Jazz'),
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

    def test_seasonal_auto_and_overrides(self):
        self.assertEqual(get_active_season(now=datetime(2026, 12, 2)), 'winter')
        self.assertEqual(get_active_season(now=datetime(2026, 1, 15)), 'winter')
        self.assertEqual(get_active_season(now=datetime(2026, 10, 28)), 'halloween')
        self.assertEqual(get_active_season(now=datetime(2026, 11, 2)), 'muertos')
        self.assertEqual(get_active_season(now=datetime(2026, 4, 10)), 'spring')
        self.assertEqual(get_active_season(now=datetime(2026, 7, 15)), 'summer')
        self.assertEqual(get_active_season(now=datetime(2026, 11, 15)), 'autumn')
        self.assertIsNone(get_active_season(now=datetime(2026, 12, 24), override='off'))
        self.assertEqual(get_active_season(now=datetime(2026, 12, 2), override='halloween'), 'halloween')

    def test_kid_safe_filtering_in_seasonal_videos(self):
        videos = [
            {
                'path': 'Video/Peliculas/Hotel Transylvania Halloween.mp4',
                'title': 'Hotel Transylvania',
                'tmdb_keywords': 'halloween, monster',
                'tmdb_genres': 'Animación, Familia',
                'tmdb_rating': 'PG',
                'is_adult': 0,
            },
            {
                'path': 'Video/Peliculas/The Exorcist.mp4',
                'title': 'The Exorcist',
                'tmdb_keywords': 'halloween, exorcist',
                'tmdb_genres': 'Terror',
                'tmdb_rating': 'R',
                'is_adult': 0,
            },
        ]
        safe_row = build_seasonal_video_row(videos, season_key='halloween', kid_safe_fn=is_kid_safe_video)
        self.assertIsNotNone(safe_row)
        titles = [x['title'] for x in safe_row['items']]
        self.assertIn('Hotel Transylvania', titles)
        self.assertNotIn('The Exorcist', titles)

    def test_music_row_prioritizes_direct_matches(self):
        tracks = [
            {'title': 'Jingle Bell Rock', 'artist': 'Bobby Helms', 'genre': 'Rock'},
            {'title': 'Autumn Leaves', 'artist': 'Bill Evans', 'genre': 'Jazz'},
        ]
        row = build_seasonal_music_row(tracks, season_key='winter', limit=10)
        self.assertIsNotNone(row)
        self.assertEqual(row['direct_count'], 1)
        self.assertEqual(row['items'][0]['title'], 'Jingle Bell Rock')
        self.assertEqual(len(row['items']), 2)

    def test_season_words_are_whole_and_ignore_the_artist(self):
        wrong = [
            {'title': 'Doctor Marihuana', 'artist': 'Cartel De Santa', 'path': 'Audio/Cartel De Santa - Doctor.mp3'},
            {'title': 'Vivir Sin Ella', 'artist': 'Gilberto Santa Rosa'},
            {'title': 'Chasing Cars', 'artist': 'Snow Patrol'},
        ]
        right = [{'title': 'Feliz Navidad', 'artist': 'José Feliciano'}, {'title': 'Villancicos', 'artist': 'Coro'}]
        row = build_seasonal_music_row(wrong + right, season_key='winter')
        self.assertEqual({t['title'] for t in row['items']}, {'Feliz Navidad', 'Villancicos'})
        self.assertIsNone(build_seasonal_music_row([{'title': 'Solo contigo'}, {'title': 'Sunday'}], season_key='spring'))
        self.assertIsNone(build_seasonal_video_row([{'title': 'Himself', 'tmdb_overview': 'Un viaje en tren'}], season_key='winter'))

    def test_api_seasonal_rows_endpoint_and_svg_assets(self):
        res_off = self.client.get('/api/seasonal/rows?season=off', headers=self.viewer_headers)
        self.assertEqual(res_off.status_code, 200)
        self.assertEqual(res_off.get_json()['season'], '')

        res_kid = self.client.get('/api/seasonal/rows?season=winter&kid=1', headers=self.viewer_headers)
        self.assertEqual(res_kid.status_code, 200)
        data = res_kid.get_json()
        self.assertTrue(data['ok'])
        self.assertEqual(data['season'], 'winter')
        self.assertTrue(data['is_kid_mode'])
        vid_titles = [v['title'] for v in data['video_row']['items']]
        self.assertIn('Klaus', vid_titles)
        self.assertNotIn('Violent Night', vid_titles)
        self.assertGreaterEqual(len(data['music_row']['items']), 2)

        svg_res = self.client.get('/assets/seasonal/snowflake_frost.svg')
        self.assertEqual(svg_res.status_code, 200)


if __name__ == '__main__':
    unittest.main()
