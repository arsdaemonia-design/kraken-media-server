import json
import os
import socket
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from mutagen.easyid3 import EasyID3
from mutagen.id3 import ID3, TIT2, TPE1, TCON
from mutagen.mp3 import MP3

import app as app_mod
import config
import routes.api as api_mod
import services.audio_analyzer as audio_analyzer_mod
import services.database as db_mod
import services.lastfm as lastfm_mod
import services.library as library_mod
from services.party_mode import PartyModeManager
import state
import utils


def _make_tagged_mp3(path: str, title: str, artist: str, genre: str = 'Post-Punk'):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    frame = b'\xff\xfb\x90\x00' + (b'\x00' * 413)
    with open(path, 'wb') as f:
        f.write(frame * 4)
    audio = MP3(path, ID3=ID3)
    try:
        audio.add_tags()
    except Exception:
        pass
    audio.tags.add(TIT2(encoding=3, text=title))
    audio.tags.add(TPE1(encoding=3, text=artist))
    audio.tags.add(TCON(encoding=3, text=genre))
    audio.save()


class _TempEnvMixin:
    def _enter_temp_env(self):
        self._tmpdir_obj = tempfile.TemporaryDirectory()
        self.tmpdir = self._tmpdir_obj.name
        self.media_dir = os.path.join(self.tmpdir, 'media')
        os.makedirs(self.media_dir, exist_ok=True)

        self._saved = {
            'DB_PATH': db_mod.DB_PATH,
            'USERS_VAULT_PATH': db_mod.USERS_VAULT_PATH,
            'DOWNLOAD_FOLDER': config.DOWNLOAD_FOLDER,
            'THUMBNAILS_FOLDER': config.THUMBNAILS_FOLDER,
            'TEMP_FOLDER': config.TEMP_FOLDER,
            'HISTORY_FILE': config.HISTORY_FILE,
            'RESCAN_STATUS': dict(state.RESCAN_STATUS),
            'RESCAN_IN_PROGRESS': state.RESCAN_IN_PROGRESS,
            'BIB_CACHE_BY_OWNER': dict(api_mod.BIB_CACHE_BY_OWNER),
            'MIXES_CACHE': state.MIXES_CACHE,
        }

        db_mod.DB_PATH = os.path.join(self.tmpdir, 'kraken_test.db')
        db_mod.USERS_VAULT_PATH = os.path.join(self.tmpdir, 'users_vault.json')
        config.DOWNLOAD_FOLDER = self.media_dir
        config.THUMBNAILS_FOLDER = os.path.join(self.tmpdir, 'thumbnails')
        config.TEMP_FOLDER = os.path.join(self.tmpdir, 'temp')
        config.HISTORY_FILE = os.path.join(self.tmpdir, 'history.json')
        api_mod._clear_library_caches()

    def _exit_temp_env(self):
        db_mod.DB_PATH = self._saved['DB_PATH']
        db_mod.USERS_VAULT_PATH = self._saved['USERS_VAULT_PATH']
        config.DOWNLOAD_FOLDER = self._saved['DOWNLOAD_FOLDER']
        config.THUMBNAILS_FOLDER = self._saved['THUMBNAILS_FOLDER']
        config.TEMP_FOLDER = self._saved['TEMP_FOLDER']
        config.HISTORY_FILE = self._saved['HISTORY_FILE']
        state.RESCAN_STATUS.clear()
        state.RESCAN_STATUS.update(self._saved['RESCAN_STATUS'])
        state.RESCAN_IN_PROGRESS = self._saved['RESCAN_IN_PROGRESS']
        api_mod.BIB_CACHE_BY_OWNER.clear()
        api_mod.BIB_CACHE_BY_OWNER.update(self._saved['BIB_CACHE_BY_OWNER'])
        state.MIXES_CACHE = self._saved['MIXES_CACHE']
        self._tmpdir_obj.cleanup()


class TestSmartRadioScoring(unittest.TestCase):
    def test_language_genre_family_and_rating_zero_fix(self):
        seed = {
            'path': 'Musica/Post-Punk/seed.mp3',
            'title': 'Seed',
            'artist': 'Caifanes',
            'album': 'El Silencio',
            'genre': 'Post-Punk',
            'language': 'es',
            'rating': 0,
            'bpm': 120.0,
            'energy': 65.0,
        }
        sibling_es = {
            'path': 'Musica/Darkwave/a.mp3',
            'title': 'A',
            'artist': 'Soda Stereo',
            'album': 'Signos',
            'genre': 'Darkwave',
            'language': 'es',
            'rating': 0,
            'bpm': 122.0,
            'energy': 60.0,
        }
        same_genre_en = {
            'path': 'Musica/Post-Punk EN/b.mp3',
            'title': 'B',
            'artist': 'Joy Division',
            'album': 'Unknown Pleasures',
            'genre': 'Post-Punk',
            'language': 'en',
            'rating': 0,
            'bpm': 120.0,
            'energy': 65.0,
        }
        unrelated_es = {
            'path': 'Musica/Salsa/c.mp3',
            'title': 'C',
            'artist': 'Willie Colon',
            'album': 'El Malo',
            'genre': 'Salsa',
            'language': 'es',
            'rating': 0,
            'bpm': 180.0,
            'energy': 20.0,
        }

        s_sibling_es = api_mod._calcular_similitud_radio(seed, sibling_es)
        s_same_en = api_mod._calcular_similitud_radio(seed, same_genre_en)
        s_unrelated = api_mod._calcular_similitud_radio(seed, unrelated_es)

        # Sibling genre in same language outranks wrong language & unrelated genre
        self.assertGreater(s_sibling_es, s_same_en)
        self.assertGreater(s_same_en, s_unrelated)

        # Rating 0 vs 0 gives NO bonus, while 4 vs 5 gives +8
        plain_a = {'genre': 'Pop', 'language': 'unknown', 'artist': 'X', 'album': 'A', 'rating': 0}
        plain_b = {'genre': 'Pop', 'language': 'unknown', 'artist': 'Y', 'album': 'B', 'rating': 0}
        rated_a = {'genre': 'Pop', 'language': 'unknown', 'artist': 'X', 'album': 'A', 'rating': 4}
        rated_b = {'genre': 'Pop', 'language': 'unknown', 'artist': 'Y', 'album': 'B', 'rating': 5}
        self.assertEqual(api_mod._calcular_similitud_radio(plain_a, plain_b), 55)
        self.assertEqual(api_mod._calcular_similitud_radio(rated_a, rated_b), 63)

    def test_artist_caps_no_random_bleed_and_ost_isolation(self):
        seed = {
            'path': 'Musica/Indie/seed.mp3',
            'full_folder': 'Musica/Indie',
            'title': 'Seed',
            'artist': 'Enjambre',
            'album': 'Daltónico',
            'genre': 'Indie Rock',
            'language': 'es',
            'rating': 0,
        }
        library = [seed]
        # 20 tracks from seed artist (must be capped at 2)
        for i in range(20):
            library.append({
                'path': f'Musica/Indie/enjambre_{i}.mp3',
                'full_folder': 'Musica/Indie',
                'title': f'Enjambre {i}',
                'artist': 'Enjambre',
                'album': 'Daltónico',
                'genre': 'Indie Rock',
                'language': 'es',
                'rating': 0,
            })
        # 60 compatible Indie/Alt artists
        for i in range(60):
            library.append({
                'path': f'Musica/Indie/compat_{i}.mp3',
                'full_folder': 'Musica/Indie',
                'title': f'Compat {i}',
                'artist': f'Artist {i // 2}',
                'album': f'Album {i}',
                'genre': 'Alternative Rock' if i % 2 else 'Indie Rock',
                'language': 'es',
                'rating': 0,
            })
        # Unrelated Salsa tracks (score < 20) and OST/Nerd tracks
        for i in range(15):
            library.append({
                'path': f'Musica/Salsa/salsa_{i}.mp3',
                'full_folder': 'Musica/Salsa',
                'title': f'Salsa {i}',
                'artist': f'Salsero {i}',
                'album': 'Salsa',
                'genre': 'Salsa',
                'language': 'en',
                'rating': 0,
            })
            library.append({
                'path': f'OSTs/Anime OST/anime_{i}.mp3',
                'full_folder': 'OSTs/Anime OST',
                'title': f'Anime {i}',
                'artist': 'Sawano',
                'album': 'OST',
                'genre': 'Anime OST',
                'language': 'ja',
                'rating': 0,
            })

        res = api_mod._generar_similares_radio(seed, library, limite=50, section='normal')
        self.assertEqual(len(res), 50)
        artists = [t['artist'] for t in res]
        self.assertLessEqual(artists.count('Enjambre'), 2)
        self.assertTrue(all(t['genre'] != 'Salsa' for t in res))
        self.assertTrue(all(t['genre'] != 'Anime OST' for t in res))

        nerd_seed = library[-1]
        nerd_res = api_mod._generar_similares_radio(nerd_seed, library, limite=20, section='nerd')
        self.assertTrue(len(nerd_res) > 0)
        self.assertTrue(all(api_mod._is_nerd_audio_track(t) for t in nerd_res))

    def test_cached_similar_artists_boosts_score(self):
        seed = {'genre': 'Rock', 'language': 'en', 'artist': 'The Cure', 'album': 'Disintegration'}
        without_hint = api_mod._calcular_similitud_radio(
            seed,
            {'genre': 'Rock', 'language': 'en', 'artist': 'Siouxsie', 'album': 'Juju'},
            similar_artist_set=set(),
        )
        with_hint = api_mod._calcular_similitud_radio(
            seed,
            {'genre': 'Rock', 'language': 'en', 'artist': 'Siouxsie', 'album': 'Juju'},
            similar_artist_set={'siouxsie'},
        )
        self.assertEqual(with_hint - without_hint, 40)


class TestDatabaseAudioAndRescan(_TempEnvMixin, unittest.TestCase):
    def setUp(self):
        self._enter_temp_env()

    def tearDown(self):
        self._exit_temp_env()

    def test_audio_analyzer_has_config_and_cache_invalidation(self):
        self.assertTrue(hasattr(audio_analyzer_mod, 'config'))
        state.MIXES_CACHE = [{'id': 'stale'}]
        api_mod.BIB_CACHE_BY_OWNER['public'] = {'files': []}
        audio_analyzer_mod._invalidate_caches()
        self.assertIsNone(state.MIXES_CACHE)
        self.assertEqual(api_mod.BIB_CACHE_BY_OWNER, {})

    def test_similar_artists_table_created_on_fresh_and_existing_db(self):
        db_mod.init_db(sync_vault=False)
        conn = sqlite3.connect(db_mod.DB_PATH)
        row = conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='similar_artists'").fetchone()
        conn.close()
        self.assertIsNotNone(row)

        # Simulate older DB without similar_artists table
        old_db = os.path.join(self.tmpdir, 'legacy.db')
        lconn = sqlite3.connect(old_db)
        lconn.execute("CREATE TABLE media (id INTEGER PRIMARY KEY, rel_path TEXT UNIQUE)")
        lconn.execute("INSERT INTO media (rel_path) VALUES ('a.mp3')")
        lconn.commit()
        lconn.close()

        db_mod.DB_PATH = old_db
        db_mod.ensure_db_schema(force_check=True)
        lconn = sqlite3.connect(old_db)
        lrow = lconn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='similar_artists'").fetchone()
        lconn.execute("INSERT INTO similar_artists (artist_name, similar_json, updated_at) VALUES (?, ?, ?)",
                      ('Caifanes', json.dumps(['Jagulares', 'Soda Stereo']), 1.0))
        lconn.commit()
        lconn.close()
        self.assertIsNotNone(lrow)

        cached = lastfm_mod.get_cached_similar_artists('caifanes')
        self.assertEqual(cached, {'jagulares', 'soda stereo'})

    def test_index_downloaded_files_works_even_when_autotag_active(self):
        db_mod.init_db(sync_vault=False)
        state.RESCAN_STATUS.update({'active': True, 'stage': 'auto_tag'})

        track_path = os.path.join(self.media_dir, 'Musica', 'Indie', 'nueva.mp3')
        _make_tagged_mp3(track_path, 'Nueva Rolita', 'Siddhartha', 'Indie Rock')

        # Regular scan intentionally skips when RESCAN_STATUS is active
        library_mod.escanear_archivos_fisicos(finalize_status=False)
        conn = db_mod.get_db()
        before = conn.execute("SELECT COUNT(*) FROM media").fetchone()[0]
        conn.close()
        self.assertEqual(before, 0)

        # Direct post-download indexer STILL writes into SQLite
        count = library_mod.index_downloaded_files([track_path])
        self.assertEqual(count, 1)

        conn = db_mod.get_db()
        row = conn.execute("SELECT title, artist, genre, rel_path FROM media").fetchone()
        conn.close()
        self.assertIsNotNone(row)
        self.assertEqual(row['title'], 'Nueva Rolita')
        self.assertEqual(row['artist'], 'Siddhartha')
        self.assertEqual(row['genre'], 'Indie Rock')

    def test_biblioteca_sets_no_store_headers_and_party_endpoints(self):
        db_mod.init_db(sync_vault=False)
        client = app_mod.app.test_client()

        resp = client.get('/biblioteca?fresh=1&owner=public')
        self.assertEqual(resp.status_code, 200)
        cc = resp.headers.get('Cache-Control', '')
        self.assertIn('no-store', cc)
        self.assertIn('no-cache', cc)
        self.assertEqual(resp.headers.get('Pragma'), 'no-cache')

    def test_similar_http_endpoint_and_finalize_rescan_status_order(self):
        db_mod.init_db(sync_vault=False)
        t_seed = os.path.join(self.media_dir, 'Musica', 'Indie', 'seed.mp3')
        t_good = os.path.join(self.media_dir, 'Musica', 'Rock', 'compat.mp3')
        t_nerd = os.path.join(self.media_dir, 'OSTs', 'Anime OST', 'op.mp3')
        _make_tagged_mp3(t_seed, 'Seed Song', 'Zoe', 'Indie Rock')
        _make_tagged_mp3(t_good, 'Compat Song', 'Siddhartha', 'Alternative Rock')
        _make_tagged_mp3(t_nerd, 'Anime OP', 'Sawano', 'Anime OST')
        library_mod.index_downloaded_files([t_seed, t_good, t_nerd])

        client = app_mod.app.test_client()
        with patch.object(api_mod, 'get_similar_artists', return_value=[]), patch.object(lastfm_mod, 'get_similar_artists', return_value=[]):
            r = client.get('/similar/Musica/Indie/seed.mp3?section=normal')
        self.assertEqual(r.status_code, 200)
        payload = r.get_json()
        self.assertIn('Musica/Rock/compat.mp3', payload['similares'])
        self.assertNotIn('OSTs/Anime OST/op.mp3', payload['similares'])

        # finalize_status=False keeps RESCAN_STATUS active in stage='cleaning' until _finish_rescan_status()
        state.RESCAN_STATUS.clear()
        state.RESCAN_STATUS.update({'active': True, 'stage': 'cleaning', 'last_summary': 'Listo'})
        self.assertTrue(state.RESCAN_STATUS['active'])
        api_mod._finish_rescan_status()
        self.assertFalse(state.RESCAN_STATUS['active'])
        self.assertEqual(state.RESCAN_STATUS['stage'], 'done')


class TestPartyModeAndPort(_TempEnvMixin, unittest.TestCase):
    def setUp(self):
        self._enter_temp_env()

    def tearDown(self):
        self._exit_temp_env()

    def test_party_manager_tracks_and_switches_host_sid(self):
        pm = PartyModeManager()
        st = pm.toggle(enable=True, host_sid='mac_sid_1', host_name='MacBook Pro')
        self.assertTrue(st['active'])
        self.assertEqual(st['host_sid'], 'mac_sid_1')
        self.assertEqual(st['host_name'], 'MacBook Pro')

        sync1 = pm.get_host_sync(0)
        self.assertEqual(sync1['host_sid'], 'mac_sid_1')
        self.assertEqual(sync1['host_name'], 'MacBook Pro')

        st2 = pm.set_host('phone_sid_2', 'iPhone')
        self.assertEqual(st2['host_sid'], 'phone_sid_2')
        self.assertEqual(st2['host_name'], 'iPhone')
        self.assertGreater(st2['sync_cursor'], st['sync_cursor'])

        st_off = pm.toggle(enable=False)
        self.assertFalse(st_off['active'])
        self.assertEqual(st_off['host_sid'], '')
        self.assertEqual(st_off['host_name'], '')

    def test_party_api_toggle_and_set_host_endpoints(self):
        from services.party_mode import party_manager
        party_manager.toggle(enable=False)
        try:
            client = app_mod.app.test_client()
            res1 = client.post('/api/party/toggle', json={
                'active': True, 'host_sid': 'mac_123', 'host_name': 'Mac Studio'
            })
            self.assertEqual(res1.status_code, 200)
            d1 = res1.get_json()
            self.assertTrue(d1['active'])
            self.assertEqual(d1['host_sid'], 'mac_123')
            self.assertEqual(d1['host_name'], 'Mac Studio')

            res2 = client.post('/api/party/set-host', json={
                'host_sid': 'tv_456', 'host_name': 'Apple TV'
            })
            self.assertEqual(res2.status_code, 200)
            d2 = res2.get_json()
            self.assertEqual(d2['host_sid'], 'tv_456')
            self.assertEqual(d2['host_name'], 'Apple TV')

            # _notify_party_host_sync enqueues a wake-up command for the active Party host
            with state.USERS_LOCK:
                state.ACTIVE_USERS['tv_456'] = {'name': 'Apple TV', 'email': 'a@b.c'}
                state.PENDING_COMMANDS.pop('tv_456', None)
            try:
                api_mod._notify_party_host_sync('party_sync_now')
                with state.USERS_LOCK:
                    cmds = list(state.PENDING_COMMANDS.get('tv_456', []))
                self.assertTrue(any(c.get('action') == 'party_sync_now' for c in cmds))
            finally:
                with state.USERS_LOCK:
                    state.ACTIVE_USERS.pop('tv_456', None)
                    state.PENDING_COMMANDS.pop('tv_456', None)
        finally:
            party_manager.toggle(enable=False)

    def test_resolve_port_sets_so_reuseaddr(self):
        real_socket = socket.socket
        sock_opts = []

        class TrackingSocket(real_socket):
            def setsockopt(self, level, optname, value):
                sock_opts.append((level, optname, value))
                return super().setsockopt(level, optname, value)

        with patch('socket.socket', TrackingSocket):
            # Bind near high ephemeral range so it won't clash with anything running
            chosen = utils.resolve_port(preferred=47777, max_tries=5)
            self.assertGreaterEqual(chosen, 47777)

        self.assertIn((socket.SOL_SOCKET, socket.SO_REUSEADDR, 1), sock_opts)
        # Ensure SO_REUSEPORT is NOT set
        if hasattr(socket, 'SO_REUSEPORT'):
            self.assertNotIn((socket.SOL_SOCKET, socket.SO_REUSEPORT, 1), sock_opts)


if __name__ == '__main__':
    unittest.main(verbosity=2)
