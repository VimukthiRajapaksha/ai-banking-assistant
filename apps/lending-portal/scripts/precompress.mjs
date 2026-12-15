// Writes a .br and a .gz copy beside every text file in dist/, for server.mjs
// to send to browsers that accept them.
//
// At build time rather than per request: brotli at its highest quality is too
// slow to run on every response, and the container's filesystem is read-only,
// so the server could not cache what it compressed anyway. The main bundle
// goes from about 2.1 MB to about 620 KB.
import { readdir, readFile, writeFile } from 'node:fs/promises';
import { extname, join } from 'node:path';
import { brotliCompressSync, constants, gzipSync } from 'node:zlib';

const ROOT = join(import.meta.dirname, '..', 'dist');
// Images are already compressed; compressing them again only costs bytes.
const TEXT = new Set(['.html', '.js', '.css', '.json', '.svg', '.map']);

for (const entry of await readdir(ROOT, { recursive: true, withFileTypes: true })) {
  // config.js is rewritten per environment (copied over dist/config.js), so it must never have a stale compressed twin.
  if (!entry.isFile() || !TEXT.has(extname(entry.name)) || entry.name === 'config.js') continue;
  const path = join(entry.parentPath, entry.name);
  const body = await readFile(path);
  await writeFile(`${path}.br`, brotliCompressSync(body, {
    params: {
      [constants.BROTLI_PARAM_QUALITY]: constants.BROTLI_MAX_QUALITY,
      [constants.BROTLI_PARAM_SIZE_HINT]: body.length,
    },
  }));
  await writeFile(`${path}.gz`, gzipSync(body, { level: 9 }));
}
