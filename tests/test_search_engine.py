import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import app as app_mod
import config
import routes.api as api_mod
import services.database as db_mod
from services.party_mode import party_manager
from services.search_engine import (
    bounded_damerau_distance,
    normalize_text,
    smart_search_tracks,
    to_phonetic_key,
)


def _sample_catalog():
    return [
        {'id': 1, 'rel_path': 'Musica/Reggaeton/La Factoria - Todavia.mp3', 'title': 'Todavía', 'artist': 'La Factoría', 'album': 'Nuevas Metas', 'genre': 'Reggaeton', 'duration_sec': 210, 'play_count': 4, 'rating': 0},
        {'id': 2, 'rel_path': 'Musica/Reggaeton/La Factoria - Perdoname.mp3', 'title': 'Perdóname', 'artist': 'La Factoría', 'album': 'Nuevas Metas', 'genre': 'Reggaeton', 'duration_sec': 225, 'play_count': 2, 'rating': 1},
        {'id': 3, 'rel_path': 'Musica/Reggaeton/Factoria - Suena.mp3', 'title': 'Suena', 'artist': 'Factoría', 'album': 'Singles', 'genre': 'Reggaeton', 'duration_sec': 190, 'play_count': 1, 'rating': 0},
        {'id': 4, 'rel_path': 'Musica/Rock/Rolling Stones - Paint It Black.mp3', 'title': 'Paint It Black', 'artist': 'The Rolling Stones', 'album': 'Aftermath', 'genre': 'Classic Rock', 'duration_sec': 202, 'play_count': 10, 'rating': 1},
        {'id': 5, 'rel_path': 'Musica/Reggaeton/Daddy Yankee - Gasolina.mp3', 'title': 'Gasolina', 'artist': 'Daddy Yankee', 'album': 'Barrio Fino', 'genre': 'Reggaeton', 'duration_sec': 193, 'play_count': 8, 'rating': 0},
        {'id': 6, 'rel_path': 'Musica/Rock/Caifanes - Afuera.mp3', 'title': 'Afuera', 'artist': 'Caifanes', 'album': 'El Nervio del Volcan', 'genre': 'Rock', 'duration_sec': 285, 'play_count': 6, 'rating': 0},
        {'id': 7, 'rel_path': 'Musica/Alt/Gorillaz - Feel Good Inc.mp3', 'title': 'Feel Good Inc.', 'artist': 'Gorillaz', 'album': 'Demon Days', 'genre': 'Alternative Rock', 'duration_sec': 221, 'play_count': 7, 'rating': 0},
        {'id': 8, 'rel_path': 'Musica/Indie/Enjambre - Visita.mp3', 'title': 'Visita', 'artist': 'Enjambre', 'album': 'Daltonico', 'genre': 'Indie Rock', 'duration_sec': 230, 'play_count': 5, 'rating': 0},
        {'id': 9, 'rel_path': 'Musica/Pop/The Weeknd - Blinding Lights.mp3', 'title': 'Blinding Lights', 'artist': 'The Weeknd', 'album': 'After Hours', 'genre': 'Synth-Pop', 'duration_sec': 200, 'play_count': 9, 'rating': 0},
        {'id': 10, 'rel_path': 'Musica/Rock/AC DC - Back In Black.mp3', 'title': 'Back In Black', 'artist': 'AC/DC', 'album': 'Back In Black', 'genre': 'Hard Rock', 'duration_sec': 255, 'play_count': 12, 'rating': 0},
        {'id': 11, 'rel_path': 'Musica/Indie/Zoe - Love.mp3', 'title': 'Love', 'artist': 'Zoé', 'album': 'Memo Rex', 'genre': 'Indie Rock', 'duration_sec': 240, 'play_count': 3, 'rating': 0},
        {'id': 12, 'rel_path': 'Musica/Cumbia/Angeles Azules - 17 Anos.mp3', 'title': '17 Años', 'artist': 'Los Ángeles Azules', 'album': 'Cumbia', 'genre': 'Cumbia', 'duration_sec': 245, 'play_count': 2, 'rating': 0},
    ]


class TestSearchEngine(unittest.TestCase):
    def test_phonetic_keys_and_damerau_distance(self):
        self.assertEqual(to_phonetic_key('La Factoría'), 'la faktoria')
        self.assertIn('roling', to_phonetic_key('The Rolling Stones'))
        self.assertEqual(to_phonetic_key('Daddy Yankee'), to_phonetic_key('dady yanki'))
        self.assertEqual(to_phonetic_key('Caifanes'), to_phonetic_key('caifanez'))
        self.assertEqual(to_phonetic_key('Gorillaz'), to_phonetic_key('gorilas'))
        self.assertEqual(to_phonetic_key('Enjambre'), to_phonetic_key('enjanbre'))
        self.assertEqual(to_phonetic_key('AC/DC').replace(' ', ''), to_phonetic_key('acdc'))

        self.assertEqual(bounded_damerau_distance('faktroia', 'faktoria', 2), 1)
        self.assertEqual(bounded_damerau_distance('wekend', 'weknd', 2), 1)

    def test_spotify_like_phonetic_typo_and_ranking(self):
        cat = _sample_catalog()

        # Phonetic + stopword ordering: 'La Factoría' outranks plain 'Factoría'
        res_fak = smart_search_tracks(cat, 'la faktoria')
        self.assertGreaterEqual(len(res_fak), 3)
        self.assertEqual(res_fak[0]['artist'], 'La Factoría')
        self.assertIn('Factoría', [t['artist'] for t in res_fak])

        # Phonetic double-letter collapse
        res_rol = smart_search_tracks(cat, 'roling')
        self.assertEqual(res_rol[0]['artist'], 'The Rolling Stones')

        # Typo transposition ('factroia' -> 'La Factoría')
        res_typo = smart_search_tracks(cat, 'factroia')
        self.assertGreaterEqual(len(res_typo), 2)
        self.assertEqual(res_typo[0]['artist'], 'La Factoría')

        # Bilingual phonetic
        self.assertEqual(smart_search_tracks(cat, 'dady yanki')[0]['artist'], 'Daddy Yankee')
        self.assertEqual(smart_search_tracks(cat, 'caifanez')[0]['artist'], 'Caifanes')
        self.assertEqual(smart_search_tracks(cat, 'gorilas')[0]['artist'], 'Gorillaz')
        self.assertEqual(smart_search_tracks(cat, 'enjanbre')[0]['artist'], 'Enjambre')
        self.assertEqual(smart_search_tracks(cat, 'the weekend')[0]['artist'], 'The Weeknd')
        self.assertEqual(smart_search_tracks(cat, 'acdc')[0]['artist'], 'AC/DC')
        self.assertEqual(smart_search_tracks(cat, 'cunbia')[0]['genre'], 'Cumbia')

        # Unrelated query returns no false positives
        self.assertEqual(smart_search_tracks(cat, 'metallica xyzqwert'), [])

        # Exact match outranks phonetic match when both exist
        both = [
            {'id': 100, 'title': 'Rolin', 'artist': 'Otro', 'album': '', 'genre': '', 'play_count': 50, 'rating': 1},
            {'id': 101, 'title': 'Roling', 'artist': 'Exacto', 'album': '', 'genre': '', 'play_count': 0, 'rating': 0},
        ]
        ranked = smart_search_tracks(both, 'roling')
        self.assertEqual(ranked[0]['id'], 101)

    def test_party_search_endpoint_uses_heuristic_search(self):
        tmpdir = tempfile.TemporaryDirectory()
        saved_db = db_mod.DB_PATH
        saved_dl = config.DOWNLOAD_FOLDER
        saved_cache = dict(api_mod.BIB_CACHE_BY_OWNER)
        was_party_active = party_manager.active
        try:
            config.DOWNLOAD_FOLDER = tmpdir.name
            db_mod.DB_PATH = os.path.join(tmpdir.name, 'party_search.db')
            api_mod._clear_library_caches()
            db_mod.init_db(sync_vault=False)

            conn = db_mod.get_db()
            for row in _sample_catalog():
                conn.execute(
                    "INSERT INTO media (rel_path, filename, folder, full_folder, media_type, title, artist, album, genre, duration_sec, size_bytes, date_added, play_count, rating) "
                    "VALUES (?, ?, 'Music', 'Musica', 'audio', ?, ?, ?, ?, ?, 1000, 1.0, ?, ?)",
                    (
                        row['rel_path'],
                        os.path.basename(row['rel_path']),
                        row['title'],
                        row['artist'],
                        row['album'],
                        row['genre'],
                        row['duration_sec'],
                        row['play_count'],
                        row['rating'],
                    ),
                )
            conn.commit()
            conn.close()

            party_manager.toggle(enable=True, host_sid='mac_1', host_name='Mac')
            client = app_mod.app.test_client()

            r1 = client.get('/api/party/search?q=la%20faktoria')
            self.assertEqual(r1.status_code, 200)
            d1 = r1.get_json()
            self.assertTrue(d1['ok'])
            self.assertGreaterEqual(len(d1['items']), 2)
            self.assertEqual(d1['items'][0]['artist'], 'La Factoría')

            r2 = client.get('/api/party/search?q=roling')
            self.assertEqual(r2.status_code, 200)
            d2 = r2.get_json()
            self.assertEqual(d2['items'][0]['artist'], 'The Rolling Stones')
        finally:
            party_manager.toggle(enable=was_party_active)
            db_mod.DB_PATH = saved_db
            config.DOWNLOAD_FOLDER = saved_dl
            api_mod.BIB_CACHE_BY_OWNER.clear()
            api_mod.BIB_CACHE_BY_OWNER.update(saved_cache)
            tmpdir.cleanup()


if __name__ == '__main__':
    unittest.main(verbosity=2)
