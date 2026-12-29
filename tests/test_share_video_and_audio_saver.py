import os
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

os.environ.setdefault('KRAKEN_APPDATA_DIR', '/tmp/kraken_ut_appdata')
os.environ.setdefault('KRAKEN_MEDIA_PATH', '/tmp/kraken_ut_media')
os.environ.setdefault('KRAKEN_NO_STARTUP_WAIT', '1')

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import app as app_mod
import config
import routes.api as api_mod
import services.database as db_mod
from services.auth import create_token, hash_password
import state


class TestShareVideoAndAudioSaver(unittest.TestCase):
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
        self.thumbs_dir = os.path.join(self.tmpdir, 'thumbs')
        os.makedirs(os.path.join(self.media_dir, 'Movies'), exist_ok=True)
        os.makedirs(os.path.join(self.media_dir, 'Series', 'Dark', 'Season 1'), exist_ok=True)
        os.makedirs(os.path.join(self.media_dir, 'Music'), exist_ok=True)
        os.makedirs(self.hls_dir, exist_ok=True)
        os.makedirs(self.thumbs_dir, exist_ok=True)

        db_mod.DB_PATH = os.path.join(self.tmpdir, 'test_share.db')
        db_mod.USERS_VAULT_PATH = os.path.join(self.tmpdir, 'users_vault.json')
        config.DOWNLOAD_FOLDER = self.media_dir
        config.THUMBNAILS_FOLDER = self.thumbs_dir
        config.TEMP_FOLDER = os.path.join(self.tmpdir, 'temp')
        config.HLS_TEMP_DIR = self.hls_dir
        config.HISTORY_FILE = os.path.join(self.tmpdir, 'history.json')
        api_mod._clear_library_caches()
        db_mod.init_db(sync_vault=False)

        with state.HLS_LOCK:
            self._saved_hls = dict(state.HLS_SESSIONS)
            self._saved_tokens = dict(state.STREAM_TOKENS)
            state.HLS_SESSIONS.clear()
            state.STREAM_TOKENS.clear()

        self.movie_rel = 'Movies/Interstellar.mp4'
        self.movie_full = os.path.join(self.media_dir, self.movie_rel)
        with open(self.movie_full, 'wb') as f:
            f.write(b'FAKE_MP4_DATA_' * 200)

        # Subtítulo externo SRT
        with open(os.path.join(self.media_dir, 'Movies', 'Interstellar.es.srt'), 'w', encoding='utf-8') as f:
            f.write("1\n00:00:01,000 --> 00:00:04,000\nHola desde Kraken Cine\n")

        self.ep_rel = 'Series/Dark/Season 1/Dark.S01E02.mkv'
        self.ep_full = os.path.join(self.media_dir, self.ep_rel)
        with open(self.ep_full, 'wb') as f:
            f.write(b'FAKE_MKV_DATA_' * 200)

        self.adult_rel = 'Movies/Private.mp4'
        self.adult_full = os.path.join(self.media_dir, self.adult_rel)
        with open(self.adult_full, 'wb') as f:
            f.write(b'PRIVATE_DATA')

        self.audio_rel = 'Music/Track.mp3'
        self.audio_full = os.path.join(self.media_dir, self.audio_rel)
        with open(self.audio_full, 'wb') as f:
            f.write(b'ID3FAKEAUDIO_' * 500)

        conn = db_mod.get_db()
        now = time.time()
        conn.execute(
            "INSERT INTO users (email, sid, username, avatar_url, is_superadmin, pin_hash, created_at, role) "
            "VALUES ('admin@kraken.local', 'sid_adm', 'Admin', '/avatars/a.png', 1, ?, ?, 'admin')",
            (hash_password('pass12345'), now),
        )
        self.movie_id = conn.execute(
            "INSERT INTO media (rel_path, folder, full_folder, filename, title, media_type, folder_type, duration_sec, tmdb_year, tmdb_overview, is_adult, is_hidden) "
            "VALUES (?, 'Movies', 'Movies', 'Interstellar.mp4', 'Interstellar', 'video', 'movie', 10000, '2014', 'Viaje espacial', 0, 0)",
            (self.movie_rel,),
        ).lastrowid
        self.ep_id = conn.execute(
            "INSERT INTO media (rel_path, folder, full_folder, filename, title, media_type, folder_type, duration_sec, tmdb_title, is_adult, is_hidden) "
            "VALUES (?, 'Season 1', 'Series/Dark/Season 1', 'Dark.S01E02.mkv', 'Lies', 'video', 'series', 3000, 'Dark', 0, 0)",
            (self.ep_rel,),
        ).lastrowid
        self.adult_id = conn.execute(
            "INSERT INTO media (rel_path, folder, full_folder, filename, title, media_type, folder_type, duration_sec, is_adult, is_hidden) "
            "VALUES (?, 'Movies', 'Movies', 'Private.mp4', 'Private', 'video', 'movie', 1200, 1, 0)",
            (self.adult_rel,),
        ).lastrowid
        self.audio_id = conn.execute(
            "INSERT INTO media (rel_path, folder, full_folder, filename, title, artist, media_type, duration_sec, bit_rate, is_adult, is_hidden) "
            "VALUES (?, 'Music', 'Music', 'Track.mp3', 'Track Uno', 'Artista', 'audio', 200, 320000, 0, 0)",
            (self.audio_rel,),
        ).lastrowid
        conn.commit()
        conn.close()

        self.client = app_mod.app.test_client()
        self.headers = {'Authorization': f"Bearer {create_token('admin@kraken.local', 'Admin', True, role='admin')}"}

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
        with state.HLS_LOCK:
            state.HLS_SESSIONS.clear()
            state.HLS_SESSIONS.update(self._saved_hls)
            state.STREAM_TOKENS.clear()
            state.STREAM_TOKENS.update(self._saved_tokens)
        self._tmpdir_obj.cleanup()

    def test_share_movie_episode_and_block_adult(self):
        # Movie share -> 200
        r_mov = self.client.post('/api/share/create', headers=self.headers, json={
            'media_id': self.movie_id,
            'expires_in_hours': 12,
        })
        self.assertEqual(r_mov.status_code, 200)
        d_mov = r_mov.get_json()
        self.assertEqual(d_mov['media_type'], 'video')
        tok = d_mov['token']

        # Episode share -> 200 with S01E02
        r_ep = self.client.post('/api/share/create', headers=self.headers, json={
            'media_id': self.ep_id,
            'expires_in_hours': 6,
        })
        self.assertEqual(r_ep.status_code, 200)
        d_ep = r_ep.get_json()
        self.assertEqual(d_ep['media_type'], 'video')
        self.assertTrue(d_ep['is_episode'])
        self.assertEqual(d_ep['episode_label'], 'S01E02')

        # Adult share -> 403
        r_adult = self.client.post('/api/share/create', headers=self.headers, json={
            'media_id': self.adult_id,
            'expires_in_hours': 6,
        })
        self.assertEqual(r_adult.status_code, 403)

        # Render Cine Share page
        r_page = self.client.get(f'/share/{tok}')
        self.assertEqual(r_page.status_code, 200)
        html = r_page.get_data(as_text=True)
        self.assertIn('Kraken Cine Share', html)
        self.assertIn('video.movie', html)

        # Playback endpoint returns Direct Play + rewritten safe subtitle URL
        fake_analysis = {
            'direct_play': True,
            'needs_audio_transcode': False,
            'duration': 10000.0,
            'audio_tracks': [{'index': 0, 'language': 'es', 'title': 'Español'}],
            'embedded_subtitles': [],
        }
        with patch('routes.hls.hls_transcoder.analyze_media', return_value=fake_analysis):
            r_pb = self.client.get(f'/share/{tok}/playback')
            self.assertEqual(r_pb.status_code, 200)
            pb = r_pb.get_json()
            self.assertTrue(pb['direct_play'])
            self.assertEqual(pb['url'], f'/share/{tok}/stream')
            self.assertEqual(pb['subtitle_tracks'][0]['url'], f'/share/{tok}/subtitle/0.vtt')

            # El enlace entrega el contenido, no solo la dirección
            r_st = self.client.get(pb['url'], headers={'Range': 'bytes=0-9'})
            self.assertEqual((r_st.status_code, r_st.mimetype, r_st.data), (206, 'video/mp4', b'FAKE_MP4_D'))

            # Safe VTT subtitle serving
            r_sub = self.client.get(f'/share/{tok}/subtitle/0.vtt')
            self.assertEqual(r_sub.status_code, 200)
            self.assertIn('text/vtt', r_sub.content_type)
            sub_txt = r_sub.get_data(as_text=True)
            self.assertIn('WEBVTT', sub_txt)
            self.assertIn('Hola desde Kraken Cine', sub_txt)
            self.assertNotIn(self.media_dir, sub_txt)

        # Expiration -> 410
        conn = db_mod.get_db()
        conn.execute("UPDATE shared_links SET expires_at = ? WHERE token = ?", (time.time() - 10, tok))
        conn.commit()
        conn.close()
        self.assertEqual(self.client.get(f'/share/{tok}').status_code, 410)
        self.assertEqual(self.client.get(f'/share/{tok}/playback').status_code, 410)
        self.assertEqual(self.client.get(f'/share/{tok}/subtitle/0.vtt').status_code, 410)

    def test_shared_song_is_playable(self):
        tok = self._share(self.audio_id)
        r = self.client.get(f'/share/{tok}/stream')
        self.assertEqual((r.status_code, r.mimetype), (200, 'audio/mpeg'))
        self.assertTrue(r.data.startswith(b'ID3FAKEAUDIO_'))
        r.close()

    def test_video_clip_is_built_once_and_respects_adult_lock(self):
        built = []

        def fake_build(source, target, duration):
            built.append(str(source))
            target.write_bytes(b'CLIP' * 600)
            return True

        with patch('routes.media._build_video_clip', side_effect=fake_build), \
                patch('routes.media._CLIP_MIN_FREE_BYTES', 0):
            url = f'/api/video/clip/{self.movie_id}'
            self.assertEqual(self.client.get(url, headers=self.headers).status_code, 202)
            for _ in range(50):
                r = self.client.get(url, headers=self.headers)
                if r.status_code == 200:
                    break
                time.sleep(0.02)
            self.assertEqual((r.status_code, r.mimetype), (200, 'video/mp4'))
            r.close()
            self.client.get(url, headers=self.headers).close()
            self.assertEqual(len(built), 1)

            remote = {'X-Forwarded-For': '8.8.8.8'}
            self.assertEqual(self.client.get(url, headers=remote).status_code, 401)
            conn = db_mod.get_db()
            conn.execute("INSERT INTO users (email, sid, username, avatar_url, is_superadmin, pin_hash, created_at, role) "
                         "VALUES ('ana@kraken.local', 'sid_ana', 'Ana', '/avatars/a.png', 0, ?, ?, 'user')", (hash_password('pass12345'), time.time()))
            conn.commit()
            conn.close()
            user = {'Authorization': f"Bearer {create_token('ana@kraken.local', 'Ana', False, role='user')}"}
            self.assertEqual(self.client.get(url, headers=user).status_code, 200)
            self.assertEqual(self.client.get(f'/api/video/clip/{self.adult_id}', headers=user).status_code, 403)
            self.assertEqual(self.client.get(f'/api/video/clip/{self.audio_id}', headers=self.headers).status_code, 404)
            self.assertEqual(len(built), 1)

    def test_audio_saver_stream_range_206(self):
        # Original quality -> 206 Partial Content
        r_orig = self.client.get(
            f'/api/audio/stream?path={self.audio_rel}&quality=original',
            headers={**self.headers, 'Range': 'bytes=0-127'},
        )
        self.assertEqual(r_orig.status_code, 206)
        self.assertEqual(r_orig.headers.get('Accept-Ranges'), 'bytes')
        self.assertTrue((r_orig.headers.get('Content-Range') or '').startswith('bytes 0-127/'))
        self.assertEqual(len(r_orig.data), 128)

        # Transcoded saver mode (mock FFmpeg to emit .m4a file) -> 206 Partial Content
        def _fake_ffmpeg(cmd, **_kwargs):
            out_path = cmd[-1]
            os.makedirs(os.path.dirname(out_path), exist_ok=True)
            with open(out_path, 'wb') as out:
                out.write(b'M4ASAVER_' * 200)
            class _Res:
                returncode = 0
                stderr = b''
            return _Res()

        with patch('subprocess.run', side_effect=_fake_ffmpeg):
            r_sav = self.client.get(
                f'/api/audio/stream?path={self.audio_rel}&quality=saver',
                headers={**self.headers, 'Range': 'bytes=0-99'},
            )
        self.assertEqual(r_sav.status_code, 206)
        self.assertEqual(r_sav.headers.get('Accept-Ranges'), 'bytes')
        self.assertTrue((r_sav.headers.get('Content-Range') or '').startswith('bytes 0-99/'))
        self.assertEqual(len(r_sav.data), 100)

    def test_share_prev_sid_cleanup_and_expired_shr_token_rejected(self):
        r_mov = self.client.post('/api/share/create', headers=self.headers, json={
            'media_id': self.movie_id,
            'expires_in_hours': 2,
        })
        self.assertEqual(r_mov.status_code, 200)
        tok = r_mov.get_json()['token']

        # Crear una sesión shr_ activa con un segmento
        old_sid = 'shr_prevtest1'
        sess_dir = os.path.join(self.hls_dir, old_sid)
        os.makedirs(sess_dir, exist_ok=True)
        with open(os.path.join(sess_dir, 'seg_00000.ts'), 'wb') as sf:
            sf.write(b'OLD_SEG')
        expired_tok = 'shr_expired_tok_123'
        with state.HLS_LOCK:
            state.HLS_SESSIONS[old_sid] = {
                'path': sess_dir,
                'process': None,
                'media_id': self.movie_id,
                'last_activity': time.time(),
            }
            state.STREAM_TOKENS[expired_tok] = {
                'media_id': self.movie_id,
                'expires': time.time() - 5,
                'max_expires': time.time() - 5,
                'sessions': [old_sid],
            }

        # Token shr_ expirado debe dar 403 aunque old_sid siga en HLS_SESSIONS
        r_exp_seg = self.client.get(f'/hls/{old_sid}/seg_00000.ts?token={expired_tok}')
        self.assertEqual(r_exp_seg.status_code, 403)

        # prev_sid debe limpiar la sesión shr_ previa del mismo video incluso con start > 0.5 y volver a Direct Play
        fake_analysis = {
            'direct_play': True,
            'needs_audio_transcode': False,
            'duration': 10000.0,
            'audio_tracks': [{'index': 0, 'language': 'es', 'title': 'Español'}],
            'embedded_subtitles': [],
        }
        with patch('routes.hls.hls_transcoder.analyze_media', return_value=fake_analysis):
            r_pb = self.client.get(f'/share/{tok}/playback?quality=original&audio_track=0&start=120&prev_sid={old_sid}')
        self.assertEqual(r_pb.status_code, 200)
        pb = r_pb.get_json()
        self.assertTrue(pb['direct_play'])
        self.assertEqual(pb['start_time'], 120.0)
        self.assertNotIn(old_sid, state.HLS_SESSIONS)
        self.assertFalse(os.path.isdir(sess_dir))

    def _share(self, media_id):
        r = self.client.post('/api/share/create', headers=self.headers, json={'media_id': media_id, 'expires_in_hours': 6})
        self.assertEqual(r.status_code, 200)
        return r.get_json()['token']

    def _fake_session(self, sid, media_id):
        path = os.path.join(self.hls_dir, sid)
        os.makedirs(path)
        with open(os.path.join(path, 'seg_00000.ts'), 'wb') as f:
            f.write(b'x')
        state.HLS_SESSIONS[sid] = {'process': None, 'path': path, 'media_id': media_id, 'last_activity': time.time()}
        return path

    def test_leaving_shared_page_deletes_only_its_conversion(self):
        tok = self._share(self.movie_id)
        mine = self._fake_session('shr_mia', self.movie_id)
        other = self._fake_session('shr_otra', self.ep_id)
        home = self._fake_session('sid_de_casa', self.movie_id)

        self.assertEqual(self.client.post('/share/no_existe/stop?sid=shr_mia').status_code, 404)
        self.assertTrue(os.path.isdir(mine))
        for sid in ('shr_otra', 'sid_de_casa', ''):
            self.assertFalse(self.client.post(f'/share/{tok}/stop?sid={sid}').get_json()['stopped'])
        self.assertTrue(os.path.isdir(other) and os.path.isdir(home))

        # El enlace puede expirar mientras se ve: al salir se borra igual.
        conn = db_mod.get_db()
        conn.execute("UPDATE shared_links SET expires_at = ? WHERE token = ?", (time.time() - 5, tok))
        conn.commit()
        conn.close()
        self.assertTrue(self.client.post(f'/share/{tok}/stop?sid=shr_mia').get_json()['stopped'])
        self.assertFalse(os.path.exists(mine))
        self.assertNotIn('shr_mia', state.HLS_SESSIONS)

    def test_low_disk_refuses_conversion_but_not_direct_play(self):
        from collections import namedtuple
        usage = namedtuple('usage', 'total used free')(100 * 1024**3, 98 * 1024**3, 2 * 1024**3)
        analysis = {'direct_play': False, 'needs_audio_transcode': False, 'duration': 3000.0, 'audio_tracks': [],
                    'embedded_subtitles': [], 'video_codec': 'hevc', 'audio_codec': 'aac'}
        tok = self._share(self.ep_id)
        with patch('services.hls_transcoder.shutil.disk_usage', return_value=usage), \
             patch('services.hls_transcoder.subprocess.Popen') as popen, \
             patch('routes.hls.hls_transcoder.analyze_media', return_value=analysis):
            r = self.client.get(f'/share/{tok}/playback')
            self.assertEqual(r.status_code, 507)
            self.assertTrue(r.get_json()['low_disk'])
            self.assertIn('poco espacio', r.get_json()['error'])
            popen.assert_not_called()
            self.assertEqual(os.listdir(self.hls_dir), [])
            self.assertEqual(state.HLS_SESSIONS, {})

            analysis.update(direct_play=True, video_codec='h264')
            r = self.client.get(f'/share/{self._share(self.movie_id)}/playback')
            self.assertEqual(r.status_code, 200)
            self.assertTrue(r.get_json()['direct_play'])


if __name__ == '__main__':
    unittest.main()
