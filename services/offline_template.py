import re

APP_VERSION = "5.0.2"
OFFLINE_VERSION = "5.0.2.44.24"
OFFLINE_LIMIT = 500
GITHUB_REPO = "arsdaemonia-design/kraken-media-server"


def inject_offline_template(template: str) -> str:
    """Inyecta variables, vista Offline Files, botones y Service Worker en index.html de forma idempotente."""
    if not template or 'id="view-offline"' in template:
        return template

    # 1. Viewport & JS Variables
    template = re.sub(
        r'(<meta name=\"viewport\"[^>]+>)',
        r'\1\n<script>const APP_VERSION="' + APP_VERSION + '"; window.OFFLINE_VERSION = window.OFFLINE_VERSION || "' + OFFLINE_VERSION + '"; const OFFLINE_LIMIT=' + str(OFFLINE_LIMIT) + '; const GITHUB_REPO="' + GITHUB_REPO + '";</script>',
        template
    )

    # 2. Body toggle
    template = re.sub(r'(<body[^>]*>)', r'\1', template)

    # 3. Sidebar Nav: Offline Files vive ahora en el Menú de Usuario (Account Drawer)
    # 4. View Offline Container
    view_offline_block = """
              <div id="view-offline" class="hidden animate-fade-in pb-32 pt-10">
                <div class="flex justify-between items-start mb-4 ml-2 gap-3 flex-wrap">
                  <div class="flex items-center gap-3 min-w-[220px]">
                    <button onclick="ver('library')" class="md:hidden shrink-0 w-10 h-10 rounded-full bg-emerald-900/30 hover:bg-emerald-900/50 border border-emerald-700/50 flex items-center justify-center transition">
                      <i class="fa-solid fa-arrow-left text-emerald-400 text-sm"></i>
                    </button>
                    <div>
                      <h2 class="text-2xl font-bold text-white">Offline Files</h2>
                      <div id="offline-version" class="text-[10px] text-emerald-400/70 tracking-widest uppercase mt-1"></div>
                    </div>
                  </div>
                  <div class="flex items-center gap-2 flex-wrap">
                    <button onclick="refreshOfflineList()" class="bg-emerald-900/30 text-emerald-400 border border-emerald-900/50 hover:bg-emerald-900/50 px-4 py-2 rounded-lg text-xs font-bold flex items-center gap-2 transition">
                      <i class="fa-solid fa-arrows-rotate"></i> Actualizar
                    </button>
                    <button onclick="updateServiceWorker()" class="bg-blue-900/30 text-blue-300 border border-blue-900/50 hover:bg-blue-900/50 px-4 py-2 rounded-lg text-xs font-bold flex items-center gap-2 transition">
                      <i class="fa-solid fa-rotate-right"></i> Actualizar SW
                    </button>
                    <button onclick="verifyOfflineIntegrity()" class="bg-amber-900/30 text-amber-300 border border-amber-800/50 hover:bg-amber-900/50 px-4 py-2 rounded-lg text-xs font-bold flex items-center gap-2 transition">
                      <i class="fa-solid fa-screwdriver-wrench"></i> Verificar archivos
                    </button>
                    <button onclick="clearOfflineCache()" class="bg-red-900/30 text-red-300 border border-red-900/50 hover:bg-red-900/50 px-4 py-2 rounded-lg text-xs font-bold flex items-center gap-2 transition">
                      <i class="fa-solid fa-trash-can"></i> Limpiar Offline
                    </button>
                  </div>
                </div>
                <div class="glass p-4 rounded-xl mb-4">
                  <div class="flex items-center justify-between flex-wrap gap-2">
                    <div class="text-xs text-emerald-300 font-bold tracking-widest uppercase">Capacidad Offline</div>
                    <div id="offline-quota-badge" class="text-xs font-bold px-2 py-1 rounded-full border border-emerald-700/50 bg-emerald-900/30">0 / 0</div>
                  </div>
                  <div class="w-full h-2 bg-black/40 rounded-full overflow-hidden mt-3">
                    <div id="offline-quota-bar" class="h-full w-0 bg-emerald-500 transition-all"></div>
                  </div>
                  <div id="offline-saver-status" class="text-[10px] text-emerald-400/60 mt-2"></div>
                </div>
                <div class="glass p-4 rounded-xl mb-4">
                  <div class="flex items-center justify-between flex-wrap gap-2 mb-2">
                    <div class="text-xs text-emerald-300 font-bold tracking-widest uppercase">Offline Playlists</div>
                    <div id="offline-playlist-count" class="text-[10px] text-emerald-400/70">0</div>
                  </div>
                  <div id="offline-playlists" class="space-y-2"></div>
                </div>
                <div class="glass p-4 rounded-xl mb-4" id="offline-list"></div>
                <div class="glass p-4 rounded-xl">
                  <div class="flex items-center justify-between flex-wrap gap-2 mb-3">
                    <div class="flex items-center gap-2">
                      <i class="fa-solid fa-bug text-amber-400 text-xs"></i>
                      <div class="text-xs text-amber-300 font-bold tracking-widest uppercase">Registro de Errores y Diagnóstico</div>
                      <span id="offline-err-count" class="text-[10px] font-bold px-2 py-0.5 rounded-full bg-amber-500/20 text-amber-300 border border-amber-500/30">0</span>
                    </div>
                    <div class="flex items-center gap-1.5 flex-wrap">
                      <button onclick="renderOfflineDiagLogs()" class="bg-white/5 hover:bg-white/10 text-zinc-200 border border-white/10 px-2.5 py-1 rounded-lg text-[11px] font-bold transition">Actualizar</button>
                      <button onclick="copyOfflineDiagLogs()" class="bg-white/5 hover:bg-white/10 text-zinc-200 border border-white/10 px-2.5 py-1 rounded-lg text-[11px] font-bold transition">Copiar</button>
                      <button onclick="syncOfflineDiagLogsNow()" class="bg-emerald-900/30 hover:bg-emerald-900/50 text-emerald-300 border border-emerald-700/50 px-2.5 py-1 rounded-lg text-[11px] font-bold transition">Enviar al servidor</button>
                      <button onclick="clearOfflineDiagLogs()" class="bg-red-900/30 hover:bg-red-900/50 text-red-300 border border-red-700/50 px-2.5 py-1 rounded-lg text-[11px] font-bold transition">Limpiar</button>
                    </div>
                  </div>
                  <pre id="offline-diag-log" class="bg-black/50 border border-white/10 rounded-xl p-3 font-mono text-[10px] leading-relaxed text-zinc-300 max-h-60 overflow-y-auto whitespace-pre-wrap break-words select-text">Sin errores registrados.</pre>
                </div>
              </div>
    """
    if re.search(r'<div id="view-stats"', template):
        template = re.sub(r'(<div id=\"view-stats\"[^>]*>)', view_offline_block + r'\n\1', template)
    else:
        template = re.sub(r'(<div id=\"view-history\"[^>]*>)', view_offline_block + r'\n\1', template)

    # 5. Botón Guardar offline móvil (solo dentro de #fp-inline-actions-card, nunca en la barra Desktop)
    mobile_offline_btn = (
        '<button onclick="toggleOfflineSave()" id="btn-offline-save" '
        'class="w-full flex items-center gap-3 px-3 py-2.5 rounded-xl text-left text-xs font-semibold text-zinc-200 hover:bg-white/10 transition" '
        'title="Guardar offline">'
        '<i class="fa-solid fa-arrow-down w-4 text-center text-emerald-400"></i>'
        '<span id="btn-offline-save-label">Guardar offline</span></button>'
    )
    if 'id="fp-btn-lyrics-action"' in template:
        template = re.sub(
            r'(<button id=\"fp-btn-lyrics-action\"[^>]*>.*?</button>)',
            r'\1\n            ' + mobile_offline_btn,
            template,
            count=1,
            flags=re.DOTALL,
        )
    else:
        template = re.sub(
            r'(<button onclick=\"toggleLyrics\(\)\"[^>]*>.*?</button>)',
            r'\1\n            ' + mobile_offline_btn,
            template,
            count=1,
            flags=re.DOTALL,
        )

    # 6. Lyrics btn Desktop
    template = re.sub(r'(id=\"btn-lyrics-bar\"[^>]*>.*?</button>)', r'\1\n            <button onclick="toggleOfflineSave()" id="btn-offline-save-desktop" class="text-zinc-400 hover:text-emerald-400 transition p-2" title="Guardar offline"><i class="fa-solid fa-arrow-down"></i></button>', template, count=1, flags=re.DOTALL)

    # 7. Offline Download Modal
    offline_modal = """
<div id="offline-batch-modal" class="fixed inset-0 z-[9998] bg-black/80 hidden flex items-center justify-center p-4 backdrop-blur-sm">
    <div class="bg-[#0f172a] p-6 rounded-2xl w-full max-w-sm border border-emerald-700 shadow-2xl">
        <div id="offline-batch-title" class="font-bold text-lg mb-1 text-emerald-400 truncate">Descargando</div>
        <div id="offline-batch-status" class="text-[11px] text-zinc-400 truncate mb-2">Preparando descarga...</div>
        <div class="flex items-center justify-between text-xs text-emerald-200 mb-2">
            <span><span id="offline-batch-count">0</span>/<span id="offline-batch-total">0</span> items</span>
            <span id="offline-batch-quota">0 / 0</span>
        </div>
        <div class="w-full h-2 bg-black/50 rounded-full overflow-hidden mb-3">
            <div id="offline-batch-bar" class="h-full w-0 bg-emerald-500 transition-all"></div>
        </div>
        <div class="text-[10px] text-zinc-500 mb-3">Progreso guardado automáticamente; si cancelas o sales, puedes retomar después.</div>
        <button onclick="cancelOfflineBatch()" class="w-full bg-red-900/40 text-red-300 border border-red-900/60 hover:bg-red-900/60 py-2 rounded-xl text-xs font-bold transition">Cancelar</button>
    </div>
</div>
"""
    template = re.sub(r'(</body>)', offline_modal + r'\n\1', template, flags=re.IGNORECASE)

    # 8. Service worker bootstrap
    init_call_with_offline = """
        initApp();
        (function() {
            const version = (typeof OFFLINE_VERSION !== 'undefined' && OFFLINE_VERSION) ? OFFLINE_VERSION : 'v2';
            const script = document.createElement('script');
            script.src = `/assets/offline.js?v=${encodeURIComponent(version)}`;
            script.onload = () => { if (typeof initOfflineBootstrap === 'function') initOfflineBootstrap(); };
            document.body.appendChild(script);
        })();
"""
    template = re.sub(r'(initApp\(\);)', init_call_with_offline, template)

    return template
