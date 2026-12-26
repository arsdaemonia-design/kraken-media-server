"""Colecciones por país, director, saga, tema y época para las TVs."""
import os
import sys
import tempfile
import time
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import app as app_mod
import config
import routes.api as api_mod
from services.auth import create_token, hash_password
from services.collections import COUNTRY_NAMES
import services.database as db_mod

LAN = {'REMOTE_ADDR': '192.168.1.50'}
#        ruta, título, año, nota, países, director, saga, palabras, +18
FILMS = [
    ('Video/Peliculas/A.mp4', 'Alfa', 1988, 8.1, 'JP', 'Akira K', None, 'samurai', 0),
    ('Video/Peliculas/B.mp4', 'Beta', 1999, 7.9, 'JP,US', 'Akira K, Otra P', 7, 'samurai', 0),
    ('Video/Peliculas/C.mp4', 'Gama', 1994, 6.0, 'US', 'Otra P', 7, '', 0),
    ('Video/Peliculas/D.mp4', 'Delta', 1991, 9.0, 'JP', 'Secreto X', None, 'samurai', 1),
    ('Video/Peliculas/E.mp4', 'Epsilon', 2021, 5.0, 'FR', 'Secreto X', None, '', 0),
]


class TestTvCollections(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        t = self._tmp.name
        for p in (
            mock.patch.object(db_mod, 'DB_PATH', os.path.join(t, 'k.db')),
            mock.patch.object(db_mod, 'USERS_VAULT_PATH', os.path.join(t, 'vault.json')),
            mock.patch.object(config, 'DOWNLOAD_FOLDER', t),
            mock.patch.object(api_mod, '_RUNTIME_CONFIG_FILE', os.path.join(t, 'runtime_config.json')),
        ):
            p.start()
            self.addCleanup(p.stop)
        self.addCleanup(self._tmp.cleanup)
        db_mod.init_db(sync_vault=False)
        conn = db_mod.get_db()
        conn.execute("INSERT INTO users (email, sid, username, avatar_url, is_superadmin, pin_hash, created_at, role) VALUES (?, ?, ?, 'a', 0, ?, ?, 'user')",
                     ('ana@kraken.local', 'sid_ana', 'Ana', hash_password('clave12345'), time.time()))
        for path, title, year, vote, country, director, saga, words, adult in FILMS:
            conn.execute(
                "INSERT INTO media (folder, full_folder, rel_path, filename, title, media_type, folder_type, tmdb_title, tmdb_year, tmdb_vote_average, tmdb_country, "
                "tmdb_director, tmdb_collection_id, tmdb_collection_name, tmdb_keywords, is_adult, duration_sec, tmdb_poster) "
                "VALUES ('Video/Peliculas', 'Video/Peliculas', ?, ?, ?, 'video', 'movie', ?, ?, ?, ?, ?, ?, ?, ?, ?, 6600, ?)",
                (path, os.path.basename(path), title, title, year, vote, country, director, saga, 'Saga Siete' if saga else None, words, adult, f'/{title}.jpg'))
        conn.commit()
        conn.close()
        self.client = app_mod.app.test_client()
        self.auth = {'Authorization': 'Bearer ' + create_token('ana@kraken.local', 'Ana', False, role='user')}

    def get(self, **q):
        return self.client.get('/api/tv/collections', query_string=q, headers=self.auth, environ_base=LAN)

    def test_groups_are_light_and_hide_adult(self):
        groups = {g['id']: g['items'] for g in self.get().get_json()['groups']}
        countries = {c['id']: c for c in groups['countries']}
        self.assertEqual(countries['country:JP']['count'], 2)          # la +18 no cuenta
        self.assertEqual(countries['country:JP']['title'], 'Japón')
        self.assertNotIn('country:FR', countries)                      # con un solo título no hay colección
        self.assertNotIn('items', countries['country:JP'])
        self.assertEqual({c['title'] for c in groups['directors']}, {'Akira K', 'Otra P'})
        self.assertNotIn('dir:Secreto X', {c['id'] for c in groups['directors']})
        self.assertEqual(groups['sagas'][0]['title'], 'Saga Siete')
        posters = [c['poster'] for c in groups['countries']]
        self.assertEqual(len(posters), len(set(posters)))              # portadas distintas en la misma fila

    def test_one_collection_returns_its_titles(self):
        col = self.get(id='country:JP').get_json()['collection']
        self.assertEqual([i['title'] for i in col['items']], ['Alfa', 'Beta'])
        saga = self.get(id='saga:7').get_json()['collection']
        self.assertEqual([i['title'] for i in saga['items']], ['Gama', 'Beta'])  # orden de estreno
        self.assertEqual(self.get(id='country:XX').status_code, 404)

    def test_requires_login(self):
        self.assertEqual(self.client.get('/api/tv/collections', environ_base=LAN).status_code, 401)

    def test_every_country_has_its_flag(self):
        flags = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'assets', 'flags')
        self.assertEqual([c for c in COUNTRY_NAMES if not os.path.exists(os.path.join(flags, c + '.png'))], [])


if __name__ == '__main__':
    unittest.main()
