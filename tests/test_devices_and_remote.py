"""Lista fija de dispositivos, permisos y acuse de recibo del control remoto."""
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
from services import devices
from services.auth import create_token, hash_password
import services.database as db_mod
import state

LAN = {'REMOTE_ADDR': '192.168.1.50'}


class TestDevicesAndRemote(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        t = self._tmp.name
        media = os.path.join(t, 'media')
        os.makedirs(media)
        for p in (
            mock.patch.object(db_mod, 'DB_PATH', os.path.join(t, 'k.db')),
            mock.patch.object(db_mod, 'USERS_VAULT_PATH', os.path.join(t, 'vault.json')),
            mock.patch.object(config, 'DOWNLOAD_FOLDER', media),
            mock.patch.object(api_mod, '_RUNTIME_CONFIG_FILE', os.path.join(t, 'runtime_config.json')),
        ):
            p.start()
            self.addCleanup(p.stop)
        self.addCleanup(self._tmp.cleanup)
        self.addCleanup(self._reset)
        self._reset()
        db_mod.init_db(sync_vault=False)
        conn = db_mod.get_db()
        for email, sup in (('jefe@kraken.local', 1), ('ana@kraken.local', 0), ('ana2@kraken.local', 0)):
            conn.execute(
                "INSERT INTO users (email, sid, username, avatar_url, is_superadmin, pin_hash, created_at, role) VALUES (?, ?, ?, 'a', ?, ?, ?, ?)",
                (email, 'sid_' + email, 'Ana' if 'ana' in email else 'jefe', sup, hash_password('clave12345'), time.time(), 'admin' if sup else 'user'))
        conn.commit()
        conn.close()
        self.client = app_mod.app.test_client()
        self.auth = {
            who: {'Authorization': 'Bearer ' + create_token(f'{who}@kraken.local', who, who == 'jefe', role='admin' if who == 'jefe' else 'user')}
            for who in ('jefe', 'ana', 'ana2')}

    def _reset(self):
        devices.reset_cache()
        with state.USERS_LOCK:
            state.ACTIVE_USERS.clear()
            state.PENDING_COMMANDS.clear()
            state.COMMAND_RECEIPTS.clear()

    def ping(self, who, sid, name='Kraken TV (BRAVIA)', kind='tv'):
        r = self.client.get('/status', query_string={'sid': sid, 'user': who, 'device_name': name, 'device_type': kind},
                            headers=self.auth[who], environ_overrides=LAN)
        self.assertEqual(r.status_code, 200)
        return r.get_json()

    def get(self, url, who):
        return self.client.get(url, headers=self.auth[who], environ_overrides=LAN)

    def post(self, url, who, body):
        return self.client.post(url, json=body, headers=self.auth[who], environ_overrides=LAN)

    def turn_off(self, sid):
        with state.USERS_LOCK:
            state.ACTIVE_USERS.pop(sid, None)

    def test_device_stays_listed_when_off_and_after_restart(self):
        self.ping('ana', 'tv_1')
        self.assertTrue(self.post('/api/devices/rename', 'ana', {'id': 'tv_1', 'name': '  Tele <b>sala</b> '}).get_json()['ok'])
        self.turn_off('tv_1')
        devices.reset_cache()   # como si el servidor se reiniciara
        d = self.get('/api/devices?sid=x', 'ana').get_json()['devices']
        self.assertEqual([(x['id'], x['name'], x['online'], x['now']) for x in d], [('tv_1', 'Tele bsala/b', False, None)])
        self.ping('ana', 'tv_1')
        users = self.ping('ana', 'sess_a', 'Chrome', 'desktop')['online_users']
        self.assertIn('Tele bsala/b', [u['device_name'] for u in users])
        self.post('/api/devices/rename', 'ana', {'id': 'tv_1', 'name': ''})
        names = {x['id']: x['name'] for x in self.get('/api/devices?sid=sess_a', 'ana').get_json()['devices']}
        self.assertEqual(names['tv_1'], 'Kraken TV (BRAVIA)')

    def test_accounts_do_not_mix_even_with_same_name(self):
        self.ping('ana', 'tv_1')
        self.ping('ana2', 'tv_2')
        self.assertEqual([d['id'] for d in self.get('/api/devices', 'ana').get_json()['devices']], ['tv_1'])
        self.assertNotIn('people', self.get('/api/devices', 'ana').get_json())
        self.assertEqual(self.post('/api/devices/rename', 'ana', {'id': 'tv_2', 'name': 'mía'}).status_code, 404)
        self.assertEqual(self.post('/api/devices/forget', 'ana', {'id': 'tv_2'}).status_code, 404)
        self.assertEqual(self.post('/control', 'ana', {'target': 'tv_2', 'action': 'pause'}).status_code, 403)
        admin = self.get('/api/devices', 'jefe').get_json()
        self.assertEqual(sorted(p['email'] for p in admin['people']), ['ana2@kraken.local', 'ana@kraken.local'])
        self.assertEqual(self.client.get('/api/devices', environ_overrides=LAN).status_code, 401)

    def test_forget_only_when_off(self):
        self.ping('ana', 'tv_1')
        self.assertEqual(self.post('/api/devices/forget', 'ana', {'id': 'tv_1'}).status_code, 409)
        self.turn_off('tv_1')
        self.assertEqual(self.post('/api/devices/forget', 'ana', {'id': 'tv_1'}).status_code, 200)
        devices.reset_cache()
        self.assertEqual(self.get('/api/devices', 'ana').get_json()['devices'], [])

    def test_receipt_and_offline(self):
        self.ping('ana', 'tv_1')
        sent = self.post('/control', 'ana', {'target': 'tv_1', 'action': 'pause'}).get_json()
        url = '/api/control/receipt?id=' + sent['id']
        self.assertFalse(self.get(url, 'ana').get_json()['received'])
        self.assertEqual(self.ping('ana', 'tv_1')['remote_commands'][0]['id'], sent['id'])
        self.assertTrue(self.get(url, 'ana').get_json()['received'])
        self.turn_off('tv_1')
        off = self.post('/control', 'ana', {'target': 'tv_1', 'action': 'pause'})
        self.assertEqual((off.status_code, off.get_json()['offline']), (409, True))

    def test_few_writes_and_no_throwaway_rokus(self):
        with mock.patch.object(devices, '_write', wraps=devices._write) as w:
            for _ in range(20):
                self.ping('ana', 'tv_1')
            self.assertEqual(w.call_count, 1)
        self.ping('ana', 'roku_1766700000_123456', 'Roku TV', 'tv')
        self.assertEqual([d['id'] for d in self.get('/api/devices', 'ana').get_json()['devices']], ['tv_1'])
        for i in range(devices.MAX_PER_USER + 5):
            devices.touch('ana@kraken.local', f'sess_{i}', 'Chrome', 'desktop')
        self.assertEqual(len(devices.list_for('ana@kraken.local')), devices.MAX_PER_USER)


if __name__ == '__main__':
    unittest.main()
