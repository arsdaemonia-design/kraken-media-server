import { defineConfig } from 'astro/config';

// En GitHub Pages un repositorio se publica en /nombre-del-repo/.
// `npm run publicar` pone SITE y BASE; en local no hacen falta.
export default defineConfig({
  site: process.env.SITE || 'http://localhost:4321',
  base: process.env.BASE || '/',
  devToolbar: { enabled: false },
});
