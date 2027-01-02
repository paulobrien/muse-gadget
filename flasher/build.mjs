import { build } from 'esbuild'
import { mkdir, readFile, writeFile, copyFile, readdir, unlink } from 'node:fs/promises'
import { createHash } from 'node:crypto'
import { resolve } from 'node:path'

const preview = process.argv.includes('--public')
const settings = process.argv.includes('--settings')
if (settings && preview) throw Error('Settings are local only')
const stage = preview ? '.stage/preview' : '.stage'
const out = settings ? stage + '/settings' : preview ? stage + '/site' : 'dist'
const amoled = ['s3-18', 's3-175c']
const expected = preview ? [...amoled, 'pocket-dongle-s3'] : settings ? amoled : ['s3-18']
const profilePath = settings ? out + '/profiles.json' : stage + '/profiles.json'
if (settings) {
  await mkdir(out, { recursive: true })
  await writeFile(profilePath, JSON.stringify(Object.fromEntries(expected.map(board =>
    [board, { board, channel:'settings-only', version:'USB settings', parts:[] }]))))
}
const profiles = JSON.parse(await readFile(profilePath, 'utf8'))
if (Object.keys(profiles).length !== expected.length || expected.some(id =>
    profiles[id]?.board !== id || profiles[id].channel !== (settings ? 'settings-only' : preview ? 'community-preview' : 'local-test')))
  throw Error('Wrong manifest channel or board')
await mkdir(out, { recursive: true })
for (const name of await readdir(out)) {
  if (/^[a-f0-9]{64}\.bin$/.test(name)) await unlink(out + '/' + name)
}
if (preview) {
  for (const board of amoled) await copyFile(stage + '/' + board + '.ota', out + '/' + board + '.ota')
}
for (const part of Object.values(profiles).flatMap(profile => profile.parts)) {
  if (!/^[a-f0-9]{64}\.bin$/.test(part.path)) throw Error('Unexpected image name')
  const data = await readFile(stage + '/' + part.path)
  if (data.length !== part.size || createHash('sha256').update(data).digest('hex') !== part.sha256)
    throw Error('Staged firmware changed')
  await writeFile(out + '/' + part.path, data)
}
await build({ entryPoints: ['app.js'], bundle: true, platform: 'browser', format: 'esm',
  alias: { 'muse-profiles': resolve(profilePath) },
  outfile: out + '/installer.js', target: 'chrome110', legalComments: 'inline' })
for (const path of ['index.html','style.css','device.svg','redeem.js','theme.js','screen-home.png','pds.css']) await copyFile(path, out + '/' + path)
const deps = ['pds-LICENSE.txt','../sdk/LICENSE','node_modules/esptool-js/LICENSE','node_modules/pako/LICENSE',
  'node_modules/atob-lite/LICENSE.md','node_modules/@noble/hashes/LICENSE',
  '../sdk/web-flasher/vendor/esp-web-tools/LICENSE-GPL-2.0']
let notices = 'Community test build. Includes Muse SDK and Espressif tooling.\n'
for (const path of deps) notices += '\n' + path + '\n' + await readFile(path, 'utf8') + '\n'
await writeFile(out + '/notices.txt', notices)
