"""Administrar depende de la cuenta de administrador; el PIN solo abre el contenido +18."""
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
import services.database as db_mod
import state

PIN = '2468'
LAN = {'REMOTE_ADDR': '192.168.1.50'}
LOCAL = {'REMOTE_ADDR': '127.0.0.1'}
# Sin datos válidos a propósito: quien pasa el permiso recibe un 400 u otro error, nunca 401/403.
ADMIN_ACTIONS = [
    ('POST', '/api/delete_folder_batch'), ('POST', '/borrar_masivo'), ('POST', '/mover_archivo'),
    ('POST', '/update_cover'), ('POST', '/update_tags'), ('POST', '/library/update_video_meta'),
    ('POST', '/api/duplicates/hide'), ('POST', '/crear_carpeta'), ('POST', '/borrar'), ('POST', '/stop'),
    ('POST', '/api/autotag_library/stop'), ('POST', '/api/settings'), ('POST', '/api/auto_tag_video'),
    ('POST', '/api/admin/adult/item'), ('GET', '/api/admin/users'), ('GET', '/api/admin/config'),
    ('POST', '/api/admin/streams/stop'), ('GET', '/api/admin/dashboard'),
]
# Lanzan trabajos en segundo plano: aquí solo se comprueba que se niegan.
DENY_ONLY = [
    ('POST', '/descargar'), ('GET', '/actualizar_cache'), ('POST', '/api/duplicates/scan'), ('POST', '/analyze/start'),
    ('POST', '/api/auto_tag_library_videos'), ('POST', '/api/update_video_ratings'), ('POST', '/api/enrich_video_metadata'),
    ('POST', '/api/autotag_library'), ('POST', '/update_ytdlp'), ('POST', '/api/admin/adult/apply'),
    ('POST', '/api/admin/repair_kid_classifications'),
]


class TestAdminRoleAndPin(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        t = self._tmp.name
        media = os.path.join(t, 'media')
        os.makedirs(media)
        patches = [
            mock.patch.object(db_mod, 'DB_PATH', os.path.join(t, 'k.db')),
            mock.patch.object(db_mod, 'USERS_VAULT_PATH', os.path.join(t, 'vault.json')),
            mock.patch.object(config, 'DOWNLOAD_FOLDER', media),
            mock.patch.object(config, 'THUMBNAILS_FOLDER', os.path.join(t, 'thumbs')),
            mock.patch.object(config, 'TEMP_FOLDER', os.path.join(t, 'temp')),
            mock.patch.object(api_mod, '_RUNTIME_CONFIG_FILE', os.path.join(t, 'runtime_config.json')),
        ]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)
        self.addCleanup(self._tmp.cleanup)
        self.addCleanup(api_mod._clear_library_caches)
        db_mod.init_db(sync_vault=False)
        api_mod._clear_library_caches()
        api_mod._save_runtime_config('pin', PIN)
        api_mod._HEADER_PIN_FAILS.clear()
        for ip in ('192.168.1.50', '127.0.0.1'):
            api_mod._clear_failed_attempts(ip)
            api_mod._clear_failed_attempts('pinhdr:' + ip)
        conn = db_mod.get_db()
        for email, sup in (('jefe@kraken.local', 1), ('ana@kraken.local', 0)):
            conn.execute(
                "INSERT INTO users (email, sid, username, is_superadmin, pin_hash, created_at, role) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (email, 'sid_' + email, email.split('@')[0], sup, hash_password('clave12345'), time.time(), 'admin' if sup else 'user'))
        conn.execute("INSERT INTO media (rel_path, folder, full_folder, filename, title, media_type, is_adult) VALUES ('Videos/x.mp4', 'Videos', 'Videos', 'x.mp4', 'Privada', 'video', 1)")
        conn.commit()
        conn.close()
        self.client = app_mod.app.test_client()
        self.admin = {'Authorization': 'Bearer ' + create_token('jefe@kraken.local', 'jefe', True, role='admin')}
        self.user = {'Authorization': 'Bearer ' + create_token('ana@kraken.local', 'ana', False, role='user')}

    def ask(self, method, url, headers=None, env=LAN, body=None):
        kw = {'headers': headers or {}, 'environ_overrides': env}
        if env is LAN:
            kw['base_url'] = 'http://192.168.1.10:7777'
        if method != 'GET':
            kw['json'] = body or {}
        return self.client.open(url, method=method, **kw)

    def test_pin_never_grants_administration(self):
        for method, url in ADMIN_ACTIONS + DENY_ONLY:
            with self.subTest(url=url):
                both = {**self.user, 'X-Master-Pin': PIN}
                self.assertEqual(self.ask(method, url, both, body={'pin': PIN}).status_code, 403)
                self.assertIn(self.ask(method, url, {'X-Master-Pin': PIN}, body={'pin': PIN}).status_code, (401, 403))
                self.assertIn(self.ask(method, url).status_code, (401, 403))

    def test_admin_needs_no_pin(self):
        for method, url in ADMIN_ACTIONS:
            with self.subTest(url=url):
                self.assertNotIn(self.ask(method, url, self.admin).status_code, (401, 403))

    def test_local_recovery_without_session(self):
        self.assertEqual(self.ask('POST', '/stop', env=LOCAL).status_code, 401)
        self.assertEqual(self.ask('POST', '/stop', {'X-Master-Pin': PIN}, env=LOCAL).status_code, 200)
        # Con sesión de otra persona en el propio equipo, el PIN tampoco da permisos.
        self.assertEqual(self.ask('POST', '/stop', {**self.user, 'X-Master-Pin': PIN}, env=LOCAL).status_code, 403)
        # Un túnel o proxy que corre en este mismo equipo no cuenta como "el propio equipo".
        self.assertEqual(self.ask('POST', '/stop', {'X-Master-Pin': PIN, 'CF-Connecting-IP': '8.8.8.8'}, env=LOCAL).status_code, 401)

    def test_adult_still_needs_pin_even_for_admin(self):
        for who in (self.admin, self.user):
            locked = self.ask('GET', '/biblioteca', who).get_json()
            self.assertFalse(locked['adult_unlocked'])
            self.assertEqual([f for f in locked['files'] if f.get('is_adult')], [])
            self.assertTrue(self.ask('GET', '/biblioteca', {**who, 'X-Master-Pin': PIN}).get_json()['adult_unlocked'])
        self.assertEqual(self.ask('GET', '/api/admin/adult/list', self.admin).status_code, 401)
        self.assertEqual(self.ask('GET', '/api/admin/adult/list', {**self.admin, 'X-Master-Pin': PIN}).status_code, 200)
        self.assertEqual(self.ask('GET', '/api/admin/adult/list', {**self.user, 'X-Master-Pin': PIN}).status_code, 403)

    def test_changing_pin(self):
        for bad in ('3041', '123', 'abcd', '123456789'):
            self.assertEqual(self.ask('POST', '/api/settings', self.admin, body={'new_pin': bad}).status_code, 400, bad)
        self.assertEqual(self.ask('POST', '/api/settings', self.admin, body={'new_pin': '97531'}).status_code, 200)
        self.assertFalse(self.ask('GET', '/biblioteca', {**self.user, 'X-Master-Pin': PIN}).get_json()['adult_unlocked'])
        self.assertTrue(self.ask('GET', '/biblioteca', {**self.user, 'X-Master-Pin': '97531'}).get_json()['adult_unlocked'])

    def test_factory_pin_warning_is_only_for_admin(self):
        api_mod._save_runtime_config('pin', '3041')
        self.assertTrue(self.ask('GET', '/api/setup/status', self.admin).get_json()['pin_is_default'])
        self.assertFalse(self.ask('GET', '/api/setup/status', self.user).get_json()['pin_is_default'])
        self.assertFalse(self.ask('GET', '/api/setup/status').get_json()['pin_is_default'])

    def test_old_pin_in_a_tv_does_not_lock_its_network(self):
        for _ in range(30):
            self.ask('GET', '/biblioteca', {**self.user, 'X-Master-Pin': '1111'})
        self.assertTrue(self.ask('GET', '/biblioteca', {**self.user, 'X-Master-Pin': PIN}).get_json()['adult_unlocked'])


if __name__ == '__main__':
    unittest.main()
