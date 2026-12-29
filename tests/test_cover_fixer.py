"""Corrección de portadas: solo acepta la misma canción, pide confirmación y se puede deshacer."""
import io
import os
import sys
import time
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import requests
from mutagen.id3 import APIC, ID3
from PIL import Image

import config
import routes.api as api_mod
import routes.covers as covers
import services.database as db_mod
import state
from services import cover_match
from tests.test_two_factor_and_maintenance import _Case


def picture(size, color):
    img = Image.new('RGB', size, color)
    img.paste((255, 255, 255), (0, 0, size[0] // 2, size[1] // 3))
    buf = io.BytesIO()
    img.save(buf, format='JPEG', quality=95)
    return buf.getvalue()


OFFICIAL, WIDE, CROPPED = picture((900, 900), (180, 30, 30)), picture((1280, 720), (90, 90, 90)), picture((500, 500), (20, 20, 70))


class TestMatching(unittest.TestCase):
    WANTED = {'artist': 'Quantic, Flowering Inferno', 'title': 'Chambacú', 'album': '1000 Watts', 'duration': 199}

    def found(self, **extra):
        return {'artist': 'Quantic', 'title': 'Chambacu', 'album': '1000 Watts', 'duration': 199, **extra}

    def test_only_the_same_song_is_accepted(self):
        self.assertIsNotNone(cover_match.score(self.WANTED, self.found()))
        self.assertIsNotNone(cover_match.score(self.WANTED, self.found(title='Chambacú (feat. Alguien)')))
        self.assertIsNotNone(cover_match.score(self.WANTED, self.found(title='Chambacú - Remastered 2015')))
        for wrong in ({'title': 'Otra cosa'}, {'artist': 'Karaoke Total'}, {'title': 'Chambacú (Remix)'}, {'title': 'Chambacú - En Vivo'},
                      {'title': 'Chambacú (Karaoke Version)'}):
            self.assertIsNone(cover_match.score(self.WANTED, self.found(**wrong)), wrong)

    def test_the_real_album_beats_a_compilation(self):
        best = cover_match.score(self.WANTED, self.found())
        self.assertGreater(best, cover_match.score(self.WANTED, self.found(album='Greatest Hits')))

    def test_artist_inside_the_title(self):
        self.assertEqual(cover_match.split_title('', 'Marea - Norte'), ('Marea', 'Norte'))
        self.assertEqual(cover_match.split_title('Marea', 'Marea - Norte'), ('Marea', 'Norte'))
        self.assertEqual(cover_match.split_title('Marea', 'Norte - Sur'), ('Marea', 'Norte - Sur'))

    def test_no_network_is_not_the_same_as_no_cover(self):
        with mock.patch.object(cover_match.requests, 'get', side_effect=requests.ConnectionError()):
            with self.assertRaises(cover_match.SourceUnavailable):
                cover_match.find_official('Marea', 'Norte')


class TestCoverFixer(_Case):
    def setUp(self):
        super().setUp()
        saved = api_mod.THUMBNAILS_FOLDER
        api_mod.THUMBNAILS_FOLDER = config.THUMBNAILS_FOLDER
        self.addCleanup(setattr, api_mod, 'THUMBNAILS_FOLDER', saved)
        covers._found.clear()
        state.COVER_JOB.update(active=False, cancel_requested=False)
        hit = {'url': 'x', 'preview': 'x', 'album': 'Disco', 'source': 'Deezer'}
        self.find = mock.Mock(side_effect=lambda artist, title, *a: None if title == 'Rara' else hit)
        for target, name, value in ((cover_match, 'find_official', self.find),
                                    (api_mod, '_download_square_cover_from_url', lambda url, max_size=500: OFFICIAL)):
            patch = mock.patch.object(target, name, value)
            patch.start()
            self.addCleanup(patch.stop)
        for title, raw, locked in (('Ancha', WIDE, 0), ('Recortada', CROPPED, 0), ('Buena', OFFICIAL, 0), ('Sin', None, 0), ('Rara', WIDE, 0), ('Fija', WIDE, 1)):
            self.song(title, raw, locked)

    def song(self, title, raw, locked):
        path = os.path.join(config.DOWNLOAD_FOLDER, f'{title}.mp3')
        os.makedirs(os.path.dirname(path), exist_ok=True)
        tags = ID3()
        if raw:
            tags.add(APIC(encoding=3, mime='image/jpeg', type=3, desc='', data=raw))
        with open(path, 'wb') as f:
            f.write(b'\xff\xfb\x90\x00' + b'\x00' * 2000)
        tags.save(path)
        os.utime(path, (1_600_000_000, 1_600_000_000))
        conn = db_mod.get_db()
        conn.execute("INSERT INTO media (filename, rel_path, folder, full_folder, title, artist, media_type, metadata_locked) VALUES (?, ?, '', '', ?, 'Marea', 'audio', ?)",
                     (f'{title}.mp3', f'{title}.mp3', title, locked))
        conn.commit()
        conn.close()

    def cover(self, title):
        return api_mod._get_audio_embedded_cover_bytes(os.path.join(config.DOWNLOAD_FOLDER, f'{title}.mp3'))

    def run_job(self, url, **body):
        res = self.post(url, self.admin, **body)
        self.assertEqual(res.status_code, 200, res.get_json())
        end = time.time() + 15
        while state.COVER_JOB['active'] and time.time() < end:
            time.sleep(0.02)
        return self.ask('GET', '/api/covers/status?list=1', self.admin).get_json()

    def test_scan_finds_the_wrong_ones_and_changes_nothing(self):
        before = {t: self.cover(t) for t in ('Ancha', 'Recortada', 'Sin')}
        st = self.run_job('/api/covers/scan')
        self.assertEqual({i['title']: i['kind'] for i in st['items']}, {'Ancha': 'wide', 'Recortada': 'square', 'Sin': 'missing'})
        self.assertEqual([m['title'] for m in st['missing']], ['Rara'])
        self.assertEqual({t: self.cover(t) for t in before}, before)
        covers._found.clear()  # como si Kraken se hubiera reiniciado
        self.assertEqual(self.ask('GET', '/api/covers/status', self.admin).get_json()['found'], 3)
        st = self.run_job('/api/covers/scan', only_broken=True)
        self.assertEqual({i['title'] for i in st['items']}, {'Ancha', 'Sin'})
        st = self.run_job('/api/covers/scan', paths=['Fija.mp3'])
        self.assertEqual([i['title'] for i in st['items']], ['Fija'])

    def test_apply_only_what_was_picked_and_undo(self):
        self.run_job('/api/covers/scan')
        st = self.run_job('/api/covers/apply', paths=['Ancha.mp3', 'Sin.mp3', 'NoExiste.mp3'])
        self.assertEqual((st['changed'], st['failed'], st['can_undo']), (2, 0, True))
        self.assertEqual((self.cover('Ancha'), self.cover('Sin'), self.cover('Recortada')), (OFFICIAL, OFFICIAL, CROPPED))
        self.assertEqual(int(os.stat(os.path.join(config.DOWNLOAD_FOLDER, 'Ancha.mp3')).st_mtime), 1_600_000_000)
        res = self.ask('GET', '/caratula/Ancha.mp3?size=hd', self.admin)
        self.assertEqual(Image.open(io.BytesIO(res.get_data())).size, (900, 900))
        self.assertIn('max-age=3600', res.headers['Cache-Control'])
        st = self.run_job('/api/covers/undo')
        self.assertEqual((st['changed'], st['failed'], st['can_undo']), (2, 0, False))
        self.assertEqual((self.cover('Ancha'), self.cover('Sin')), (WIDE, None))

    def test_only_the_admin_and_one_job_at_a_time(self):
        for url in ('scan', 'apply', 'undo', 'stop'):
            self.assertIn(self.post(f'/api/covers/{url}', self.user).status_code, (401, 403))
        self.assertIn(self.ask('GET', '/api/covers/status', self.user).status_code, (401, 403))
        state.COVER_JOB['active'] = True
        self.assertEqual(self.post('/api/covers/scan', self.admin).status_code, 409)
        self.assertEqual(self.post('/api/maintenance/run', self.admin, tasks=['sync']).status_code, 409)
        state.COVER_JOB['active'] = False

    def test_stops_when_there_is_no_connection(self):
        self.find.side_effect = cover_match.SourceUnavailable('x')
        st = self.run_job('/api/covers/scan')
        self.assertEqual(st['items'], [])
        self.assertIn('no responden', st['message'])


if __name__ == '__main__':
    unittest.main()
