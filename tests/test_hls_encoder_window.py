"""El servidor espera al trozo que FFmpeg está por terminar en lugar de reiniciar la conversión."""
import os
import tempfile
import threading
import time
import unittest
from unittest import mock

_TMP = tempfile.TemporaryDirectory()
os.environ.setdefault('KRAKEN_APPDATA_DIR', os.path.join(_TMP.name, 'app'))
os.environ.setdefault('KRAKEN_MEDIA_PATH', os.path.join(_TMP.name, 'media'))
os.makedirs(os.environ['KRAKEN_APPDATA_DIR'], exist_ok=True)
os.makedirs(os.environ['KRAKEN_MEDIA_PATH'], exist_ok=True)

from flask import Flask

import state
from routes import hls


class _Proc:
    def poll(self):
        return None


class EncoderWindowTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.sid = 'ventana_prueba'
        for i in range(41):
            self._seg(i)
        state.HLS_SESSIONS[self.sid] = {
            'path': self.dir.name, 'process': _Proc(), 'virtual_vod': True, 'total_segs': 500,
            'current_seg_base': 0, 'seg_ext': 'ts', 'lock': threading.Lock(), 'current_video': 'x.mkv',
            'last_activity': time.time(),
        }
        app = Flask(__name__)
        app.register_blueprint(hls.hls_bp)
        self.client = app.test_client()

    def tearDown(self):
        state.HLS_SESSIONS.pop(self.sid, None)
        self.dir.cleanup()

    def _seg(self, i):
        with open(os.path.join(self.dir.name, f'seg_{i:05d}.ts'), 'wb') as f:
            f.write(b'x' * 32)

    def test_waits_for_the_segment_being_written(self):
        threading.Timer(0.5, self._seg, args=(41,)).start()
        with mock.patch.object(hls.hls_transcoder, 'start_hls_session') as start:
            res = self.client.get(f'/hls/{self.sid}/seg_00041.ts')
            self.assertEqual(res.status_code, 200)
            start.assert_not_called()
            res.close()

    def test_far_seek_restarts_encoder(self):
        def fake(*_a, **k):
            self._seg(k['start_seg'])
            return _Proc(), [], 0, None
        with mock.patch.object(hls.hls_transcoder, 'start_hls_session', side_effect=fake) as start, \
                mock.patch.object(state, 'terminate_ffmpeg_safely'):
            res = self.client.get(f'/hls/{self.sid}/seg_00200.ts')
            self.assertEqual(res.status_code, 200)
            start.assert_called_once()
            res.close()
        self.assertEqual(state.HLS_SESSIONS[self.sid]['current_seg_base'], 200)

    def test_status_keeps_session_when_ffmpeg_finished(self):
        proc = _Proc()
        proc.poll = lambda: 0
        state.HLS_SESSIONS[self.sid]['process'] = proc
        data = self.client.get(f'/api/hls/status?sid={self.sid}').get_json()
        self.assertTrue(data['session'])
        self.assertFalse(data['alive'])


if __name__ == '__main__':
    unittest.main()
