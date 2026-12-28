// Optional local comparison. Never included in the public installer build.
import { build } from '../../flasher/node_modules/esbuild/lib/main.js'
import { readFile, writeFile } from 'node:fs/promises'
import { fileURLToPath } from 'node:url'
import { getAssets } from './model-assets.mjs'
const root = new URL('.', import.meta.url)
const out = new URL('../../.local/', root)
const { wasm, model } = getAssets()
const template = await readFile(new URL('lab.html', root), 'utf8')
const bundle = await build({
  entryPoints: [fileURLToPath(new URL('comparison.mjs', root))],
  bundle: true,
  format: 'esm',
  platform: 'browser',
  target: 'chrome110',
  write: false,
  legalComments: 'inline',
})
const notices = await Promise.all(
  ['NOTICE', 'LICENSE', 'ORT-LICENSE'].map((name) => readFile(new URL('wake-models/' + name, out), 'utf8')),
)
const escaped = notices.join('\n').replaceAll('&', '&amp;').replaceAll('<', '&lt;')
const html = template
  .replace("script-src 'unsafe-inline'", "script-src 'unsafe-inline' 'wasm-unsafe-eval'")
  .replace('Muse · Wake word lab', 'Muse · Compare wake word detectors')
  .replace('Teach it “Hey Molly”', 'Compare “Hey Molly”')
  .replace(
    'Use the same microphone throughout.',
    'Both detectors use the same takes. Only this page sees the results.',
  )
  .replace('Wait for “Speak now” before you start.', 'Loading the speech model locally…')
  .replace('<button id="record"', '<button disabled id="record"')
  .replace(
    '<div id="status"',
    `<div id="results" hidden aria-live="polite"><div class="row">
 <div>Original matcher<strong id="original"></strong></div>
 <div>Few-shot model<strong id="learned"></strong></div></div></div><div id="status"`,
  )
  .replace(
    '</style>',
    `#results .row{margin-top:16px;align-items:stretch}
 #results .row div{flex:1;padding:14px;border-radius:14px;background:#f1efff;color:#504583;font-size:14px}
 #results strong{display:block;font-size:21px;color:#232044}details{margin-top:12px;font-size:13px;color:#586078}pre{white-space:pre-wrap;overflow-wrap:anywhere}</style>`,
  )
  .replace(
    '</main>',
    () =>
      '<details><summary>Local model and software licences</summary><pre>' +
      escaped +
      '</pre></details></main>',
  )
  .replace(
    '<script>/*LAB*/</script>',
    () =>
      '<script type="application/octet-stream" id="model">' +
      model.toString('base64') +
      '</script><script type="application/octet-stream" id="runtime">' +
      wasm.toString('base64') +
      '</script><script type="module">' +
      bundle.outputFiles[0].text +
      '</script>',
  )
await writeFile(new URL('Muse-Few-Shot.html', out), html)
