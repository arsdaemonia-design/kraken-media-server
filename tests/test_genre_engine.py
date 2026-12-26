import os
import sys
import tempfile
import types
import unittest
from unittest.mock import patch

# Ensure project root is importable
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from mutagen.easyid3 import EasyID3
from mutagen.id3 import ID3, TCON
from mutagen.mp3 import MP3

import services.database as db_mod
import services.genre_engine as ge
from services.genre_engine import (
    infer_folder_genre,
    is_junk_genre,
    normalize_genre,
    resolve_remote_genre,
)
from services.metadata import clean_artist_name, extract_artist_candidates


def _make_minimal_mp3(path: str):
    """Create a tiny valid MPEG-1 Layer III file with no ID3 header."""
    # MPEG1 Layer3 128kbps 44100Hz padding=0 -> frame size = 417 bytes
    frame = b'\xff\xfb\x90\x00' + (b'\x00' * 413)
    with open(path, 'wb') as f:
        f.write(frame * 4)


class TestGenreNormalization(unittest.TestCase):
    def test_specific_genre_wins_over_broad(self):
        self.assertEqual(normalize_genre(['rock', 'post-punk']), 'Post-Punk')

    def test_discards_non_genres(self):
        for tag in [
            'Music', 'People & Blogs', 'Mexico', 'Amérique latine',
            'Musiques du monde', 'Latin Music', 'Experimental', 'Acoustic', 'Kids',
        ]:
            self.assertTrue(is_junk_genre(tag), f"Expected junk: {tag}")
            self.assertEqual(normalize_genre([tag]), 'Otros', f"Expected Otros: {tag}")

    def test_composite_tags_choose_specific_style(self):
        self.assertEqual(normalize_genre(['Salsa;Pop;Latin Music;Tropical']), 'Salsa')
        self.assertEqual(normalize_genre('Banda/Grupero;Traditional Mexicano;Latin Music'), 'Banda')
        self.assertEqual(normalize_genre('R&B/Soul'), 'R&B')
        self.assertEqual(normalize_genre('Pop;Rock;Indie Rock/Rock Pop'), 'Indie Rock')

    def test_aliases_and_previously_lost_real_genres(self):
        expected = {
            'Música Clasica': 'Classical',
            'Hip Hop': 'Hip-Hop',
            'Alternative': 'Alternative Rock',
            'Rap Mexicano': 'Hip-Hop',
            'Underground Rap': 'Hip-Hop',
            'Latin Rap': 'Hip-Hop',
            'Horrorcore': 'Hip-Hop',
            'Crunk': 'Hip-Hop',
            'East Coast Rap': 'Hip-Hop',
            'Dirty South': 'Hip-Hop',
            'G-Funk': 'Gangsta Rap',
            'Skacore': 'Ska Punk',
            'Rock N Roll': 'Classic Rock',
            'Beat': 'Classic Rock',
            'Hard Trance': 'Trance',
            'Psy-Trance': 'Trance',
            'Electro': 'Electronic',
            'Future Funk': 'Electronic',
            'Electrónica': 'Electronic',
            'Spanish Indie Pop': 'Indie Pop',
            'Minimal Synth': 'Synth-Pop',
            'Breakcore': 'Breakbeat',
            'Proto-Punk': 'Punk Rock',
            'Horror Punk': 'Punk Rock',
            'Anarcho-Punk': 'Punk Rock',
            'Riot Grrrl': 'Punk Rock',
            'Post-Hardcore': 'Hardcore Punk',
            'D-Beat': 'Hardcore Punk',
            'Nardcore': 'Hardcore Punk',
            'Digital Hardcore': 'Hardcore Punk',
            'Skate Rock': 'Skate Punk',
            'Garage Punk': 'Garage Rock',
            'Latin Reggae': 'Reggae',
            'Bomba': 'Latin',
            'Rumba': 'Latin',
            'Reggaeton Mexicano': 'Reggaeton',
            'Psicodelia': 'Psychedelic Rock',
            'Guacarrock': 'Rock',
            'Visual Kei': 'Visual Kei',
            'Touhou': 'Video Game Music',
            'Soul & Funk': 'Funk',
            'Regional': 'Regional Mexicano',
            'Power Pop': 'Pop Rock',
            'Noise': 'Noise Rock',
            'Eurobeat': 'Eurodance',
            'Latin Pop': 'Pop',
        }
        for raw, canon in expected.items():
            self.assertEqual(normalize_genre([raw]), canon, f"Failed for {raw!r}")

        for tag in ['rock en español', 'rock argentino', 'rock chileno', 'rock mexicano', 'rockmex', 'latin rock']:
            self.assertEqual(normalize_genre([tag]), 'Rock')

    def test_folder_inference_isolated_and_accent_safe(self):
        self.assertEqual(infer_folder_genre('OSTs/Video Game Music/theme.mp3'), 'Video Game Music')
        self.assertEqual(infer_folder_genre('OSTs/Anime OST/opening.m4a'), 'Anime OST')
        for mixed in (
            'Musica/Indie/song.mp3',
            'Musica/INDIE 2/song.mp3',
            'Musica/Ska, Punk/song.mp3',
            'Musica/Cumbia y Salsa/track.mp3',
            'Musica/Reggaeton oldie/song.mp3',
            'Musica/Clasica/01.mp3',
        ):
            self.assertIsNone(infer_folder_genre(mixed), f"Mixed folder should not force genre: {mixed}")


class TestArtistCleaning(unittest.TestCase):
    def test_whitespace_and_special_names(self):
        self.assertEqual(clean_artist_name('   '), '')
        self.assertEqual(extract_artist_candidates('   '), [])
        self.assertEqual(extract_artist_candidates('Static-X'), ['Static-X'])
        self.assertEqual(clean_artist_name('Static-X'), 'Static-X')
        self.assertEqual(extract_artist_candidates('Lil Nas X'), ['Lil Nas X'])
        self.assertEqual(clean_artist_name('Lil Nas X'), 'Lil Nas X')
        self.assertEqual(clean_artist_name('Simon & Garfunkel'), 'Simon & Garfunkel')
        self.assertEqual(extract_artist_candidates('Simon & Garfunkel'), ['Simon & Garfunkel', 'Simon'])
        self.assertEqual(extract_artist_candidates('Shakira x Bizarrap'), ['Shakira x Bizarrap', 'Shakira'])
        self.assertEqual(extract_artist_candidates('Kali Uchis, Peso Pluma'), ['Kali Uchis, Peso Pluma', 'Kali Uchis'])
        self.assertEqual(clean_artist_name('Kali Uchis, Peso Pluma'), 'Kali Uchis')


class TestRemoteResolution(unittest.TestCase):
    def setUp(self):
        ge._ITUNES_LAST = 0.0
        ge._ITUNES_BACKOFF_UNTIL = 0.0
        ge._DEEZER_LAST = 0.0
        ge._MB_LAST = 0.0

    def test_lazy_provider_short_circuit(self):
        calls = {'mb': 0, 'itunes': 0, 'deezer': 0}

        def fake_mb(artist):
            calls['mb'] += 1
            return [{'name': 'post-punk', 'count': 5}]

        def fake_itunes(artist, title=''):
            calls['itunes'] += 1
            return ['Rock']

        def fake_deezer(artist):
            calls['deezer'] += 1
            return ['Rock']

        with patch.object(ge, 'musicbrainz_genres', fake_mb), \
             patch.object(ge, 'itunes_genres', fake_itunes), \
             patch.object(ge, 'deezer_genres', fake_deezer):
            genre, source = resolve_remote_genre('Caifanes', 'Afuera')

        self.assertEqual((genre, source), ('Post-Punk', 'MusicBrainz'))
        self.assertEqual(calls, {'mb': 1, 'itunes': 0, 'deezer': 0})

    def test_specific_itunes_overrides_broad_musicbrainz(self):
        with patch.object(ge, 'musicbrainz_genres', lambda a: [{'name': 'rock', 'count': 3}]), \
             patch.object(ge, 'itunes_genres', lambda a, t='': ['Indie Rock']), \
             patch.object(ge, 'deezer_genres', lambda a: []):
            genre, source = resolve_remote_genre('Enjambre', 'Visita')
        self.assertEqual((genre, source), ('Indie Rock', 'iTunes'))

    def test_itunes_429_backoff_and_deezer_album_fallback(self):
        class FakeResp:
            def __init__(self, status_code, payload):
                self.status_code = status_code
                self._payload = payload

            def raise_for_status(self):
                if self.status_code >= 400:
                    raise RuntimeError(f'HTTP {self.status_code}')

            def json(self):
                return self._payload

        def fake_requests_get(url, params=None, headers=None, timeout=5):
            if 'musicbrainz.org' in url:
                return FakeResp(200, {'artists': []})
            if 'itunes.apple.com' in url:
                return FakeResp(429, {})
            if 'api.deezer.com/search/artist' in url:
                return FakeResp(200, {'data': [{'id': 77, 'name': 'Soda Stereo'}]})
            if 'api.deezer.com/artist/77/albums' in url:
                return FakeResp(200, {'data': [{'id': 501}]})
            if 'api.deezer.com/album/501' in url:
                return FakeResp(200, {'genres': {'data': [{'name': 'Post-Punk'}]}})
            return FakeResp(404, {})

        import services.lastfm as lfm
        with patch.object(ge.requests, 'get', side_effect=fake_requests_get), \
             patch.object(ge.time, 'sleep', lambda _s: None), \
             patch.object(lfm, 'get_lastfm_data', lambda *a, **kw: None):
            genre, source = resolve_remote_genre('Soda Stereo', 'Persiana Americana')
            self.assertEqual((genre, source), ('Post-Punk', 'Deezer'))
            # Backoff should prevent further iTunes HTTP calls immediately after 429
            self.assertGreater(ge._ITUNES_BACKOFF_UNTIL, 0.0)


class TestDownloadTagWriter(unittest.TestCase):
    def test_writes_tags_and_strips_youtube_music_junk(self):
        import routes.api as api_mod

        with tempfile.TemporaryDirectory() as tmpdir:
            temp_db = os.path.join(tmpdir, 'test.db')
            old_db_path = db_mod.DB_PATH
            db_mod.DB_PATH = temp_db
            try:
                db_mod.init_db(sync_vault=False)

                # Case 1: Untagged MP3 in dedicated OST folder falls back when remote returns Otros
                mp3_folder = os.path.join(tmpdir, 'clean.mp3')
                _make_minimal_mp3(mp3_folder)
                with patch.object(ge, 'resolve_remote_genre', lambda a, t='': ('Otros', 'Local')):
                    api_mod._write_downloaded_audio_tags(
                        mp3_folder, artist='Koji Kondo', title='Zelda Theme', folder='OSTs/Video Game Music'
                    )
                tags1 = EasyID3(mp3_folder)
                self.assertEqual(tags1['artist'][0], 'Koji Kondo')
                self.assertEqual(tags1['title'][0], 'Zelda Theme')
                self.assertEqual(tags1['genre'][0], 'Video Game Music')

                # Case 1b: Mixed music folder does NOT force false folder genre when remote returns Otros
                mp3_mixed = os.path.join(tmpdir, 'mixed.mp3')
                _make_minimal_mp3(mp3_mixed)
                audio_m = MP3(mp3_mixed, ID3=ID3)
                try:
                    audio_m.add_tags()
                except Exception:
                    pass
                audio_m.tags.add(TCON(encoding=3, text='Music'))
                audio_m.save()
                with patch.object(ge, 'resolve_remote_genre', lambda a, t='': ('Otros', 'Local')):
                    api_mod._write_downloaded_audio_tags(
                        mp3_mixed, artist='Banda Desconocida', title='Tema', folder='Musica/Indie'
                    )
                tags_mixed = EasyID3(mp3_mixed)
                self.assertEqual(tags_mixed['genre'][0], 'Otros')

                # Case 2: YouTube wrote 'Music' as TCON -> replaced by remote resolved genre
                mp3_yt = os.path.join(tmpdir, 'yt.mp3')
                _make_minimal_mp3(mp3_yt)
                audio = MP3(mp3_yt, ID3=ID3)
                try:
                    audio.add_tags()
                except Exception:
                    pass
                audio.tags.add(TCON(encoding=3, text='Music'))
                audio.save()
                with patch.object(ge, 'resolve_remote_genre', lambda a, t='': ('Indie Rock', 'iTunes')):
                    api_mod._write_downloaded_audio_tags(
                        mp3_yt, artist='Enjambre', title='Visita', folder='Musica/Indie'
                    )
                tags2 = EasyID3(mp3_yt)
                self.assertEqual(tags2['genre'][0], 'Indie Rock')

                # Case 3: DB artist consensus handles accents & collab lead reuse
                conn = db_mod.get_db()
                for idx, (art, g) in enumerate([
                    ('Fito Páez', 'Rock'),
                    ('Fito Páez', 'Rock'),
                    ('Kali Uchis', 'Pop'),
                    ('Kali Uchis', 'Pop'),
                ]):
                    conn.execute(
                        "INSERT INTO media (rel_path, filename, folder, full_folder, media_type, title, artist, album, genre, duration_sec, size_bytes, date_added, language) "
                        "VALUES (?,?,?,?, 'audio', ?, ?, '', ?, 180, 1000, 1.0, 'es')",
                        (f'Musica/Test/{idx}.mp3', f'{idx}.mp3', 'Test', 'Musica/Test', f'Track {idx}', art, g),
                    )
                conn.commit()
                self.assertEqual(ge.lookup_db_artist_consensus(conn, 'Fito Paez'), 'Rock')
                conn.close()

                # Collab track 'Kali Uchis, Peso Pluma' reuses 'Kali Uchis' local consensus without remote lookup
                import state
                conn = db_mod.get_db()
                conn.execute(
                    "INSERT INTO media (rel_path, filename, folder, full_folder, media_type, title, artist, album, genre, duration_sec, size_bytes, date_added, language) "
                    "VALUES ('Musica/Test/collab.mp3', 'collab.mp3', 'Test', 'Musica/Test', 'audio', 'Igual Que Un Angel', 'Kali Uchis, Peso Pluma', '', 'Music', 180, 1000, 1.0, 'es')"
                )
                conn.commit()
                conn.close()

                remote_calls = []
                state.GENRE_TAG_STATUS.update({
                    'active': True, 'cancel_requested': False, 'mode': 'missing_and_junk', 'dry_run': False,
                    'total_artists': 0, 'processed_artists': 0, 'total_files': 0,
                    'files_updated': 0, 'files_skipped': 0, 'files_failed': 0,
                    'current_artist': '', 'by_source': {}, 'sample_changes': [],
                    'backup_path': None, 'message': 'Iniciando', 'percent': 0,
                })
                with patch.object(ge, 'resolve_remote_genre', lambda a, t='': remote_calls.append(a) or ('Otros', 'Local')):
                    api_mod._run_genre_tag_worker('missing_and_junk', write_files=False, dry_run=False)

                self.assertEqual(remote_calls, [])
                conn = db_mod.get_db()
                collab_genre = conn.execute("SELECT genre FROM media WHERE rel_path = 'Musica/Test/collab.mp3'").fetchone()[0]
                conn.close()
                self.assertEqual(collab_genre, 'Pop')
            finally:
                db_mod.DB_PATH = old_db_path


def _run_all():
    loader = unittest.TestLoader()
    suite = loader.loadTestsFromModule(sys.modules[__name__])
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    if not result.wasSuccessful():
        sys.exit(1)


if __name__ == '__main__':
    _run_all()
