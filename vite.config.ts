import tailwindcss from '@tailwindcss/vite';
import react from '@vitejs/plugin-react';
import fs from 'node:fs';
import path from 'node:path';
import { defineConfig, type Plugin } from 'vite';

// The data files (best.json, status.json, best.md, llms.txt) are written into docs/ by build.py,
// twice a day. docs/ is also what GitHub Pages serves, so the app is built INTO docs/ next to them
// and must never empty that folder. In dev, the same files are served from docs/ as they are.
const DATA_FILES = ['best.json', 'status.json', 'best.md', 'llms.txt', 'robots.txt', 'og.png'];

function serveDataFromDocs(): Plugin {
  return {
    name: 'serve-data-from-docs',
    apply: 'serve',
    configureServer(server) {
      server.middlewares.use((req, res, next) => {
        const name = (req.url ?? '').split('?')[0].replace(/^\//, '');
        if (!DATA_FILES.includes(name)) return next();
        const file = path.resolve(import.meta.dirname, 'docs', name);
        if (!fs.existsSync(file)) return next();
        res.setHeader('Cache-Control', 'no-store');
        if (name.endsWith('.json')) res.setHeader('Content-Type', 'application/json');
        fs.createReadStream(file).pipe(res);
      });
    },
  };
}

export default defineConfig({
  plugins: [react(), tailwindcss(), serveDataFromDocs()],
  publicDir: false,
  build: {
    outDir: 'docs',
    emptyOutDir: false, // docs/ holds the live data files and CNAME
  },
});
