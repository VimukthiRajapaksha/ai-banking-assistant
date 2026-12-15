// Fails the build if the development-only fake sign-in (src/dev/) is in the built files.
// It signs in as a demo person with an UNSIGNED token, so it must never ship.
import { readdir, readFile } from 'node:fs/promises';
import { extname, join } from 'node:path';

const ROOT = join(import.meta.dirname, '..', 'dist');
const FORBIDDEN = ['Development sign-in', 'dev-owner-', 'dev-officer', 'lending-dev-persona', 'FakeSessionProvider', 'VITE_DEV_FAKE_AUTH'];

let found = [];
for (const entry of await readdir(ROOT, { recursive: true, withFileTypes: true })) {
  if (!entry.isFile() || !['.js', '.html', '.css', '.map'].includes(extname(entry.name))) continue;
  const text = await readFile(join(entry.parentPath, entry.name), 'utf8');
  for (const word of FORBIDDEN) if (text.includes(word)) found.push(`${entry.name}: ${word}`);
}
if (found.length > 0) {
  console.error(`The build contains development-only code:\n  ${found.join('\n  ')}`);
  process.exit(1);
}
console.log('dist/ holds no development-only code.');
