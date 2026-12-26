import json
import os
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

_TEST_ENV_DIR = tempfile.mkdtemp(prefix='kraken_test_env_')
os.environ.setdefault('KRAKEN_APPDATA_DIR', os.path.join(_TEST_ENV_DIR, 'appdata'))
os.environ.setdefault('KRAKEN_MEDIA_PATH', os.path.join(_TEST_ENV_DIR, 'media'))
os.environ.setdefault('KRAKEN_NO_STARTUP_WAIT', '1')

import app as app_mod
import config
import routes.hls as hls_mod
import routes.tv_api as tv_api_mod
from services.auth import create_token, hash_password
import services.database as db_mod
from services.hls_transcoder import HLSTranscoder
from services.library import detect_folder_type
import state


class TestRokuSeriesAndHlsQuality(unittest.TestCase):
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
        }

        self.media_dir = os.path.join(self.tmpdir, 'media')
        self.hls_dir = os.path.join(self.tmpdir, 'hls_tmp')
        self.thumbs_dir = os.path.join(self.tmpdir, 'thumbs')
        os.makedirs(self.media_dir, exist_ok=True)
        os.makedirs(self.hls_dir, exist_ok=True)
        os.makedirs(self.thumbs_dir, exist_ok=True)

        db_mod.DB_PATH = os.path.join(self.tmpdir, 'test_roku.db')
        db_mod.USERS_VAULT_PATH = os.path.join(self.tmpdir, 'users_vault.json')
        config.DOWNLOAD_FOLDER = self.media_dir
        config.THUMBNAILS_FOLDER = self.thumbs_dir
        config.TEMP_FOLDER = os.path.join(self.tmpdir, 'temp')
        config.HLS_TEMP_DIR = self.hls_dir
        config.HISTORY_FILE = os.path.join(self.tmpdir, 'history.json')
        db_mod.init_db(sync_vault=False)

        with state.HLS_LOCK:
            self._saved_hls = dict(state.HLS_SESSIONS)
            self._saved_tokens = dict(state.STREAM_TOKENS)
            state.HLS_SESSIONS.clear()
            state.STREAM_TOKENS.clear()

        now = time.time()
        conn = db_mod.get_db()
        conn.execute(
            "INSERT INTO users (email, sid, username, avatar_url, is_superadmin, pin_hash, created_at, role, is_kid_mode) "
            "VALUES ('roku@kraken.local', 'sid_roku', 'RokuUser', '/avatars/a.png', 1, ?, ?, 'admin', 0)",
            (hash_password('pass12345'), now),
        )

        # Create dummy files on disk for HLS endpoint validation
        self.sample_rel = 'Video/Peliculas/Sample Movie.mkv'
        self.sample_full = os.path.join(self.media_dir, self.sample_rel)
        os.makedirs(os.path.dirname(self.sample_full), exist_ok=True)
        with open(self.sample_full, 'wb') as fh:
            fh.write(b'\x00' * 1024)

        rows = [
            # Series incorrectly stored as 'movie' in DB (Temporada 1 + Temporada 2 + mixed casing)
            ('Video/Series/Harry Potter/Temporada 1/S01E01.mkv', 'S01E01.mkv', 'Ep 1', 'movie', 1001, 'Harry Potter', 3720),
            ('Video/Series/harry potter/Temporada 2/S02E01.mkv', 'S02E01.mkv', 'Ep 2', 'movie', 1001, 'Harry Potter', 3600),
            # Series with S01 / OVAs folders
            ('Video/Anime/Cowboy Bebop/S01/01.mkv', '01.mkv', 'Asteroid Blues', 'movie', 2002, 'Cowboy Bebop', 1500),
            ('Video/Anime/Cowboy Bebop/OVAs/Special.mkv', 'Special.mkv', 'Session XX', 'movie', 2002, 'Cowboy Bebop', 1400),
            # Standalone movie inside Video/Anime (must NOT be classified as series!)
            ('Video/Anime/Akira (1988).mkv', 'Akira (1988).mkv', 'Akira', 'movie', 3003, 'Akira', 7440),
            # Normal movie
            (self.sample_rel, 'Sample Movie.mkv', 'Sample Movie', 'movie', 4004, 'Sample Movie', 5400),
        ]
        self.sample_media_id = None
        for rel, fn, title, ftype, tmdb_id, tmdb_title, dur in rows:
            cur = conn.execute(
                "INSERT INTO media (rel_path, folder, full_folder, filename, title, media_type, folder_type, tmdb_id, tmdb_title, duration_sec, is_adult, is_hidden) "
                "VALUES (?, 'Video', 'Video', ?, ?, 'video', ?, ?, ?, ?, 0, 0)",
                (rel, fn, title, ftype, tmdb_id, tmdb_title, dur),
            )
            if rel == self.sample_rel:
                self.sample_media_id = cur.lastrowid

        conn.commit()
        conn.close()

        self.client = app_mod.app.test_client()
        self.tok = create_token('roku@kraken.local', 'RokuUser', True, role='admin')
        self.hdr = {'Authorization': f'Bearer {self.tok}'}

    def tearDown(self):
        for k, v in self._saved.items():
            if k == 'DB_PATH':
                db_mod.DB_PATH = v
            elif k == 'USERS_VAULT_PATH':
                db_mod.USERS_VAULT_PATH = v
            else:
                setattr(config, k, v)
        with state.HLS_LOCK:
            state.HLS_SESSIONS.clear()
            state.HLS_SESSIONS.update(self._saved_hls)
            state.STREAM_TOKENS.clear()
            state.STREAM_TOKENS.update(self._saved_tokens)
        self._tmpdir_obj.cleanup()

    def test_series_detection_roots_and_casing_preservation(self):
        self.assertEqual(
            tv_api_mod._tv_series_root(['Video', 'Series', 'Harry Potter', 'Temporada 1', 'S01E01.mkv']),
            'Video/Series/Harry Potter',
        )
        self.assertEqual(
            tv_api_mod._tv_series_root(['Video', 'Anime', 'Cowboy Bebop', 'S01', '01.mkv']),
            'Video/Anime/Cowboy Bebop',
        )
        self.assertEqual(
            tv_api_mod._tv_series_root(['Video', 'Anime', 'Cowboy Bebop', 'OVAs', 'Special.mkv']),
            'Video/Anime/Cowboy Bebop',
        )
        self.assertEqual(
            tv_api_mod._tv_series_root(['Video', 'Series', 'Show', 'Especiales', 'ep.mkv']),
            'Video/Series/Show',
        )
        self.assertEqual(
            tv_api_mod._tv_series_root(['Video', 'Series', 'Show', 'T2', 'ep.mkv']),
            'Video/Series/Show',
        )

        # Standalone anime movie must stay movie
        self.assertFalse(
            tv_api_mod._is_series_row({'rel_path': 'Video/Anime/Akira (1988).mkv', 'folder_type': 'movie'})
        )
        # Episode inside S01 must be detected as series even if folder_type='movie'
        self.assertTrue(
            tv_api_mod._is_series_row({'rel_path': 'Video/Anime/Cowboy Bebop/S01/01.mkv', 'folder_type': 'movie'})
        )
        # Word boundary sanity: 'El Templo.mkv' is a movie
        self.assertFalse(
            tv_api_mod._is_series_row({'rel_path': 'Video/Peliculas/El Templo.mkv', 'folder_type': 'movie'})
        )
        self.assertEqual(detect_folder_type('Video/Peliculas/El Templo.mkv'), 'movie')

    def test_tv_library_groups_series_zero_duration_and_preserves_case(self):
        r = self.client.get('/api/tv/library?offset=0&limit=60', headers=self.hdr)
        self.assertEqual(r.status_code, 200)
        items = r.get_json()['items']

        by_title = {it['title']: it for it in items}
        self.assertIn('Harry Potter', by_title)
        self.assertIn('Cowboy Bebop', by_title)
        self.assertIn('Akira', by_title)
        self.assertIn('Sample Movie', by_title)

        hp = by_title['Harry Potter']
        self.assertEqual(hp['kind'], 'series')
        self.assertEqual(hp['duration_seconds'], 0)
        self.assertEqual(hp['episode_count'], 2)
        self.assertEqual(hp['season_count'], 2)
        # Original disk casing must be preserved for watchlist compatibility
        self.assertEqual(hp['path'], 'Video/Series/Harry Potter')
        self.assertEqual(hp['tmdb_id'], 1001)

        cb = by_title['Cowboy Bebop']
        self.assertEqual(cb['kind'], 'series')
        self.assertEqual(cb['duration_seconds'], 0)
        self.assertEqual(cb['episode_count'], 2)
        self.assertEqual(cb['season_count'], 2)
        self.assertEqual(cb['path'], 'Video/Anime/Cowboy Bebop')

        akira = by_title['Akira']
        self.assertEqual(akira['kind'], 'movie')
        self.assertEqual(akira['duration_seconds'], 7440)

    def test_tv_library_returns_whole_catalog_in_one_request(self):
        conn = db_mod.get_db()
        for i in range(150):
            conn.execute(
                "INSERT INTO media (rel_path, folder, full_folder, filename, title, media_type, folder_type, duration_sec, is_adult, is_hidden) "
                "VALUES (?, 'Video', 'Video', ?, ?, 'video', 'movie', 5400, 0, 0)",
                (f'Video/Peliculas/Extra {i}.mkv', f'Extra {i}.mkv', f'Extra {i}'),
            )
        conn.commit()
        conn.close()
        data = self.client.get('/api/tv/library?offset=0&limit=1000', headers=self.hdr).get_json()
        self.assertGreaterEqual(len(data['items']), 150)
        self.assertIsNone(data['next_offset'])

    def test_tv_episodes_tmdb_id_fallback(self):
        r = self.client.get('/api/tv/episodes?path=Video/Series/MovedName&tmdb_id=1001', headers=self.hdr)
        self.assertEqual(r.status_code, 200)
        data = r.get_json()
        self.assertEqual(data['episode_count'], 2)
        self.assertEqual(data['season_count'], 2)

    def test_analyze_media_includes_explicit_audio_index(self):
        fake_ffprobe = {
            'format': {'duration': '5400.0'},
            'streams': [
                {'codec_type': 'video', 'codec_name': 'h264', 'pix_fmt': 'yuv420p', 'width': 1920, 'height': 1080},
                {'codec_type': 'audio', 'codec_name': 'aac', 'channels': 2, 'tags': {'language': 'eng', 'title': 'English'}},
                {'codec_type': 'audio', 'codec_name': 'eac3', 'channels': 6, 'tags': {'language': 'spa', 'title': 'Latino'}},
            ],
        }
        tc = HLSTranscoder(ffmpeg_path='ffmpeg', ffprobe_path='ffprobe')
        with patch('services.hls_transcoder.subprocess.run') as mock_run:
            mock_run.return_value.stdout = json.dumps(fake_ffprobe)
            mock_run.return_value.returncode = 0
            analysis = tc.analyze_media('fake.mkv')

        self.assertIsNotNone(analysis)
        self.assertEqual([t['index'] for t in analysis['audio_tracks']], [0, 1])
        self.assertEqual(analysis['audio_tracks'][1]['language'], 'Español')

    def test_ffmpeg_cmd_quality_and_copy_bsf_and_av_sync(self):
        tc = HLSTranscoder(ffmpeg_path='ffmpeg', ffprobe_path='ffprobe')
        analysis_h264 = {
            'video_codec': 'h264',
            'pix_fmt': 'yuv420p',
            'width': 1920,
            'height': 1080,
            'is_over_1080p': False,
            'video_needs_transcode': False,
            'audio_tracks': [{'index': 0, 'channels': 2}],
        }
        # 1) Copy stream with start_time > 0 -> must include h264_mp4toannexb, -hls_init_time 2, NO first_pts=0
        cmd_copy, reenc = tc._build_ffmpeg_hls_cmd(
            'in.mp4', self.hls_dir, os.path.join(self.hls_dir, 'playlist.m3u8'),
            analysis_h264, normalized_audio_index=0, start_time=120.0, virtual_vod=False, quality='original',
        )
        self.assertFalse(reenc)
        self.assertIn('h264_mp4toannexb', cmd_copy)
        self.assertIn('-hls_init_time', cmd_copy)
        af_val = cmd_copy[cmd_copy.index('-af') + 1]
        self.assertEqual(af_val, 'aresample=async=1')
        self.assertNotIn('first_pts=0', af_val)

        # 2) Quality 720p -> forces re-encode + scale=-2:'min(720,ih)'
        with patch.object(tc, '_detect_video_encoder', return_value='libx264'):
            cmd_720, reenc_720 = tc._build_ffmpeg_hls_cmd(
                'in.mkv', self.hls_dir, os.path.join(self.hls_dir, 'playlist.m3u8'),
                analysis_h264, normalized_audio_index=0, start_time=0.0, virtual_vod=False, quality='720p',
            )
        self.assertTrue(reenc_720)
        self.assertIn('-vf', cmd_720)
        self.assertIn("scale=-2:'min(720,ih)'", cmd_720)

    def test_hls_play_roku_forces_no_virtual_vod_and_accepts_quality(self):
        rt = self.client.post(
            '/api/stream/token',
            headers=self.hdr,
            json={'id': self.sample_media_id, 'session_id': 'roku_sess_01'},
        )
        self.assertEqual(rt.status_code, 200)
        stream_tok = rt.get_json()['token']

        fake_analysis = {
            'video_codec': 'hevc',
            'pix_fmt': 'yuv420p10le',
            'width': 1920,
            'height': 1080,
            'duration': 5400.0,
            'is_over_1080p': False,
            'hls_can_copy_video': False,
            'can_remux': False,
            'needs_audio_transcode': True,
            'video_needs_transcode': True,
            'direct_play': False,
            'audio_tracks': [
                {'index': 0, 'language': 'Inglés', 'language_code': 'eng', 'title': '', 'codec': 'eac3', 'channels': 6},
                {'index': 1, 'language': 'Español', 'language_code': 'spa', 'title': 'Latino', 'codec': 'aac', 'channels': 2},
            ],
            'embedded_subtitles': [],
        }

        class FakeProc:
            pid = 99999
            def poll(self):
                return None

        captured = {}
        def fake_start(input_file, output_dir, **kwargs):
            captured.update(kwargs)
            return FakeProc(), fake_analysis['audio_tracks'], kwargs.get('selected_audio_index') or 0, None

        for q in ('720p', '480p'):
            captured.clear()
            with patch.object(hls_mod.hls_transcoder, 'analyze_media', return_value=fake_analysis), \
                 patch.object(hls_mod.hls_transcoder, 'start_hls_session', side_effect=fake_start), \
                 patch.object(hls_mod, '_wait_hls_ready', return_value=(True, None)):
                rp = self.client.get(
                    f'/api/hls/play?id={self.sample_media_id}&token={stream_tok}&sid=roku_sess_01&client=roku&audio_track=1&start=300&quality={q}',
                    headers=self.hdr,
                )
            self.assertEqual(rp.status_code, 200)
            payload = rp.get_json()
            self.assertFalse(payload['virtual_vod'])
            self.assertEqual(payload['quality'], q)
            self.assertEqual(payload['selected_audio_track'], 1)
            self.assertFalse(captured['virtual_vod'])
            self.assertTrue(captured['force_transcode'])
            self.assertEqual(captured['quality'], q)
            self.assertEqual(state.HLS_SESSIONS['roku_sess_01']['quality'], q)


if __name__ == '__main__':
    unittest.main()
