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
            state.REMOTE_CONTROL_LINKS.clear()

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

    def test_same_browser_is_listed_once(self):
        def names():
            return [d['id'] for d in self.get('/api/devices', 'ana').get_json()['devices']]
        for sid in ('sess_a', 'sess_b', 'sess_c'):
            self.ping('ana', sid, 'Mac Kraken', 'desktop')
        self.assertEqual(set(names()), {'sess_a', 'sess_b', 'sess_c'})   # encendidos: se ven todos
        for sid in ('sess_a', 'sess_b'):
            self.turn_off(sid)
        self.assertEqual(names(), ['sess_c'])
        self.post('/api/devices/rename', 'ana', {'id': 'sess_a', 'name': 'Mac del estudio'})
        self.assertEqual(set(names()), {'sess_c', 'sess_a'})             # con nombre propio no se esconde
        self.turn_off('sess_c')
        self.assertEqual(self.post('/api/devices/forget', 'ana', {'id': 'sess_c'}).status_code, 200)
        self.assertEqual(names(), ['sess_a'])                            # no reaparece el escondido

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

    def test_only_admin_sees_or_controls_other_peoples_devices(self):
        self.ping('ana', 'tv_1')
        self.ping('ana2', 'pc_2', 'PC de Ana2', 'desktop')
        with state.USERS_LOCK:
            state.ACTIVE_USERS['pc_2'].update(song='Tema', path='Musica/t.mp3', is_playing=True)
        seen = self.ping('ana', 'tv_1')['online_users']
        other = [u for u in seen if not u['is_own']]
        self.assertEqual([(u['session_id'], u['song'], u['device_name'], u['device_type'], u['email']) for u in other],
                         [('pc_2', 'Tema', '', '', '')])
        full = {u['session_id']: u['device_name'] for u in self.ping('jefe', 'sess_j', 'Mac', 'desktop')['online_users']}
        self.assertEqual(full['pc_2'], 'PC de Ana2')

        link = {'controller_sid': 'tv_1', 'target_sid': 'pc_2'}
        self.assertEqual(self.post('/device/control/link', 'ana', link).status_code, 403)
        self.assertEqual(self.post('/device/control/link', 'jefe', {**link, 'controller_sid': 'sess_j'}).status_code, 200)
        # Una pantalla ajena no se puede poner a obedecer a la mía.
        self.assertEqual(self.post('/device/control/link', 'ana', {'controller_sid': 'pc_2', 'target_sid': 'tv_1'}).status_code, 403)
        self.assertEqual(self.post('/control', 'jefe', {'target': 'pc_2', 'action': 'pause'}).status_code, 200)
        # Un enlace viejo tampoco enseña nada.
        state.REMOTE_CONTROL_LINKS['tv_1'] = 'pc_2'
        self.assertIsNone(self.ping('ana', 'tv_1')['controlled_target'])

    def test_screens_without_account_and_hijack_attempts(self):
        self.client.get('/status', query_string={'sid': 'suelta', 'user': 'Invitado', 'device_name': 'TV', 'device_type': 'tv'}, environ_overrides=LAN)
        self.assertEqual(self.post('/control', 'ana', {'target': 'suelta', 'action': 'pause'}).status_code, 403)
        self.ping('ana2', 'pc_2')
        self.post('/control', 'ana2', {'target': 'pc_2', 'action': 'next'})
        stolen = self.ping('ana', 'pc_2')
        self.assertNotIn('remote_commands', stolen)
        self.assertEqual(state.ACTIVE_USERS['pc_2']['email'], 'ana2@kraken.local')
        self.assertEqual(self.post('/control', 'ana', {'target': 'pc_2', 'action': 'pause'}).status_code, 403)
        self.assertEqual(self.ping('ana2', 'pc_2')['remote_commands'][0]['action'], 'next')
        state.ACTIVE_USERS['pc_2']['last_ping'] -= 60   # se cerró: en ese navegador puede entrar otra cuenta
        self.ping('ana', 'pc_2')
        self.assertEqual(state.ACTIVE_USERS['pc_2']['email'], 'ana@kraken.local')

    def test_queue_is_shared_only_with_owner_and_admin(self):
        self.ping('ana', 'pc_1')
        self.ping('ana', 'movil')
        body = {'sid': 'pc_1', 'rev': 'r1', 'items': [{'path': 'Musica/a.mp3', 'title': 'A', 'extra': 'x'}, 'basura']}
        self.assertEqual(self.post('/api/devices/queue', 'ana2', body).status_code, 404)
        self.assertEqual(self.post('/api/devices/queue', 'jefe', body).status_code, 404)
        self.assertEqual(self.post('/api/devices/queue', 'ana', body).status_code, 200)
        self.assertFalse(self.ping('ana', 'pc_1')['is_controlled'])
        self.post('/device/control/link', 'ana', {'controller_sid': 'movil', 'target_sid': 'pc_1'})
        self.assertTrue(self.ping('ana', 'pc_1')['is_controlled'])
        self.assertEqual(self.ping('ana', 'movil')['controlled_target']['queue_rev'], 'r1')
        for who, code in (('ana', 200), ('jefe', 200), ('ana2', 404)):
            self.assertEqual(self.get('/api/devices/queue?sid=pc_1', who).status_code, code)
        self.assertEqual(self.get('/api/devices/queue?sid=pc_1', 'ana').get_json()['items'],
                         [{'path': 'Musica/a.mp3', 'title': 'A', 'artist': ''}])

    def test_room_opened_from_the_phone_that_controls_the_mac(self):
        self.ping('ana', 'mac')
        self.ping('ana', 'movil', 'Teléfono', 'mobile')
        self.ping('ana2', 'pc_2')
        body = {'mode': 'room', 'host_sid': 'mac', 'path': 'Video/x.mp4', 'title': 'X'}
        self.assertEqual(self.post('/api/watch-party/create', 'ana2', body).status_code, 403)
        self.post('/device/control/link', 'ana', {'controller_sid': 'movil', 'target_sid': 'mac'})
        room = self.post('/api/watch-party/create', 'ana', body).get_json()['room']
        self.addCleanup(state.WATCH_PARTY_ROOMS.clear)
        # La Mac se entera de que organiza la sala y el teléfono puede gestionarla.
        for sid in ('mac', 'movil'):
            self.assertEqual(self.ping('ana', sid)['hosted_room']['room_id'], room['room_id'])
        self.assertNotIn('hosted_room', self.ping('ana2', 'pc_2'))
        control = {'room_id': room['room_id'], 'sid': 'movil', 'kind': 'chat', 'text': 'hola'}
        self.assertEqual(self.post('/api/watch-party/control', 'ana', control).status_code, 200)
        actions = [c['action'] for c in self.ping('ana', 'mac')['remote_commands']]
        self.assertTrue(any(a.startswith('party_chat_') and 'hola' in a for a in actions))
        self.assertEqual(self.post('/api/watch-party/control', 'ana', {**control, 'kind': 'lock_room', 'locked': True}).status_code, 200)
        # Nadie puede hacerse pasar por la pantalla de otra persona.
        for sid in ('mac', 'movil', 'pc_2'):
            self.assertEqual(self.post('/api/watch-party/control', 'ana2', {**control, 'sid': sid}).status_code, 403)
        self.assertEqual(self.post('/api/watch-party/leave', 'ana2', {'room_id': room['room_id'], 'sid': 'mac'}).status_code, 403)
        self.assertTrue(self.post('/api/watch-party/leave', 'ana', {'room_id': room['room_id'], 'sid': 'movil'}).get_json()['closed'])


if __name__ == '__main__':
    unittest.main()
