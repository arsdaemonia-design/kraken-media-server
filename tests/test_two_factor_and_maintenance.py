"""Código en dos pasos, registro de accesos, puesta al día de la biblioteca y creación de playlists."""
import os
import sys
import time
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import routes.api as api_mod
import services.database as db_mod
from services import two_factor
import state
from tests.test_admin_role_and_pin import LOCAL, PIN, TestAdminRoleAndPin as _Base

JEFE, ANA, CLAVE = 'jefe@kraken.local', 'ana@kraken.local', 'clave12345'


class _Case(unittest.TestCase):
    ask = _Base.ask

    def setUp(self):
        _Base.setUp(self)
        for key in list(api_mod._AUTH_RATE_LIMIT.get('attempts', {})):
            api_mod._clear_failed_attempts(key)
        api_mod._AUTH_RATE_LIMIT.get('locks', {}).clear()

    def post(self, url, headers=None, env=None, **body):
        return self.ask('POST', url, headers, body=body, **({'env': env} if env else {}))


class TestTwoFactor(_Case):
    def code(self, email=JEFE, ahead=0):
        conn = db_mod.get_db()
        secret = conn.execute('SELECT secret FROM user_two_factor WHERE user_email = ?', (email,)).fetchone()[0]
        conn.close()
        return two_factor.totp(secret, int(time.time() // 30) + ahead)

    def enable(self):
        self.assertEqual(self.post('/api/auth/2fa/setup', self.admin, password=CLAVE).status_code, 200)
        res = self.post('/api/auth/2fa/confirm', self.admin, code=self.code())
        self.assertEqual(res.status_code, 200)
        return res.get_json()['recovery_codes']

    def login(self, email=JEFE, password=CLAVE, **extra):
        return self.post('/api/auth/login', email=email, password=password, **extra)

    def test_rfc_6238_vector(self):
        self.assertEqual(two_factor.totp('GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ', 59 // 30), '287082')

    def test_setup_needs_password_and_a_right_code(self):
        self.assertEqual(self.post('/api/auth/2fa/setup', self.admin, password='otra').status_code, 403)
        self.assertEqual(self.post('/api/auth/2fa/setup', self.admin, password=CLAVE).status_code, 200)
        self.assertEqual(self.post('/api/auth/2fa/confirm', self.admin, code='abc').status_code, 400)
        # Empezar sin terminar no deja a nadie fuera
        self.assertIn('token', self.login().get_json())

    def test_login_asks_for_the_code_and_never_reuses_it(self):
        self.enable()
        asked = self.login()
        self.assertEqual(asked.status_code, 401)
        self.assertTrue(asked.get_json()['two_factor_required'])
        self.assertNotIn('token', asked.get_json())
        self.assertNotIn('two_factor_required', self.login(password='mala').get_json())
        self.assertEqual(self.login(code=self.code()).status_code, 401)  # ya se usó al activarlo
        good = self.code(ahead=1)
        self.assertIn('token', self.login(code=good).get_json())
        self.assertEqual(self.login(code=good).status_code, 401)
        self.assertIn('token', self.login(email=ANA).get_json())

    def test_recovery_codes_work_once(self):
        codes = self.enable()
        self.assertEqual(len(codes), 8)
        self.assertIn('token', self.login(code=codes[0].lower()).get_json())
        self.assertEqual(self.login(code=codes[0]).status_code, 401)
        self.assertEqual(self.ask('GET', '/api/auth/2fa', self.admin).get_json(), {'enabled': True, 'recovery_left': 7})

    def test_guessing_is_limited_per_account(self):
        codes = self.enable()
        for i in range(5):
            env = {'REMOTE_ADDR': f'192.168.1.{60 + i}'}
            self.assertEqual(self.post('/api/auth/login', env=env, email=JEFE, password=CLAVE, code='000000').status_code, 401)
        self.assertEqual(self.post('/api/auth/login', env={'REMOTE_ADDR': '192.168.1.90'}, email=JEFE, password=CLAVE, code=codes[0]).status_code, 401)

    def test_turning_it_off(self):
        codes = self.enable()
        url = f'/api/admin/users/{JEFE}/2fa'
        self.assertEqual(self.post('/api/auth/2fa/disable', self.admin, code='123').status_code, 403)
        self.assertEqual(self.ask('DELETE', url, self.user).status_code, 403)
        self.assertEqual(self.ask('DELETE', url, self.admin).status_code, 400)
        self.assertIn(self.ask('DELETE', url, body={'pin': PIN}).status_code, (401, 403))
        self.assertTrue(two_factor.is_enabled(JEFE))
        self.assertEqual(self.post('/api/auth/2fa/disable', self.admin, code=codes[1]).status_code, 200)
        self.enable()
        # Teléfono perdido: en el propio equipo, sin sesión y con el PIN
        self.assertEqual(self.ask('DELETE', url, env=LOCAL, body={'pin': PIN}).status_code, 200)
        self.assertFalse(two_factor.is_enabled(JEFE))

    def test_new_password_needs_the_current_one(self):
        self.assertEqual(self.post('/api/auth/set_password', self.user, password='nuevaclave99').status_code, 403)
        self.assertEqual(self.post('/api/auth/set_password', self.user, password='nuevaclave99', current_password=CLAVE).status_code, 200)

    def test_access_log(self):
        self.login(password='mala')
        self.login(email=ANA)
        self.assertEqual(self.ask('GET', '/api/admin/login-events', self.user).status_code, 403)
        data = self.ask('GET', '/api/admin/login-events', self.admin).get_json()
        self.assertEqual([(e['account'], e['result']) for e in data['events']], [(ANA, 'ok'), (JEFE, 'password')])
        self.assertEqual(data['failed_today'], 1)
        self.assertNotIn('mala', str(data))


class TestMaintenance(_Case):
    def setUp(self):
        super().setUp()
        self.addCleanup(state.MAINTENANCE.update, active=False, cancel_requested=False, results={})

    def wait(self):
        for _ in range(200):
            st = self.ask('GET', '/api/maintenance/status?pending=1', self.admin).get_json()
            if not st['active']:
                return st
            time.sleep(0.02)
        self.fail('no terminó')

    def test_only_admin(self):
        for method, url in (('POST', '/api/maintenance/run'), ('POST', '/api/maintenance/stop'), ('GET', '/api/maintenance/status')):
            self.assertEqual(self.ask(method, url, self.user, body={'tasks': ['sync']}).status_code, 403)
        self.assertEqual(self.post('/api/maintenance/run', self.admin, tasks=['nada']).status_code, 400)

    def test_steps_run_in_order_and_one_failure_does_not_stop_the_rest(self):
        seen = []

        def step(task, write_files, enrich):
            seen.append((task, write_files))
            if task == 'video':
                raise RuntimeError('sin internet')
            return True, 'bien'
        with mock.patch.object(api_mod, '_run_maintenance_task', step):
            self.assertEqual(self.post('/api/maintenance/run', self.admin, tasks=['music', 'video', 'sync'], write_files=False).status_code, 200)
            st = self.wait()
        self.assertEqual(seen, [('sync', False), ('video', False), ('music', False)])
        self.assertFalse(st['results']['video']['ok'])
        self.assertTrue(st['results']['music']['ok'])
        self.assertEqual(sorted(st['last']), ['music', 'sync'])

    def test_stop_and_no_two_at_once(self):
        def step(task, write_files, enrich):
            while not state.MAINTENANCE['cancel_requested']:
                time.sleep(0.01)
            return True, 'a medias'
        with mock.patch.object(api_mod, '_run_maintenance_task', step):
            self.post('/api/maintenance/run', self.admin, tasks=['sync', 'video'])
            for url in ('/api/maintenance/run', '/api/autotag_library', '/api/auto_tag_library_videos', '/api/admin/repair_kid_classifications'):
                self.assertEqual(self.post(url, self.admin, tasks=['sync']).status_code, 409, url)
            self.assertTrue(self.ask('GET', '/actualizar_cache', self.admin).get_json()['already_running'])
            self.post('/api/maintenance/stop', self.admin)
            st = self.wait()
        self.assertEqual(list(st['results']), ['sync'])
        self.assertTrue(st['results']['sync']['stopped'])
        self.assertEqual(st['last'], {})

    def test_real_steps_finish(self):
        details = {'content_rating': 'PG', 'genres': [{'name': 'Familia'}]}
        with mock.patch('services.video_tagger.auto_tag_video', return_value=None), \
                mock.patch('services.video_tagger.get_movie_details', return_value=details):
            conn = db_mod.get_db()
            conn.execute("INSERT INTO media (rel_path, folder, full_folder, filename, title, media_type, tmdb_id, tmdb_title, folder_type) VALUES ('Videos/y.mp4', 'Videos', 'Videos', 'y.mp4', 'Y', 'video', 7, 'Y', 'movie')")
            conn.commit()
            conn.close()
            for task in ('video', 'kids', 'music', 'covers', 'sync'):
                with self.subTest(task=task):
                    self.assertEqual(self.post('/api/maintenance/run', self.admin, tasks=[task]).status_code, 200)
                    res = self.wait()['results'][task]
                    self.assertTrue(res['ok'], res)
                    self.assertFalse(state.RESCAN_STATUS['active'])


class TestPlaylists(_Case):
    def create(self, **body):
        return self.post('/playlist/create', self.user, **body)

    def test_create_with_songs_and_clear_errors(self):
        res = self.create(name=' Viaje ', paths=['Music/a.mp3', 'Music/b.mp3', 'Music/a.mp3', 5])
        self.assertEqual(res.get_json(), {'ok': True, 'name': 'Viaje', 'added': 2})
        self.assertEqual(self.create(name='viaje').status_code, 409)
        self.assertEqual(self.create(name='  ').status_code, 400)
        self.assertEqual(self.create(name='x' * 81).status_code, 400)
        self.assertEqual(self.create(name='Vacía').get_json()['added'], 0)
        self.assertEqual(self.post('/playlist/rename', self.user, old_name='Vacía', new_name='Viaje').status_code, 409)
        conn = db_mod.get_db()
        self.assertEqual(conn.execute('SELECT COUNT(*) FROM playlist_items').fetchone()[0], 2)
        conn.close()


if __name__ == '__main__':
    unittest.main()
