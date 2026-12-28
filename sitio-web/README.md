# Sitio web de Kraken

Página de presentación hecha con Astro, GSAP y Three.js. No incluye música, películas ni letras reales: los títulos, artistas, versos y dibujos de las capturas son inventados.

```bash
npm install
npm run dev       # http://localhost:4321 mientras editas
npm run build     # deja el sitio listo en dist/
npm run preview   # prueba dist/ en http://localhost:4321
```

| Qué cambiar | Dónde |
| :--- | :--- |
| Versión, enlaces, descarga y donaciones | `src/sitio.js` |
| Textos | `src/components/` |
| Colores (los de la app) y tipografía | principio de `src/styles/sitio.css` |
| Kraken en 3D (cada fila de `ARMS` es un brazo) | `src/scripts/kraken.js` |
| Capturas | `src/assets/capturas/` (mismo nombre de archivo) |
| Pantalla que sujeta el kraken | `public/pantalla.webp` |

## Publicarlo
`npm run publicar` deja el sitio en `docs/`. GitHub Pages muestra esa carpeta de la rama `main` en https://arsdaemonia-design.github.io/kraken-media-server/. No subas capturas de tu biblioteca real ni direcciones IP de tu casa.
