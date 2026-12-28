import { build } from '../../flasher/node_modules/esbuild/lib/main.js'
import { readFile, writeFile, mkdir } from 'node:fs/promises'
import { fileURLToPath } from 'node:url'
const root = new URL('.', import.meta.url)
const out = new URL('../../.local/', root)
const template = await readFile(new URL('lab.html', root), 'utf8')
const bundle = await build({
  entryPoints: [fileURLToPath(new URL('lab.mjs', root))],
  bundle: true,
  format: 'iife',
  platform: 'browser',
  target: 'chrome110',
  write: false,
})
await mkdir(out, { recursive: true })
await writeFile(
  new URL('Muse-Wake-Lab.html', out),
  template.replace('/*LAB*/', () => bundle.outputFiles[0].text),
)
