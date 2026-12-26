# Kraken Media Server — Dinamic Music (Smart Mixes + Filas Intercaladas)

## La idea: lo mejor de dos mundos
En vez de borrar tu biblioteca `A–Z` (que es súper práctica cuando buscas un disco o artista en orden), la estrategia de **filas intercaladas (*Interleaved Feed*)** mantiene tu grid `A–Z` intacto e inyecta estantes horizontales dinámicos conforme haces scroll:

```text
[ Estante superior: Recién agregadas ]                 ← 100% fresco
────────────────────────────────────────────────────
[ Tarjetas A–Z: 1 a 20 (ej. A – C) ]                   ← Tu biblioteca ordenada
────────────────────────────────────────────────────
[ Estante intercalado: En repetición (últimos 30 días) ]
────────────────────────────────────────────────────
[ Tarjetas A–Z: 21 a 40 (ej. D – G) ]
────────────────────────────────────────────────────
[ Estante intercalado: Hace mucho que no escuchas ]    ← Revive joyas olvidadas
────────────────────────────────────────────────────
[ Tarjetas A–Z: 41 a 60 (ej. H – L) ]
────────────────────────────────────────────────────
[ Estante intercalado: En tu biblioteca, aún sin escuchar ] ← Semilla diaria
```

## Por qué se siente vivo (como Spotify) sin depender de APIs externas
1. **Semilla diaria (`YYYY-MM-DD`):** `seededShuffle()` genera un orden nuevo cada mañana, pero estable durante todo el día (no cambia al recargar ni marea al usuario).
2. **Rotación por hora del día:** Mañana (*Arranque*), Tarde (*Enfoque*) y Noche (*Chill & Acústico*) cambian automáticamente qué mix aparece primero.
3. **Aprovecha datos que Kraken ya tiene en SQLite:** `play_count`, `last_played`, `date_added`, `genre`, `artist` y favoritos.
4. **Cero fricción al buscar o filtrar:** Si el usuario escribe en el buscador o elige un filtro específico, el intercalado se apaga automáticamente y muestra solo el resultado limpio.

## Cómo conectarlo con `assets/js/library-render.js` cuando decidas integrarlo
1. Copiar `dynamic_music_engine.js` a `assets/js/` y cargarlo en `templates/index.html` antes de `library-render.js`.
2. Dentro del renderizado de Audio en `library-render.js` (solo cuando no haya búsqueda activa ni filtro de carpeta):
   ```js
   const shelves = window.KrakenDynamicMusic.buildDynamicMusicShelves(audioTracks, {
       favoritesSet: window.userFavoritesSet
   });
   const feed = window.KrakenDynamicMusic.buildInterleavedMusicFeed(sortedAZTracks, shelves, {
       chunkSize: 20,        // 1 fila dinámica cada 20 tarjetas A–Z
       leadShelvesCount: 1   // 1 estante arriba antes de empezar la A
   });
   ```
3. Recorrer `feed`:
   - Si `block.type === 'grid_chunk'` → pintas tu grid normal con `block.items`.
   - Si `block.type === 'shelf'` → insertas `renderInlineShelfHtml(block.shelf, getCoverUrl)` y conectas el botón `▶ Reproducir mix` a `playerQueue = block.shelf.items`.
4. En **Android TV y Roku**, el mismo concepto funciona perfecto porque ya usan `RecyclerView` con múltiples tipos de celda (`TvGridCell`) donde puedes insertar un `MusicShelfStrip` cada N filas.
