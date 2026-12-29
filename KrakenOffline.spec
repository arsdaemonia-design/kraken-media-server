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
    ('alexa_handlers.py', '.'),
]

platform_binaries = []
if sys.platform == 'win32':
    for bin_name in ('ffmpeg.exe', 'ffprobe.exe', 'deno.exe', 'cloudflared-windows-amd64.exe'):
        if os.path.exists(bin_name):
            base_datas.append((bin_name, '.'))
    app_icon = r'assets\kraken-512.ico'
else:
    for bin_name in ('ffmpeg', 'ffprobe', 'deno', 'cloudflared'):
        if os.path.exists(bin_name):
            platform_binaries.append((bin_name, '.'))
    app_icon = 'assets/kraken.icns' if os.path.exists('assets/kraken.icns') else 'assets/kraken-512.png'

try:
    from PyInstaller.utils.hooks import collect_data_files
    base_datas += collect_data_files('yt_dlp_ejs')
except Exception:
    pass

a = Analysis(
    ['app_offline.py'],
    pathex=[],
    binaries=platform_binaries,
    datas=base_datas,
    hiddenimports=[
        'flask', 'flask_compress', 'flask_ask_sdk',
        'yt_dlp', 'yt_dlp.YoutubeDL', 'yt_dlp_ejs',
        'mutagen', 'mutagen.easyid3', 'mutagen.id3', 'mutagen.mp3', 'mutagen.mp4',
        'mutagen.flac', 'mutagen.oggvorbis', 'mutagen.wave',
        'PIL', 'PIL.Image',
        'requests', 'urllib3', 'urllib3.exceptions',
        'langdetect', 'langdetect.lang_detect_exception',
        'librosa', 'numpy',
        'ask_sdk_core', 'ask_sdk_core.skill_builder', 'ask_sdk_core.dispatch_components', 'ask_sdk_core.utils',
        'io', 'collections',
        'webview',
        'waitress',
        'send2trash',
        'services.genre_engine', 'services.ytdlp_support',
        'services.search_engine',
        'services.party_mode',
        'services.video_tagger',
        'services.audio_analyzer',
        'services.lastfm',
        'services.duplicates',
        'services.trash',
        'services.subtitles',
        'services.hls_transcoder',
        'services.media_analyzer',
        'services.metadata',
        'services.offline_template',
        'services.podcasts',
        'services.nfo_reader',
        'services.seasonal',
        'services.artist_metadata',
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
    name='KrakenOffline',
    icon=app_icon,
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=(sys.platform == 'win32'),
    console=False,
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
    name='KrakenOffline',
)

if sys.platform == 'darwin':
    app = BUNDLE(
        coll,
        name='Kraken Media Server.app',
        icon=app_icon,
        bundle_identifier='com.kraken.mediaserver',
        info_plist={
            'CFBundleDisplayName': 'Kraken Media Server',
            'CFBundleName': 'Kraken Media Server',
            'CFBundleShortVersionString': '5.0.2.44.30',
            'CFBundleVersion': '5.0.2.44.30',
            'NSHighResolutionCapable': True,
            'LSMinimumSystemVersion': '11.0',
            'NSAppTransportSecurity': {'NSAllowsLocalNetworking': True},
            'NSLocalNetworkUsageDescription': 'Kraken Media Server requiere acceso a la red local para transmitir música y video a tus pantallas y dispositivos.',
            'NSMusicFolderUsageDescription': 'Kraken Media Server lee tu carpeta de Música para construir la biblioteca.',
            'NSMoviesFolderUsageDescription': 'Kraken Media Server lee tu carpeta de Películas para construir la biblioteca.',
            'NSDownloadsFolderUsageDescription': 'Kraken Media Server puede leer Descargas si eliges esa carpeta como biblioteca.',
            'NSDocumentsFolderUsageDescription': 'Kraken Media Server puede leer Documentos si eliges esa carpeta como biblioteca.',
            'NSRemovableVolumesUsageDescription': 'Kraken Media Server lee discos externos donde guardas tu biblioteca multimedia.',
            'NSNetworkVolumesUsageDescription': 'Kraken Media Server lee unidades de red (NAS) donde guardas tu biblioteca multimedia.',
        },
    )
