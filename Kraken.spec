# -*- mode: python ; coding: utf-8 -*-
import os
import sys

base_datas = [
    ('templates', 'templates'),
    ('assets', 'assets'),
    ('static', 'static'),
    ('routes', 'routes'),
    ('services', 'services'),
    ('sw.js', '.'),
    ('config.py', '.'),
    ('state.py', '.'),
    ('utils.py', '.'),
    ('app.py', '.'),
    ('app_offline.py', '.'),
    ('alexa_handlers.py', '.'),
]

platform_binaries = []
if sys.platform == 'win32':
    for bin_name in ('ffmpeg.exe', 'ffprobe.exe', 'deno.exe', 'cloudflared-windows-amd64.exe'):
        if os.path.exists(bin_name):
            base_datas.append((bin_name, '.'))
else:
    for bin_name in ('ffmpeg', 'ffprobe', 'deno', 'cloudflared'):
        if os.path.exists(bin_name):
            platform_binaries.append((bin_name, '.'))

a = Analysis(
    ['app.py'],
    pathex=[],
    binaries=platform_binaries,
    datas=base_datas,
    hiddenimports=[
        'mutagen', 'mutagen.easyid3', 'mutagen.id3', 'mutagen.mp3', 'mutagen.mp4',
        'mutagen.flac', 'mutagen.oggvorbis', 'mutagen.wave',
        'waitress',
        'services.genre_engine', 'services.search_engine',
        'services.party_mode', 'services.video_tagger', 'services.audio_analyzer',
        'services.lastfm', 'services.duplicates', 'services.subtitles',
        'services.hls_transcoder', 'services.media_analyzer', 'services.metadata',
        'services.offline_template', 'services.podcasts', 'services.nfo_reader',
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='Kraken',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=(sys.platform == 'win32'),
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
_EXCLUDED_ASSET_BASES = {'poemario.jpg', 'krakenicon.png', '.ds_store'}

def _keep_spec_data(entry):
    dest_norm = str(entry[0] or '').replace('\\', '/').lower()
    base = os.path.basename(dest_norm)
    if base in _EXCLUDED_ASSET_BASES:
        return False
    if base.endswith(('.af', '.ico')):
        return False
    return True

a.datas = [d for d in a.datas if _keep_spec_data(d)]

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=(sys.platform == 'win32'),
    upx_exclude=[],
    name='Kraken',
)
