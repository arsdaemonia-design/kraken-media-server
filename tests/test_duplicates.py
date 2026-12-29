"""El buscador de duplicados nunca debe hacer perder música. Todo ocurre en una carpeta y una base temporales."""
import json
import os
import shutil
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import app as app_mod
import config
import routes.api as api_mod
import services.database as db_mod
import services.duplicates as dup
from services.trash import TrashError

LOCAL = {'REMOTE_ADDR': '127.0.0.1'}
PIN = '2468'


class DuplicatesCase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        t = self._tmp.name
        self.media, self.thumbs, self.trash = (os.path.join(t, d) for d in ('media', 'thumbs', 'papelera'))
        for d in (self.media, self.thumbs, self.trash):
            os.makedirs(d)
        self.trashed = []
        for patch in (
            mock.patch.object(db_mod, 'DB_PATH', os.path.join(t, 'k.db')),
            mock.patch.object(db_mod, 'USERS_VAULT_PATH', os.path.join(t, 'vault.json')),
            mock.patch.object(config, 'DOWNLOAD_FOLDER', self.media),
            mock.patch.object(config, 'THUMBNAILS_FOLDER', self.thumbs),
            mock.patch.object(api_mod, 'THUMBNAILS_FOLDER', self.thumbs),
            mock.patch.object(api_mod, 'RATINGS_FILE', os.path.join(t, 'ratings.json')),
            mock.patch.object(api_mod, 'HISTORY_FILE', os.path.join(t, 'historial.json')),
            mock.patch.object(api_mod, '_RUNTIME_CONFIG_FILE', os.path.join(t, 'runtime_config.json')),
            mock.patch.object(dup, 'move_to_trash', self._fake_trash),
            mock.patch.object(api_mod, 'move_to_trash', self._fake_trash),
        ):
            patch.start()
            self.addCleanup(patch.stop)
        self.addCleanup(self._tmp.cleanup)
        db_mod.init_db(sync_vault=False)
        api_mod._save_runtime_config('pin', PIN)
        self.client = app_mod.app.test_client()

    def _fake_trash(self, path):
        self.trashed.append(os.path.basename(str(path)))
        shutil.move(str(path), os.path.join(self.trash, f'{len(self.trashed)}_{os.path.basename(str(path))}'))

    def add(self, rel, data=b'audio' * 100, **cols):
        path = os.path.join(self.media, *rel.split('/'))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        if data is not None:
            with open(path, 'wb') as f:
                f.write(data)
        row = {'rel_path': rel, 'filename': rel.split('/')[-1], 'folder': 'x', 'full_folder': 'x', 'media_type': 'audio',
               'title': 'Tema', 'artist': 'Artista', 'album': 'Disco', 'duration_sec': 200,
               'size_bytes': len(data or b''), **cols}
        conn = db_mod.get_db()
        cur = conn.execute(f"INSERT INTO media ({','.join(row)}) VALUES ({','.join('?' * len(row))})", list(row.values()))
        conn.commit()
        conn.close()
        return cur.lastrowid

    def sql(self, query, *params):
        conn = db_mod.get_db()
        rows = [tuple(r) for r in conn.execute(query, params).fetchall()]
        conn.commit()
        conn.close()
        return rows

    def exists(self, rel):
        return os.path.isfile(os.path.join(self.media, *rel.split('/')))

    def groups(self):
        return self.client.get('/api/duplicates', environ_base=LOCAL).get_json()['groups']

    def delete(self, keep, ids, **extra):
        res = self.client.post('/api/duplicates/delete', environ_base=LOCAL, headers={'X-Master-Pin': PIN},
                               json={'pin': PIN, 'groups': [{'keep_id': keep, 'delete_ids': ids}], **extra})
        return res.get_json()


class TestSafeDelete(DuplicatesCase):
    def test_identical_copy_goes_to_trash_and_the_other_stays(self):
        a, b = self.add('A/t.mp3'), self.add('B/t.mp3')
        dup.scan_duplicates()
        self.assertEqual([g['kind'] for g in self.groups()], ['exact'])
        self.assertEqual(self.delete(a, [b])['deleted'], 1)
        self.assertTrue(self.exists('A/t.mp3'))
        self.assertFalse(self.exists('B/t.mp3'))
        self.assertEqual(self.sql('SELECT id FROM media'), [(a,)])
        self.assertEqual(self.groups(), [])

    def test_same_size_album_and_duration_but_different_content(self):
        a, b = self.add('A/t.mp3', b'1' * 500), self.add('B/t.mp3', b'2' * 500)
        dup.scan_duplicates()
        self.assertEqual([g['kind'] for g in self.groups()], ['probable'])
        result = self.delete(a, [b])
        self.assertEqual(result['deleted'], 0)
        self.assertIn('idéntico', result['results'][0]['message'])
        self.assertTrue(self.exists('B/t.mp3'))

    def test_keeper_gone_or_changed_after_the_scan(self):
        a, b = self.add('A/t.mp3'), self.add('B/t.mp3')
        dup.scan_duplicates()
        keeper = os.path.join(self.media, 'A', 't.mp3')
        with open(keeper, 'wb') as f:
            f.write(b'OTROS' * 100)  # mismo tamaño
        self.assertEqual(self.delete(a, [b])['deleted'], 0)
        os.remove(keeper)
        self.assertEqual(self.delete(a, [b])['deleted'], 0)
        self.assertTrue(self.exists('B/t.mp3'))
        self.assertEqual(self.trashed, [])

    def test_selecting_every_copy_keeps_one(self):
        ids = [self.add(f'{d}/t.mp3') for d in 'ABC']
        result = self.delete(ids[1], ids)
        self.assertEqual(result['deleted'], 2)
        self.assertEqual([self.exists(f'{d}/t.mp3') for d in 'ABC'], [False, True, False])

    def test_crossed_groups_never_delete_both(self):
        a, b = self.add('A/t.mp3'), self.add('B/t.mp3')
        body = {'pin': PIN, 'groups': [{'keep_id': a, 'delete_ids': [b]}, {'keep_id': b, 'delete_ids': [a]}]}
        self.client.post('/api/duplicates/delete', environ_base=LOCAL, headers={'X-Master-Pin': PIN}, json=body)
        self.assertTrue(self.exists('A/t.mp3') and self.exists('B/t.mp3'))
        self.delete(a, [b])
        self.assertEqual(self.delete(b, [a])['deleted'], 0)
        self.assertTrue(self.exists('A/t.mp3'))

    def test_two_records_of_the_same_file(self):
        a = self.add('A/t.mp3')
        os.symlink(os.path.join(self.media, 'A'), os.path.join(self.media, 'Enlace'))
        b = self.add('Enlace/t.mp3', None)
        self.assertEqual(self.delete(a, [b])['deleted'], 0)
        self.assertTrue(self.exists('A/t.mp3'))

    def test_trash_failure_leaves_everything_as_it_was(self):
        a, b = self.add('A/t.mp3'), self.add('B/t.mp3')
        self.sql("INSERT INTO playlist_items (playlist_id, media_path) VALUES ('p', 'B/t.mp3')")
        with mock.patch.object(dup, 'move_to_trash', side_effect=TrashError('Papelera llena')):
            result = self.delete(a, [b])
        self.assertEqual((result['deleted'], result['results'][0]['message']), (0, 'Papelera llena'))
        self.assertTrue(self.exists('B/t.mp3'))
        self.assertEqual(self.sql('SELECT media_path FROM playlist_items'), [('B/t.mp3',)])
        self.assertEqual(len(self.sql('SELECT id FROM media')), 2)

    def test_partial_failure_reports_each_file(self):
        a, b, c = (self.add(f'{d}/t.mp3') for d in 'ABC')
        def only_c(path):
            if os.sep + 'B' + os.sep in str(path):
                raise TrashError('sin permiso')
            self._fake_trash(path)
        with mock.patch.object(dup, 'move_to_trash', only_c):
            result = self.delete(a, [b, c])
        self.assertEqual([r['ok'] for r in result['results']], [False, True])
        self.assertTrue(self.exists('B/t.mp3'))

    def test_references_move_to_the_kept_copy(self):
        a = self.add('A/t.mp3', play_count=2, last_played=50)
        b = self.add('B/t.mp3', play_count=3, last_played=90, rating=1)
        for playlist, path in (('solo-b', 'B/t.mp3'), ('ambas', 'A/t.mp3'), ('ambas', 'B/t.mp3')):
            self.sql('INSERT INTO playlist_items (playlist_id, media_path, position) VALUES (?, ?, 7)', playlist, path)
        self.sql("INSERT INTO play_history (user_email, media_path, track_path, played_at) VALUES ('u', 'B/t.mp3', 'B/t.mp3', 9)")
        self.sql("INSERT INTO user_favorites VALUES ('u', 'B/t.mp3', 1, 1)")
        self.sql("INSERT INTO user_favorites VALUES ('v', 'A/t.mp3', 0, 1)")
        self.sql("INSERT INTO user_favorites VALUES ('v', 'B/t.mp3', 1, 1)")
        self.sql("INSERT INTO user_progress (user_email, media_id, progress_seconds, last_watched) VALUES ('u', ?, 5, 10)", a)
        self.sql("INSERT INTO user_progress (user_email, media_id, progress_seconds, last_watched) VALUES ('u', ?, 80, 20)", b)
        self.sql("INSERT INTO shared_links (token, media_id, expires_at) VALUES ('tk', ?, 9e9)", b)
        with open(api_mod.RATINGS_FILE, 'w') as f:
            json.dump({'B/t.mp3': 5}, f)
        with open(api_mod.HISTORY_FILE, 'w') as f:
            json.dump({'x': {'filename': 't.mp3', 'folder': 'B', 'url': 'u'}}, f)
        self.assertEqual(self.delete(a, [b])['deleted'], 1)
        self.assertEqual(self.sql('SELECT playlist_id, media_path, position FROM playlist_items ORDER BY 1'),
                         [('ambas', 'A/t.mp3', 7), ('solo-b', 'A/t.mp3', 7)])
        self.assertEqual(self.sql('SELECT media_path, track_path FROM play_history'), [('A/t.mp3', 'A/t.mp3')])
        self.assertEqual(self.sql('SELECT user_email, media_path, is_favorite FROM user_favorites ORDER BY 1'),
                         [('u', 'A/t.mp3', 1), ('v', 'A/t.mp3', 1)])
        self.assertEqual(self.sql('SELECT media_id, progress_seconds FROM user_progress'), [(a, 80)])
        self.assertEqual(self.sql('SELECT media_id FROM shared_links'), [(a,)])
        self.assertEqual(self.sql('SELECT rating, play_count, last_played FROM media'), [(1, 5, 90)])
        with open(api_mod.RATINGS_FILE) as f:
            self.assertEqual(json.load(f), {'A/t.mp3': 5})
        with open(api_mod.HISTORY_FILE) as f:
            self.assertEqual(json.load(f)['x']['folder'], 'A')

    def test_shared_cover_survives(self):
        a, b = self.add('A/t.mp3'), self.add('B/t.mp3')
        cover = os.path.join(self.thumbs, 't.jpg')
        open(cover, 'wb').close()
        self.delete(a, [b])
        self.assertTrue(os.path.exists(cover))

    def test_needs_the_administrator(self):
        a, b = self.add('A/t.mp3'), self.add('B/t.mp3')
        res = self.client.post('/api/duplicates/delete', environ_base={'REMOTE_ADDR': '192.168.1.9'},
                               json={'groups': [{'keep_id': a, 'delete_ids': [b]}]})
        self.assertIn(res.status_code, (401, 403))
        self.assertTrue(self.exists('B/t.mp3'))

    def test_bad_requests(self):
        for groups in (None, [], [{'delete_ids': [1]}], ['x'], [{'keep_id': 'x', 'delete_ids': [1]}]):
            res = self.client.post('/api/duplicates/delete', environ_base=LOCAL, headers={'X-Master-Pin': PIN},
                                   json={'pin': PIN, 'groups': groups})
            self.assertEqual(res.status_code, 400, groups)


class TestPlainDelete(DuplicatesCase):
    def borrar(self, rel):
        return self.client.post('/borrar', environ_base=LOCAL, headers={'X-Master-Pin': PIN}, json={'pin': PIN, 'file': rel})

    def test_borrar_uses_the_trash(self):
        self.add('A/t.mp3')
        self.assertTrue(self.borrar('A/t.mp3').get_json()['ok'])
        self.assertEqual(self.trashed, ['t.mp3'])

    def test_borrar_with_failing_trash_changes_nothing(self):
        self.add('A/t.mp3')
        with mock.patch.object(api_mod, 'move_to_trash', side_effect=TrashError('sin Papelera')):
            res = self.borrar('A/t.mp3')
        self.assertEqual(res.get_json()['error'], 'sin Papelera')
        self.assertTrue(self.exists('A/t.mp3'))
        self.assertEqual(len(self.sql('SELECT id FROM media')), 1)

    def test_masivo_rejects_paths_outside_the_library(self):
        outside = os.path.join(self._tmp.name, 'fuera.mp3')
        open(outside, 'wb').close()
        res = self.client.post('/borrar_masivo', environ_base=LOCAL, headers={'X-Master-Pin': PIN},
                               json={'pin': PIN, 'paths': ['../fuera.mp3', outside]})
        self.assertEqual(res.get_json()['count'], 0)
        self.assertTrue(os.path.exists(outside))


    def post(self, url, **body):
        return self.client.post(url, environ_base=LOCAL, headers={'X-Master-Pin': PIN}, json={'pin': PIN, **body}).get_json()

    def test_masivo_uses_the_trash_and_reports_failures(self):
        for d in 'ABC':
            self.add(f'{d}/{d}.mp3')
        def fails_on_b(path):
            if str(path).endswith('B.mp3'):
                raise TrashError('sin Papelera')
            self._fake_trash(path)
        with mock.patch.object(api_mod, 'move_to_trash', fails_on_b):
            result = self.post('/borrar_masivo', paths=['A/A.mp3', 'B/B.mp3', 'C/C.mp3', 'no.mp3'])
        self.assertEqual((result['count'], [f['path'] for f in result['failed']]), (2, ['B/B.mp3', 'no.mp3']))
        self.assertEqual(self.trashed, ['A.mp3', 'C.mp3'])
        self.assertEqual(self.sql('SELECT rel_path FROM media'), [('B/B.mp3',)])
        self.assertTrue(self.exists('B/B.mp3'))

    def test_folder_uses_the_trash(self):
        self.add('Disco/t.mp3', full_folder='Disco'), self.add('Disco 2/t.mp3', full_folder='Disco 2')
        with mock.patch.object(api_mod, 'move_to_trash', side_effect=TrashError('sin Papelera')):
            self.assertEqual(self.post('/api/delete_folder_batch', folder='Disco')['error'], 'sin Papelera')
        self.assertEqual(len(self.sql('SELECT id FROM media')), 2)
        self.assertEqual(self.post('/api/delete_folder_batch', folder='Disco')['status'], 'ok')
        self.assertEqual(self.trashed, ['Disco'])
        self.assertEqual(self.sql('SELECT rel_path FROM media'), [('Disco 2/t.mp3',)])

    def test_the_whole_library_cannot_be_deleted(self):
        self.add('t.mp3')
        for folder in ('.', './', self.media, 'nada/.'):
            self.assertIn('error', self.post('/api/delete_folder_batch', folder=folder))
        self.assertTrue(self.exists('t.mp3'))
        self.assertEqual(self.trashed, [])


class TestSuggestion(DuplicatesCase):
    def test_flac_is_suggested_over_mp3(self):
        mp3 = self.add('A/01 - Tema.mp3', b'm' * 300, bit_rate=128000)
        flac = self.add('Z/Tema.flac', b'f' * 900, bit_rate=900000)
        dup.scan_duplicates()
        group, = self.groups()
        self.assertEqual((group['kind'], group['keep_id']), ('probable', flac))
        self.assertEqual({i['id']: i['format'] for i in group['items']}, {mp3: 'MP3', flac: 'FLAC'})

    def test_hidden_missing_and_low_bitrate_lose(self):
        low = self.add('a.mp3', b'1' * 300, bit_rate=128000)
        high = self.add('b.mp3', b'2' * 400, bit_rate=320000)
        self.add('c.mp3', b'3' * 500, bit_rate=999000, is_hidden=1)
        gone = self.add('d.flac', b'4' * 600)
        dup.scan_duplicates()
        os.remove(os.path.join(self.media, 'd.flac'))
        items = self.groups()[0]['items']
        self.assertEqual([i['id'] for i in items[:2]], [high, low])
        self.assertEqual((items[-1]['id'], items[-1]['exists']), (gone, False))


class TestDetection(DuplicatesCase):
    def scan(self):
        dup.scan_duplicates()
        return self.groups()

    def test_real_size_is_used_and_duration_does_not_matter(self):
        self.add('A/t.mp3', title='Uno', size_bytes=1, duration_sec=0)
        self.add('B/t.mp3', title='Dos', size_bytes=99, duration_sec=300)
        self.assertEqual([g['kind'] for g in self.scan()], ['exact'])

    def test_unknown_duration_is_not_a_match(self):
        self.add('A/t.mp3', b'1', duration_sec=0)
        self.add('B/t.mp3', b'22', duration_sec=0)
        self.assertEqual(self.scan(), [])

    def test_duration_groups_do_not_chain(self):
        for i, secs in enumerate((180, 182, 184)):
            self.add(f'{i}.mp3', b'x' * (i + 1), duration_sec=secs)
        group, = self.scan()
        self.assertEqual(sorted(i['duration_sec'] for i in group['items']), [180, 182])

    def test_read_errors_and_missing_files_are_counted(self):
        for d in 'AB':
            self.add(f'{d}/t.mp3')
        self.add('no-existe.mp3', None)
        with mock.patch.object(dup, '_sha256', side_effect=PermissionError('sin permiso')):
            dup.scan_duplicates()
        status = dup.get_scan_status()
        self.assertEqual((status['unreadable'], status['missing']), (2, 1))
        self.assertIn('sin permiso', status['problems'][0])

    def test_disconnected_disk_keeps_the_last_report(self):
        self.add('A/t.mp3'), self.add('B/t.mp3')
        self.scan()
        shutil.rmtree(self.media)
        for prepare in (lambda: None, lambda: os.makedirs(self.media)):
            prepare()
            with self.assertRaises(RuntimeError):
                dup.scan_duplicates()
        self.assertEqual(len(self.sql('SELECT id FROM duplicate_candidates')), 2)

    def test_decisions_survive_until_the_file_changes(self):
        for kind, second in (('exact', b'1' * 50), ('probable', b'2' * 60)):
            with self.subTest(kind):
                self.sql('DELETE FROM media')
                ids = [self.add('A/t.mp3', b'1' * 50), self.add('B/t.mp3', second)]
                group, = self.scan()
                self.assertEqual(group['kind'], kind)
                for i in ids:
                    self.client.post('/api/duplicates/decision', environ_base=LOCAL,
                                     json={'media_id': i, 'group_key': group['key'], 'decision': 'dismiss'})
                self.assertEqual(self.scan(), [])
                self.assertEqual(self.scan(), [])
                for d in 'AB':
                    with open(os.path.join(self.media, d, 't.mp3'), 'ab') as f:
                        f.write(b'+')
                self.assertEqual(len(self.scan()), 1)

    def test_kept_file_is_preferred_and_protected(self):
        a, b = self.add('A/t.mp3'), self.add('B/largo/t.mp3')
        self.scan()
        self.client.post('/api/duplicates/decision', environ_base=LOCAL, json={'media_id': b, 'decision': 'keep'})
        self.assertEqual(self.scan()[0]['keep_id'], b)
        self.assertEqual(self.delete(a, [b])['deleted'], 0)
        self.assertTrue(self.exists('B/largo/t.mp3'))

    def test_reviewed_different_file(self):
        flac, mp3 = self.add('t.flac', b'f' * 900), self.add('t.mp3', b'm' * 300)
        self.sql("INSERT INTO playlist_items (playlist_id, media_path) VALUES ('p', 't.mp3')")
        self.assertEqual(self.delete(flac, [mp3], allow_different=True)['deleted'], 0)  # sin analizar
        self.scan()
        self.assertEqual(self.delete(flac, [mp3])['deleted'], 0)  # sin confirmar que son distintos
        with open(os.path.join(self.media, 't.flac'), 'ab') as f:
            f.write(b'+')
        self.assertEqual(self.delete(flac, [mp3], allow_different=True)['deleted'], 0)  # cambió
        self.scan()
        self.assertEqual(self.delete(flac, [mp3], allow_different=True)['deleted'], 1)
        self.assertEqual(self.sql('SELECT media_path FROM playlist_items'), [('t.flac',)])

    def test_reviewed_files_only_one_at_a_time(self):
        ids = [self.add(f'{i}.mp3', b'x' * (i + 1)) for i in range(3)]
        self.scan()
        self.assertFalse(self.delete(ids[0], ids[1:], allow_different=True)['ok'])


class TestWindowsTrash(unittest.TestCase):
    """Windows borra para siempre lo que no puede ir a la Papelera: hay que negarse antes. Simulado, no es Windows real."""

    def problem(self, drive=3, volume=None, policy=0):
        import ctypes
        import types
        from services import trash

        class Key(dict):
            __enter__ = lambda self: self
            __exit__ = lambda self, *a: None

        def fill(text):
            def call(_path, buf, _size):
                buf.value = text
                return 1
            return call

        def open_key(_root, path):
            data = {'NoRecycleFiles': policy} if 'Policies' in path else volume
            if data is None or ('Volume' in path and not path.endswith('\\Volume\\{ab-12}')):
                raise FileNotFoundError(path)
            return Key(data)

        def query(key, name):
            if name not in key:
                raise FileNotFoundError(name)
            return key[name], 4

        kernel = types.SimpleNamespace(
            GetVolumePathNameW=fill('D:\\'), GetDriveTypeW=lambda _p: drive,
            GetVolumeNameForVolumeMountPointW=fill('\\\\?\\Volume{ab-12}\\'))
        reg = types.SimpleNamespace(HKEY_CURRENT_USER=1, HKEY_LOCAL_MACHINE=2, OpenKey=open_key, QueryValueEx=query)
        with mock.patch.dict(sys.modules, winreg=reg), \
                mock.patch.object(ctypes, 'windll', types.SimpleNamespace(kernel32=kernel), create=True):
            return trash._windows_trash_problem(os.path.abspath(__file__))

    def test_only_drives_with_a_working_bin(self):
        self.assertIsNone(self.problem())
        self.assertIsNone(self.problem(volume={'NukeOnDelete': 0, 'MaxCapacity': 5000}))
        for case in ({'drive': 4}, {'drive': 2}, {'policy': 1}, {'volume': {'NukeOnDelete': 1}}, {'volume': {'MaxCapacity': 0}}):
            self.assertTrue(self.problem(**case), case)


class TestTitles(unittest.TestCase):
    def title(self, title, filename='x.mp3'):
        return dup._song_title({'title': title, 'filename': filename, 'rel_path': filename})

    def variant(self, title, filename='', album='', artist='Oasis'):
        return dup._has_variant_marker({'title': title, 'filename': filename or f'{title}.mp3', 'rel_path': '', 'album': album, 'artist': artist})

    def test_numbers_that_belong_to_the_title(self):
        for title in ('7 Years', '99 Luftballons', '19-2000', '1-800-273-8255', '4.44', '22', '10,000 Hours'):
            self.assertEqual(self.title(title), dup._normalize(title))

    def test_track_numbers(self):
        for name in ('01 - Tema', '1. Tema', '03 Tema', '12 - Tema', '1-04 Tema', '07_Tema', '2) Tema'):
            self.assertEqual(self.title('', name + '.mp3'), 'tema', name)
        self.assertEqual(self.title('', '07 - 7 Years.flac'), '7 years')

    def test_other_alphabets(self):
        self.assertEqual(dup._normalize('Canción Ñandú'), 'cancion nandu')
        for a, b in (('がく', 'かく'), ('봄날', '불타오르네'), ('Кино', 'Лето'), ('Мой', 'Мои'), ('★', '???')):
            self.assertTrue(dup._normalize(a) and dup._normalize(b))
            self.assertNotEqual(dup._normalize(a), dup._normalize(b))
        self.assertEqual(dup._normalize('Beyoncé'), dup._normalize('Beyonce\u0301'))

    def test_words_inside_a_title(self):
        for title in ('Live Forever', 'Mixed Emotions', 'Cover Me', 'Live and Let Die', 'Demolition Man', 'Edit the Sad Parts'):
            self.assertFalse(self.variant(title), title)
            self.assertFalse(self.variant(title, f'03 - Oasis - {title}.mp3'), title)
            self.assertFalse(self.variant('', f'Oasis - {title}.mp3'), title)
        self.assertFalse(self.variant('Lightning Crashes', 'Live - Lightning Crashes.mp3', artist='Live'))

    def test_real_variants(self):
        for title in ('Tema (Live)', 'Tema [Remix]', 'Tema - Live at Wembley', 'Tema Acoustic', 'Tema - 2011 Remaster', 'Tema (En Vivo)', 'Tema Radio Edit'):
            self.assertTrue(self.variant(title), title)
        self.assertTrue(self.variant('Tema', 'Tema (live).mp3'))
        self.assertTrue(self.variant('Tema', album='Live at Wembley'))
        self.assertTrue(self.variant('Tema', album='MTV Unplugged in New York'))


if __name__ == '__main__':
    unittest.main()
