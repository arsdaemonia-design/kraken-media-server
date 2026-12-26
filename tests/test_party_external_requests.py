import os
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import app as app_mod
import config
import routes.api as api_mod
import services.database as db_mod
import services.party_mode as pm_mod


class TestPartyExternalRequests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmpdir = self._tmp.name
        self._saved = {
            'DB_PATH': db_mod.DB_PATH,
            'PARTY_REQUESTS_FILE': pm_mod.PARTY_REQUESTS_FILE,
            'PARTY_CACHE_DIR': pm_mod.PARTY_CACHE_DIR,
            'BIB_CACHE_BY_OWNER': dict(api_mod.BIB_CACHE_BY_OWNER),
            'active': pm_mod.party_manager.active,
            'queue': list(pm_mod.party_manager.queue),
            'external': list(pm_mod.party_manager.external_requests),
        }
        db_mod.DB_PATH = os.path.join(self.tmpdir, 'kraken_test.db')
        pm_mod.PARTY_REQUESTS_FILE = os.path.join(self.tmpdir, 'party_requests.json')
        pm_mod.PARTY_CACHE_DIR = os.path.join(self.tmpdir, 'party_cache')
        api_mod.BIB_CACHE_BY_OWNER.clear()
        db_mod.init_db()
        pm_mod.party_manager.queue = []
        pm_mod.party_manager.guests = {}
        pm_mod.party_manager.external_requests = []
        pm_mod.party_manager.toggle(enable=True, host_sid='host_1', host_name='Mac')
        self.client = app_mod.app.test_client()

    def tearDown(self):
        pm_mod.party_manager.toggle(enable=False)
        pm_mod.party_manager.queue = self._saved['queue']
        pm_mod.party_manager.external_requests = self._saved['external']
        pm_mod.party_manager.active = self._saved['active']
        db_mod.DB_PATH = self._saved['DB_PATH']
        pm_mod.PARTY_REQUESTS_FILE = self._saved['PARTY_REQUESTS_FILE']
        pm_mod.PARTY_CACHE_DIR = self._saved['PARTY_CACHE_DIR']
        api_mod.BIB_CACHE_BY_OWNER.clear()
        api_mod.BIB_CACHE_BY_OWNER.update(self._saved['BIB_CACHE_BY_OWNER'])
        self._tmp.cleanup()

    def test_manager_records_dedupes_and_cleans_cache_on_disable(self):
        os.makedirs(pm_mod.PARTY_CACHE_DIR, exist_ok=True)
        dummy_cache = os.path.join(pm_mod.PARTY_CACHE_DIR, 'dQw4w9WgXcQ.m4a')
        with open(dummy_cache, 'wb') as f:
            f.write(b'fake-m4a')

        r1 = pm_mod.party_manager.record_external_request({
            'title': 'Song One',
            'artist': 'Artist A',
            'yt_id': 'dQw4w9WgXcQ',
            'source': 'youtube',
            'guest_name': 'Ana',
        })
        r2 = pm_mod.party_manager.record_external_request({
            'title': 'Song One',
            'artist': 'Artist A',
            'yt_id': 'dQw4w9WgXcQ',
            'source': 'youtube',
            'guest_name': 'Luis',
        })
        self.assertEqual(r1['id'], r2['id'])
        self.assertEqual(r2['request_count'], 2)

        pm_mod.party_manager.toggle(enable=False)
        self.assertFalse(os.path.exists(pm_mod.PARTY_CACHE_DIR))
        self.assertEqual(len(pm_mod.party_manager.get_external_requests()), 1)

        pm_mod.party_manager.dismiss_external_request(req_id=r1['id'])
        self.assertEqual(len(pm_mod.party_manager.get_external_requests()), 0)

    def test_party_search_hides_adult_and_hidden_tracks(self):
        conn = db_mod.get_db()
        c = conn.cursor()
        c.execute(
            "INSERT INTO media (rel_path, filename, folder, full_folder, media_type, title, artist, is_hidden, is_adult) VALUES (?, ?, ?, ?, 'audio', ?, ?, ?, ?)",
            ('Musica/public.mp3', 'public.mp3', 'Musica', 'Musica', 'Cancion Visible', 'Banda A', 0, 0),
        )
        c.execute(
            "INSERT INTO media (rel_path, filename, folder, full_folder, media_type, title, artist, is_hidden, is_adult) VALUES (?, ?, ?, ?, 'audio', ?, ?, ?, ?)",
            ('Musica/hidden.mp3', 'hidden.mp3', 'Musica', 'Musica', 'Cancion Oculta', 'Banda A', 1, 0),
        )
        c.execute(
            "INSERT INTO media (rel_path, filename, folder, full_folder, media_type, title, artist, is_hidden, is_adult) VALUES (?, ?, ?, ?, 'audio', ?, ?, ?, ?)",
            ('Musica/adult.mp3', 'adult.mp3', 'Musica', 'Musica', 'Cancion Adulta', 'Banda A', 0, 1),
        )
        conn.commit()
        conn.close()

        res = self.client.get('/api/party/search?q=Cancion')
        data = res.get_json()
        self.assertTrue(data['ok'])
        titles = [it['title'] for it in data['items']]
        self.assertIn('Cancion Visible', titles)
        self.assertNotIn('Cancion Oculta', titles)
        self.assertNotIn('Cancion Adulta', titles)

    def test_add_external_validates_id_and_duration_and_records_history(self):
        bad_id = self.client.post('/api/party/add-external', json={'yt_id': '../bad', 'title': 'Evil'})
        self.assertEqual(bad_id.status_code, 400)

        too_long = self.client.post('/api/party/add-external', json={
            'yt_id': 'dQw4w9WgXcQ',
            'title': 'Mix 8 Horas',
            'duration_sec': 3600,
        })
        self.assertEqual(too_long.status_code, 400)

        os.makedirs(pm_mod.PARTY_CACHE_DIR, exist_ok=True)
        with open(os.path.join(pm_mod.PARTY_CACHE_DIR, 'dQw4w9WgXcQ.m4a'), 'wb') as f:
            f.write(b'cached-audio-data')

        with patch.object(api_mod, '_notify_party_host_sync'):
            ok_res = self.client.post('/api/party/add-external', json={
                'yt_id': 'dQw4w9WgXcQ',
                'title': 'Never Gonna Give You Up',
                'artist': 'Rick Astley',
                'duration_sec': 213,
                'source': 'youtube',
                'guest_name': 'Carlos',
            })
        self.assertEqual(ok_res.status_code, 200)
        payload = ok_res.get_json()
        self.assertTrue(payload['ok'])
        self.assertEqual(payload['item']['status'], 'ready')
        self.assertEqual(payload['item']['stream_url'], '/api/party/cache-stream/dQw4w9WgXcQ')

        with patch.object(api_mod, '_require_authenticated_or_local', return_value=(True, None)):
            hist = self.client.get('/api/party/external-requests').get_json()
            self.assertTrue(hist['ok'])
            self.assertEqual(len(hist['items']), 1)
            self.assertEqual(hist['items'][0]['guest_name'], 'Carlos')

            clear_res = self.client.post('/api/party/external-requests/dismiss', json={'clear_all': True}).get_json()
            self.assertTrue(clear_res['ok'])
            self.assertEqual(clear_res['count'], 0)

    def test_fiesta_uses_local_assets_without_external_cdn(self):
        res = self.client.get('/fiesta')
        self.assertEqual(res.status_code, 200)
        html = res.get_data(as_text=True)
        self.assertIn('/assets/tailwind.min.js', html)
        self.assertIn('/assets/fontawesome.min.css', html)
        self.assertIn('.hidden { display: none !important; }', html)
        self.assertNotIn('cdn.tailwindcss.com', html)
        self.assertNotIn('cdnjs.cloudflare.com', html)
        self.assertNotIn('/static/favicon.png', html)

        for asset_path in (
            '/assets/tailwind.min.js',
            '/assets/fontawesome.min.css',
            '/assets/kraken-512.png',
        ):
            asset_res = self.client.get(asset_path)
            self.assertEqual(asset_res.status_code, 200, asset_path)
            asset_res.close()

    def test_cache_stream_headers_range_and_preparing_stream_url(self):
        os.makedirs(pm_mod.PARTY_CACHE_DIR, exist_ok=True)
        raw_bytes = b'0123456789abcdef'
        with open(os.path.join(pm_mod.PARTY_CACHE_DIR, 'dQw4w9WgXcQ.m4a'), 'wb') as f:
            f.write(raw_bytes)

        r200 = self.client.get('/api/party/cache-stream/dQw4w9WgXcQ')
        self.assertEqual(r200.status_code, 200)
        self.assertEqual(r200.mimetype, 'audio/mp4')
        self.assertEqual(r200.headers.get('Accept-Ranges'), 'bytes')
        self.assertEqual(r200.headers.get('Access-Control-Allow-Origin'), '*')
        self.assertEqual(r200.data, raw_bytes)
        r200.close()

        r206 = self.client.get('/api/party/cache-stream/dQw4w9WgXcQ', headers={'Range': 'bytes=0-4'})
        self.assertEqual(r206.status_code, 206)
        self.assertEqual(r206.mimetype, 'audio/mp4')
        self.assertEqual(r206.headers.get('Content-Range'), f'bytes 0-4/{len(raw_bytes)}')
        self.assertEqual(r206.headers.get('Access-Control-Allow-Origin'), '*')
        self.assertEqual(r206.data, b'01234')
        r206.close()

        with patch.object(api_mod, '_prepare_party_external_audio'), patch.object(api_mod, '_notify_party_host_sync'):
            prep_res = self.client.post('/api/party/add-external', json={
                'yt_id': 'abcdefghijk',
                'title': 'En Preparacion',
                'artist': 'Artista',
                'duration_sec': 180,
                'source': 'youtube',
                'guest_name': 'Luis',
            })
        self.assertEqual(prep_res.status_code, 200)
        prep_data = prep_res.get_json()
        self.assertTrue(prep_data['ok'])
        self.assertEqual(prep_data['item']['status'], 'preparing')
        self.assertEqual(prep_data['item']['stream_url'], '/api/party/cache-stream/abcdefghijk')


if __name__ == '__main__':
    unittest.main()
