"""Descargas con cortes de red (servidor local que falla a propósito) y retoques de los procesos de biblioteca."""
import collections
import http.server
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import config
import routes.api as api_mod
import services.database as db_mod
import services.library as library_mod
import state
from services import ytdlp_support
from tests.test_two_factor_and_maintenance import _Case

FFMPEG = shutil.which('ffmpeg')


def _probe(path, *args):
    return subprocess.run(['ffprobe', '-v', 'error', *args, '-of', 'csv=p=0', path], capture_output=True, text=True).stdout.strip()


@unittest.skipUnless(FFMPEG and shutil.which('ffprobe'), 'necesita ffmpeg')
class TestDownloads(_Case):
    @classmethod
    def setUpClass(cls):
        cls.www = tempfile.mkdtemp()
        src = ['-f', 'lavfi', '-i', 'testsrc=s=160x90:r=10:d=20', '-f', 'lavfi', '-i', 'sine=440:d=20', '-c:v', 'libx264',
               '-g', '20', '-pix_fmt', 'yuv420p', '-c:a', 'aac']
        run = lambda *a: subprocess.run([FFMPEG, '-loglevel', 'error', '-y', *a], check=True, cwd=cls.www)
        run(*src, '-f', 'hls', '-hls_time', '2', '-hls_list_size', '0', 'v.m3u8')
        run(*src, 'clip.mp4')
        cls.fails, cls.hits = {}, collections.Counter()

        class Handler(http.server.SimpleHTTPRequestHandler):
            def __init__(self, *a, **k):
                super().__init__(*a, directory=cls.www, **k)

            def log_message(self, *a):
                pass

            def do_GET(self):
                name = self.path.split('?')[0].lstrip('/')
                cls.hits[name] += 1
                if cls.hits[name] <= cls.fails.get(name, 0):
                    return self.send_error(503)
                return super().do_GET()

        cls.server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.base = f'http://127.0.0.1:{cls.server.server_port}/'

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        shutil.rmtree(cls.www, ignore_errors=True)

    def setUp(self):
        super().setUp()
        self.fails.clear()
        self.hits.clear()
        for target, value in (('_find_spotify_youtube_candidates', []), ('_fetch_official_square_cover_jpeg', (None, ''))):
            patch = mock.patch.object(api_mod, target, return_value=value)
            patch.start()
            self.addCleanup(patch.stop)
        patch = mock.patch.object(time, 'sleep', side_effect=lambda s, _r=time.sleep: _r(min(s, 0.02)))
        patch.start()
        self.addCleanup(patch.stop)

    def download(self, name, title, kind='best', wait=True):
        res = self.post('/descargar', self.admin, type=kind, items=[{'url': self.base + name, 'title': title}])
        self.assertEqual(res.status_code, 200, res.get_json())
        if wait:
            self.finish()

    def finish(self):
        deadline = time.time() + 60
        while state.progress_status['active'] and time.time() < deadline:
            threading.Event().wait(0.05)
        self.assertFalse(state.progress_status['active'])

    def path(self, name):
        return os.path.join(config.DOWNLOAD_FOLDER, name)

    def leftovers(self):
        return [n for n in os.listdir(config.DOWNLOAD_FOLDER) if n.startswith('.kraken_dl_')]

    def test_failing_pieces_are_retried_and_nothing_is_lost(self):
        self.fails.update({'v3.ts': 2, 'v7.ts': 2})
        self.download('v.m3u8', 'Con cortes')
        self.assertEqual(_probe(self.path('Con cortes.mp4'), '-count_frames', '-select_streams', 'v', '-show_entries', 'stream=nb_read_frames'), '200')

    def test_incomplete_video_is_an_error_not_a_file(self):
        self.fails['v3.ts'] = 10 ** 6
        self.download('v.m3u8', 'Roto')
        self.assertFalse(os.path.exists(self.path('Roto.mp4')))
        self.assertTrue(state.progress_status['failed'])
        self.assertIn('conexión', state.progress_status['details'])
        self.assertEqual(self.leftovers(), [])

    def test_percent_in_title(self):
        self.download('clip.mp4', '100%(ext)s Real 50%')
        self.assertTrue(os.path.isfile(self.path('100%(ext)s Real 50%.mp4')))

    def test_audio_from_a_video_file_has_no_picture(self):
        self.download('clip.mp4', 'Solo audio', kind='m4a_native')
        self.assertEqual(_probe(self.path('Solo audio.m4a'), '-show_entries', 'stream=codec_type'), 'audio')

    def test_cancelling_is_not_an_error(self):
        self.fails['v3.ts'] = 10 ** 6
        self.download('v.m3u8', 'Cancelado', wait=False)
        while self.hits['v3.ts'] < 2:
            threading.Event().wait(0.01)
        self.post('/stop', self.admin)
        self.finish()
        self.assertTrue(state.progress_status['cancelled'])
        self.assertEqual(state.progress_status['failed_indices'], [])

    def test_full_disk(self):
        with mock.patch.object(api_mod, 'DOWNLOAD_MIN_FREE_BYTES', 2 ** 62):
            self.download('clip.mp4', 'Sin sitio')
        self.assertIn('lleno', state.progress_status['details'])

    def test_not_while_engines_update(self):
        with mock.patch.dict(api_mod._YTDLP_UPDATE_STATUS, running=True):
            self.assertEqual(self.post('/descargar', self.admin, items=[]).status_code, 409)
        with mock.patch.dict(state.progress_status, active=True):
            self.assertEqual(self.post('/update_ytdlp', self.admin).status_code, 409)


class TestEngines(unittest.TestCase):
    def test_messages(self):
        for raw, expected in (('ERROR: Sign in to confirm you’re not a bot', 'limitando'), ('HTTP Error 429: Too Many Requests', 'pausa'),
                              ('Private video. Sign in', 'privado'), ('[Errno 8] nodename nor servname provided', 'Sin conexión')):
            self.assertIn(expected, api_mod._clean_ytdlp_error(raw))
        self.assertEqual(api_mod._clean_ytdlp_error('ERROR: algo raro'), 'algo raro')

    def test_outdated_engines_are_noticed(self):
        with mock.patch.dict(state.progress_status, engines_outdated=False):
            log = ytdlp_support.DownloadLogger()
            log.warning('otro aviso')
            self.assertFalse(state.progress_status['engines_outdated'])
            log.warning('n challenge solving failed: Some formats may be missing')
            self.assertTrue(state.progress_status['engines_outdated'])

    def test_bad_update_goes_back(self):
        root = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, root, True)
        target = os.path.join(root, 'py')
        os.makedirs(target)
        open(os.path.join(target, 'bueno'), 'w').close()

        def broken(_pkg, folder):
            os.remove(os.path.join(folder, 'bueno'))
            open(os.path.join(folder, 'malo'), 'w').close()

        with mock.patch.object(api_mod, '_update_wheel_from_pypi', side_effect=broken), \
                mock.patch.object(api_mod, '_reload_ytdlp_modules', side_effect=[ImportError('roto'), None]):
            with self.assertRaisesRegex(RuntimeError, 'versión anterior'):
                api_mod._update_engines_safely(['yt-dlp'], target)
        self.assertEqual(os.listdir(root), ['py'])
        self.assertEqual(os.listdir(target), ['bueno'])


class TestLibraryJobs(_Case):
    def query(self, sql, *args):
        conn = db_mod.get_db()
        try:
            rows = conn.execute(sql, args).fetchall()
            conn.commit()
            return rows
        finally:
            conn.close()

    def test_video_tagger_hides_adult_titles_at_once(self):
        self.query("INSERT INTO media (rel_path, filename, title, media_type, folder_type, folder, full_folder) VALUES ('Video/x.mkv', 'x.mkv', 'x', 'video', 'movie', 'Video', 'Video')")
        found = {'id': 9, 'title': 'X', 'content_rating': '18+', 'genres': []}
        with mock.patch('services.video_tagger.auto_tag_video', side_effect=lambda p, *_: found if p == 'Video/x.mkv' else None), \
                mock.patch('services.video_tagger.get_movie_details', return_value=None), mock.patch('services.video_tagger.get_tv_details', return_value=None):
            self.assertNotIn('error', api_mod._video_tag_job())
        self.assertEqual(self.query("SELECT is_adult FROM media WHERE rel_path = 'Video/x.mkv'")[0][0], 1)

    def genre_run(self, reachable=True):
        path = os.path.join(config.DOWNLOAD_FOLDER, 'g.mp3')
        with open(path, 'wb') as f:
            f.write(b'x' * 100)
        os.utime(path, (1_600_000_000, 1_600_000_000))
        self.query("INSERT INTO media (rel_path, filename, title, artist, genre, media_type, date_added, folder, full_folder) VALUES ('g.mp3', 'g.mp3', 'g', 'Grupo Raro', '', 'audio', 1600000000, '', '')")

        def write(p, _g):
            with open(p, 'ab') as f:
                f.write(b'y')
            return True, ''

        api_mod._reset_genre_status('missing_and_junk', False)
        with mock.patch('services.genre_engine.resolve_remote_genre', return_value=('Rock', 'iTunes') if reachable else ('Otros', 'Local')), \
                mock.patch.object(api_mod, '_genre_sources_reachable', return_value=reachable), \
                mock.patch('services.metadata.write_genre_to_file', side_effect=write):
            api_mod._run_genre_tag_worker('missing_and_junk', True, False)
        return path, self.query("SELECT genre, size_bytes, date_added FROM media WHERE rel_path = 'g.mp3'")[0]

    def test_genres_keep_the_date(self):
        path, row = self.genre_run()
        self.assertEqual(tuple(row), ('Rock', 101, 1600000000))
        self.assertEqual(os.stat(path).st_mtime, 1600000000)

    def test_hand_edited_genres_are_kept(self):
        self.query("INSERT INTO media (rel_path, filename, title, artist, genre, media_type, folder, full_folder, metadata_locked) VALUES ('m.mp3', 'm.mp3', 'm', 'Grupo Raro', 'Rock Alternativo', 'audio', '', '', 1)")
        with mock.patch.object(api_mod, '_genre_sources_reachable', return_value=True), \
                mock.patch('services.genre_engine.resolve_remote_genre', return_value=('Jazz', 'iTunes')):
            for mode in ('missing_and_junk', 'normalize_only', 'full_audit'):
                api_mod._reset_genre_status(mode, False)
                api_mod._run_genre_tag_worker(mode, False, False)
                self.assertNotIn('Error', state.GENRE_TAG_STATUS['message'])
        self.assertEqual(self.query("SELECT genre FROM media WHERE rel_path = 'm.mp3'")[0][0], 'Rock Alternativo')

    def test_genres_without_internet_change_nothing(self):
        _, row = self.genre_run(reachable=False)
        self.assertEqual(row[0], '')
        self.assertIn('sin conexión', state.GENRE_TAG_STATUS['message'])
        self.assertEqual(self.query("SELECT COUNT(*) FROM artist_genre_cache WHERE artist_name = 'Grupo Raro'")[0][0], 0)

    def test_sync_explains_a_missing_disk(self):
        with mock.patch.object(config, 'is_unmounted_external_root', return_value=True):
            ok, message = api_mod._run_maintenance_task('sync', False)
        self.assertFalse(ok)
        self.assertIn('disco', message)

    def test_sync_alone_also_completes_details(self):
        for enrich in (True, False):
            with mock.patch.object(api_mod, 'escanear_archivos_fisicos'), mock.patch.object(api_mod, 'generar_biblioteca_viva'), \
                    mock.patch('services.video_tagger.enrich_extended_tmdb_metadata_async') as extra:
                api_mod._run_maintenance_task('sync', False, enrich=enrich)
                time.sleep(0.05)
            self.assertEqual(extra.called, enrich)


if __name__ == '__main__':
    unittest.main()
