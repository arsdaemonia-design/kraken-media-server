"""Mover un archivo conserva su ficha, y las portadas se guardan dentro de los .m4a."""
import io
import os
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import config
import routes.api as api_mod
import services.database as db_mod
import services.library as library


class TestMovedFiles(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self._db = db_mod.DB_PATH
        db_mod.DB_PATH = os.path.join(self._tmp.name, 'moved.db')
        db_mod.init_db(sync_vault=False)

    def tearDown(self):
        db_mod.DB_PATH = self._db
        self._tmp.cleanup()

    def test_moved_file_keeps_its_card_and_favorite(self):
        conn = db_mod.get_db()
        c = conn.cursor()
        for rel, folder, title in (('Rock/Tema.mp3', 'Rock', 'Título corregido'), ('Pop/Tema.mp3', 'Pop', 'Tema')):
            c.execute(
                "INSERT INTO media (rel_path, filename, folder, full_folder, title, media_type, size_bytes, date_added) "
                "VALUES (?, 'Tema.mp3', ?, ?, ?, 'audio', 5000, 1000.0)", (rel, folder, folder, title))
        c.execute("INSERT INTO user_favorites (user_email, media_path) VALUES ('a@kraken.local', 'Rock/Tema.mp3')")
        old = c.execute("SELECT * FROM media WHERE rel_path = 'Rock/Tema.mp3'").fetchone()
        self.assertEqual(library._relink_moved_files(c, [old], ['Pop/Tema.mp3']), {'Rock/Tema.mp3'})
        rows = c.execute("SELECT id, rel_path, folder, title FROM media").fetchall()
        self.assertEqual([tuple(r) for r in rows], [(old['id'], 'Pop/Tema.mp3', 'Pop', 'Título corregido')])
        self.assertEqual(c.execute("SELECT media_path FROM user_favorites").fetchone()[0], 'Pop/Tema.mp3')
        conn.close()

    def test_cover_is_embedded_in_m4a(self):
        from mutagen.mp4 import MP4
        from PIL import Image
        path = os.path.join(self._tmp.name, 'tema.m4a')
        subprocess.run([config.FFMPEG_PATH, '-v', 'error', '-f', 'lavfi', '-i', 'sine=d=0.3', '-c:a', 'aac', path], check=True)
        buf = io.BytesIO()
        Image.new('RGB', (8, 8), 'green').save(buf, 'JPEG')
        self.assertTrue(api_mod._embed_cover_jpeg_into_audio(path, buf.getvalue()))
        self.assertEqual(bytes(MP4(path)['covr'][0]), buf.getvalue())


if __name__ == '__main__':
    unittest.main()
