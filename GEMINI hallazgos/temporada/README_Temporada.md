# Kraken Media Server — Paquete de Diseño y Contenido de Temporada

Todos los archivos de esta carpeta son **código de muestra autocontenido** (no modifican nada del servidor todavía).

## Qué incluye esta carpeta
- `snowflake_frost.svg` — Copo geométrico minimalista en trazo fino azul hielo + centro esmeralda.
- `kraken_winter_hat.svg` — Detalle invernal neón/frost para posar en el logo `KRAKΞN`.
- `seasonal.css` — Estilos OLED para Invierno y Halloween (con desactivación automática en `body.tv-mode` y `prefers-reduced-motion`).
- `seasonal.js` — Motor ligero que detecta el mes automáticamente (`auto` / `winter` / `halloween` / `off`) e inyecta las micro-partículas solo en el Top Bar y en el Login.
- `preview_temporada.html` — Ábrelo con doble clic en tu navegador para ver la marquesina animada y alternar entre Invierno, Halloween y Normal.
- `seasonal_curated_rows.py` — Lógica Python para generar automáticamente un estante de **Películas de Temporada** y otro de **Música de Temporada** usando tu catálogo local (con semilla diaria y compatibilidad con Modo Niños).

## Cómo conectarlo cuando decidas integrarlo
1. **Frontend Web (`templates/index.html`):**
   - Copiar `seasonal.css` a `assets/css/` y `seasonal.js` a `assets/js/`.
   - Incluir `<link rel="stylesheet" href="/assets/css/seasonal.css">` y `<script src="/assets/js/seasonal.js" defer></script>`.
   - Añadir un selector en Ajustes que guarde `localStorage.setItem('kraken_seasonal', valor)` y llame a `window.applyKrakenSeasonTheme(valor)`.
2. **Backend (`services/seasonal.py` + ruta `GET /api/seasonal/rows`):**
   - Llamar a `build_seasonal_video_row(...)` pasando `kid_safe_fn=is_kid_safe_video` si el usuario tiene Modo Niños activo.
   - Consumir ese mismo JSON desde Web, Android TV (`KrakenTV`) y Roku (`KrakenRoku`) para pintar la fila de temporada sin partículas pesadas en TV.
