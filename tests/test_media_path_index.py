"""El índice de rutas en memoria da lo mismo que recorrer la tabla y nunca se queda con datos viejos."""
import os
import random
import sys
import tempfile
import time
import unicodedata
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import services.database as db_mod
from routes import media


def scan(conn, rel_path):
    """La comparación original, fila por fila."""
    key = media._rel_match_key(rel_path)
    sidecar = os.path.splitext(rel_path)[1].lower() in media._SIDECAR_EXTENSIONS
    out = []
    for row in conn.execute("SELECT id, rel_path FROM media").fetchall():
        rk = media._rel_match_key(row['rel_path'])
        if (key.startswith(os.path.splitext(rk)[0] + '.') if sidecar else rk == key):
            out.append(row['id'])
    return out[:50]


class PathIndexTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        p = mock.patch.object(db_mod, 'DB_PATH', os.path.join(self._tmp.name, 'k.db'))
        p.start()
        self.addCleanup(p.stop)
        db_mod.init_db(sync_vault=False)
        self.conn = db_mod.get_db()
        self.addCleanup(self.conn.close)

    def add(self, *paths):
        self.conn.executemany("INSERT INTO media (rel_path, folder, full_folder, filename, title, media_type) VALUES (?, 'f', 'f', ?, 't', 'video')",
                              [(p, os.path.basename(p)) for p in paths])
        self.conn.commit()

    def ids(self, path):
        return [r['id'] for r in media.find_media_rows(self.conn, path)]

    def test_same_answers_as_full_scan(self):
        nfd = unicodedata.normalize('NFD', 'Video/Ángel/Película Ñ.mkv')
        self.add('Video/A/Peli.mkv', 'Video/A/Peli.mp4', 'Video/A/Peli.Extra.mkv', nfd, 'Video\\B\\Otra.avi', 'Video/a.b/x.mkv', 'Video/a.mkv', 'SinExt')
        for q in ('Video/A/Peli.srt', 'video/a/PELI.es.srt', 'Video/A/Peli.Extra.es.vtt', 'Video/Ángel/película ñ.jpg', 'Video//B/./otra.SRT',
                  'Video/a.b/x.srt', 'Video/A/Pel.srt', 'Video/A/PELI.MKV', 'sinext', 'SinExt.srt', 'nada.srt', 'nada.mkv'):
            self.assertEqual(self.ids(q), scan(self.conn, media.canonical_rel_path(q)), q)
        self.assertTrue(self.ids('Video/Ángel/película ñ.jpg'))

    def test_changes_are_seen_at_once(self):
        self.add('Video/A/Peli.mkv')
        self.assertEqual(len(self.ids('Video/A/Peli.srt')), 1)
        other = db_mod.get_db()   # otra petición renombra, agrega y borra
        other.execute("UPDATE media SET rel_path = 'Video/B/Nueva.mkv'")
        other.commit()
        self.assertEqual(self.ids('Video/A/Peli.srt'), [])
        self.assertEqual(len(self.ids('Video/B/Nueva.srt')), 1)
        other.execute("DELETE FROM media")
        other.commit()
        other.close()
        self.assertEqual(self.ids('Video/B/Nueva.srt'), [])

    def test_without_counter_it_never_uses_old_data(self):
        self.conn.execute("DROP TRIGGER trg_media_path_upd")
        self.conn.execute("DROP TRIGGER trg_media_path_ins")
        self.conn.execute("DROP TRIGGER trg_media_path_del")
        self.conn.execute("DROP TABLE media_path_version")
        self.add('Video/A/Peli.mkv')
        self.assertEqual(len(self.ids('Video/A/Peli.srt')), 1)
        self.conn.execute("UPDATE media SET rel_path = 'Video/B/Nueva.mkv'")
        self.assertEqual(self.ids('Video/A/Peli.srt'), [])

    def test_big_library_is_fast(self):
        rnd = random.Random(1)
        self.add(*[f'Video/C{rnd.randrange(900)}/Título {i}.mkv' for i in range(30000)])
        path = self.conn.execute("SELECT rel_path FROM media WHERE id = 20000").fetchone()[0][:-4] + '.es.srt'
        self.ids(path)
        t = time.perf_counter()
        for _ in range(100):
            self.assertEqual(self.ids(path), [20000])
        ms = (time.perf_counter() - t) * 10
        print(f'\nsubtítulo con 30000 archivos: {ms:.3f} ms')
        self.assertLess(ms, 5)


if __name__ == '__main__':
    unittest.main()
