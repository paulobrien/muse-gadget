import { ESPLoader, Transport } from 'esptool-js'
import { isSdkToken, sendSdkToken } from '../sdk/web-flasher/sdk-token.js'
import { readGadgetVersion } from '../sdk/web-flasher/version-read.js'
import profiles from 'muse-profiles'
import { session, Stop, BackupHeld, restartGadget } from './installer.js'
import { avatarSetup } from './avatars.js'

const $ = id => document.getElementById(id)
// Changing board reloads the page so no approval, port or backup can
// carry over. Never select a board from the shared USB VID/PID.
const requested = new URLSearchParams(location.search).get('board') ?? 's3-18'
const available = Object.hasOwn(profiles, requested)
const manifest = profiles[available ? requested : 's3-18']
const round = manifest.board === 's3-175c'
const dongle = manifest.board === 'pocket-dongle-s3'
const specialMode = ['#reinstall', '#verify', '#avatars', '#wake', '#voice-notes'].includes(location.hash)
const expectedBoard = 'Waveshare ESP32-S3-Touch-AMOLED-' + (round ? '1.75C' : '1.8')
const models = document.querySelectorAll('.model[data-board]')
for (const model of models) {
  const id = model.dataset.board
  if (!Object.hasOwn(profiles, id)) continue
  model.hidden = false
  model.setAttribute('aria-pressed', String(id === requested))
  model.onclick = () => {
    if (id !== requested) location.assign('?board=' + id + (id === 'pocket-dongle-s3' || dongle ? '' : location.hash))
  }
}
$('revision').checked = false
if (round) {
  const image = document.querySelector('aside img')
  image.src = 'device.svg#round'
  image.alt = 'Illustration of the round Waveshare AMOLED 1.75C'
  document.querySelector('.spec strong').textContent = 'Waveshare S3-175C'
  document.querySelector('.spec span').textContent = '466 × 466 AMOLED · 32 MiB flash'
  $('target').textContent = 'S3-175C'
  $('marking').textContent = 'My board is the round 1.75C with 32 MiB flash.'
  $('pairedModel').textContent = '1.75C'
  for (const label of document.querySelectorAll('.capacity')) label.textContent = '32'
  $('preview').querySelector('strong').textContent = '1.75C preview · Hold with both buttons on the right'
  if (manifest.guardedTerminationMa === 25) {
    $('preview').append(' On matching 4.10 V / 200 mA boards, this firmware enables the existing 25 mA charge cutoff. It can persist after rollback. Check battery compatibility before installing.')
  }
}
if (dongle) {
  const image = document.querySelector('aside img')
  image.src = 'screen-home.png'
  image.alt = 'Example Home Link screen with local network information'
  document.querySelector('aside').classList.add('dongle')
  document.querySelector('.spec strong').textContent = 'Pocket-Dongle-S3'
  document.querySelector('.spec span').textContent = '160 \u00d7 80 LCD \u00b7 16 MiB flash'
  $('kind').textContent = 'Home Link'
  $('target').textContent = 'Pocket-Dongle-S3'
  $('profile').textContent = 'Home Link'
  $('avatars').hidden = $('afterPair').hidden = true
  $('marking').textContent = 'My USB stick is the Pocket-Dongle-S3 0.96\u2033 with 16 MiB flash and 8 MiB PSRAM.'
  $('preview').querySelector('strong').textContent = 'Experimental Home Link'
  $('preview').querySelector('a').previousSibling.textContent =
    ' \u00b7 Connects Muse to your home network. For a first install, unplug the dongle, hold BOOT, plug it in and release BOOT. Use desktop Chrome or Edge and your '
  $('scope').textContent = 'This writes Home Link firmware, the partition table, slot selection, radio data and bootloader. Other data may become inaccessible. Keep your full backup.'
  $('pair').textContent = 'In Muse, allow community devices and add a gadget. Press BOOT once to confirm pairing on the dongle, then choose Wi-Fi in Muse.'
}
const supported = window.isSecureContext && navigator.serial && window.showDirectoryPicker
const settingsOnly = manifest.channel === 'settings-only'
const reinstallOnly = !dongle && !settingsOnly && location.hash === '#reinstall'
const readOnly = !dongle && !settingsOnly && location.hash === '#verify'
let board, port, loader, controller, busy = false, lost = false
let appOnly = false, factory = false
const normal = Object.fromEntries(['installTitle','scope','consent','write'].map(id => [id, $(id).textContent]))
const silent = { clean() {}, write() {}, writeLine() {} }
const preview = manifest.channel === 'community-preview'
$('version').textContent = (reinstallOnly ? 'App-only test · ' : preview ? 'Public preview · ' : 'Local test build · ') + manifest.version
$('preview').hidden = !preview
$('build').textContent = manifest.version
if (dongle) $('version').textContent = 'Home Link \u00b7 USB preview \u00b7 ' + manifest.version
if (settingsOnly) {
  $('version').textContent = 'Local USB settings · No firmware installation'
  $('revision').closest('label').hidden = $('connect').hidden = $('connect').nextElementSibling.hidden = true
  $('avatars').textContent = 'Open gadget settings →'
  $('leave').textContent = 'Choose a different board'
}
if (readOnly) {
  $('version').textContent = 'Read-only USB check · ' + manifest.version
  $('avatars').hidden = true
  document.querySelector('[data-step="0"] h1').textContent = 'Read-only USB check'
  document.querySelector('[data-step="0"] p').textContent = 'Read settings and voice storage twice and compare full flash checksums. This restarts the board without writing firmware.'
  $('connect').textContent = 'Connect and check'
}

function show(step) {
  document.querySelector('ol').hidden = step === 4 || readOnly || settingsOnly
  $('held').hidden = step !== 'held'
  const current = step === 'held' ? 1 : step
  document.querySelectorAll('[data-step]').forEach(el => { el.hidden = Number(el.dataset.step) !== step })
  document.querySelectorAll('li').forEach((el, i) => {
    if (current === i) el.setAttribute('aria-current', 'step')
    else el.removeAttribute('aria-current')
    el.classList.toggle('past', i < current)
  })
  $('error').hidden = true
  $('confirm').checked = false
  $('clearDemo').checked = false
  $('token').value = ''
}
function warn(message) {
  $('error').textContent = message
  $('error').hidden = false
}
function buttons() {
  for (const model of models) model.disabled = busy || !Object.hasOwn(profiles, model.dataset.board)
  $('avatars').disabled = $('afterPair').disabled = busy || !available || dongle || !navigator.serial
  for (const id of ['save','reuse','send','done','exit','revision','confirm','clearDemo','token','retry']) $(id).disabled = busy
  $('cancel').disabled = busy && !controller
  $('connect').disabled = (dongle && specialMode) || settingsOnly || busy || !available || !supported || !$('revision').checked
  $('write').disabled = busy || !$('confirm').checked || (factory && !$('clearDemo').checked) || board?.state !== 'saved'
}
function progress(text, fraction) {
  $('activity').hidden = false
  $('status').textContent = text
  $('pct').textContent = fraction == null ? '' : Math.floor(fraction * 100) + '%'
  const bar = document.querySelector('progress')
  if (fraction == null) bar.removeAttribute('value')
  else bar.value = fraction
}
async function close(reset) {
  let restarted = false
  if (loader && reset && !lost && loader.chip) {
    try { await restartGadget(loader); restarted = true } catch {}
  }
  if (loader) await loader.transport.disconnect().catch(() => {})
  loader = board = null
  return restarted
}
async function run(task) {
  if (busy) return
  busy = true
  buttons()
  $('error').hidden = true
  try {
    await task()
    if (lost && board) throw new Stop('USB disconnected. Reconnect the gadget and start again.')
  } catch (e) {
    const writing = board?.state === 'writing'
    if (e.name === 'AbortError' && !controller && !lost && board?.state === 'connected') return
    const cancelled = ['NotFoundError','AbortError'].includes(e.name) && !lost && !writing
    await close(!writing)
    port = null
    if (e instanceof BackupHeld) {
      $('holdReason').textContent = e.message
      show('held')
      return
    }
    show(0)
    if (!cancelled) warn(writing ? (e instanceof Stop ? e.message : 'Installation interrupted. Keep your backup. Reconnect in BOOT mode and follow USB help below.') :
      e instanceof Stop ? e.message : 'Could not finish the USB operation. Check your cable, close other serial apps and try again.')
  } finally {
    controller = null
    busy = false
    $('activity').hidden = true
    buttons()
  }
}
$('revision').onchange = $('confirm').onchange = $('clearDemo').onchange = buttons
$('connect').onclick = () => run(async () => {
  if (settingsOnly || (dongle && specialMode)) return
  lost = false
  port = await navigator.serial.requestPort()
  progress('Checking chip and flash…')
  loader = new ESPLoader({ transport: new Transport(port), baudrate: 115200, terminal: silent })
  board = session(loader, manifest, { reinstallOnly, readOnly })
  await board.inspect()
  if (readOnly) {
    await board.verifyOnly(stage => progress('Reading ' + stage + '…'))
    await close(true)
    await checkBoot()
    return
  }
  show(1)
})
$('save').onclick = () => run(async () => {
  const folder = await window.showDirectoryPicker({ mode: 'readwrite' })
  controller = new AbortController()
  buttons()
  progress('Reading flash…', 0)
  review(await board.backup(folder, fraction =>
    progress(fraction === 1 ? 'Verifying backup…' : 'Reading flash…', fraction), controller.signal))
})
$('back').onclick = () => show(0)
$('reuse').hidden = !window.showOpenFilePicker
$('reuse').onclick = () => run(async () => {
  const [handle] = await window.showOpenFilePicker()
  progress('Comparing the backup with this gadget…')
  const result = await board.reuse(handle)
  if (!result) return warn('This backup differs from the current flash. Save a new backup under a different name.')
  review(result)
})
function review({ hash, filename, matched, appOnly: keep, factory: demo }) {
  factory = !!demo
  $('demoConsent').hidden = !factory
  $('filename').textContent = filename
  appOnly = keep
  $('hash').textContent = hash
  $('installTitle').textContent = keep ? 'Reinstall app only' : normal.installTitle
  $('scope').textContent = keep ? 'Only the current application will be rewritten. The installer will compare your note and settings with the backup before restarting.' : normal.scope
  $('consent').textContent = keep ? 'Reinstall the identical app and keep my saved note.' : normal.consent
  $('write').textContent = keep ? 'Reinstall app only' : normal.write
  $('layout').textContent = keep ? 'Saved voice note detected. The installed firmware matches this build exactly.' : matched ?
    'The partition table matches. This installer leaves the settings partition untouched. Check your pairing after restart.' :
    'The existing layout differs. Treat this as a first install. You may need to pair again.'
  if (factory) $('layout').textContent = 'Original 1.75C demo detected. Its assets occupy the space Muse needs for avatar files and voice notes. Cancel to keep the factory demo.'
  show(2)
}
$('cancel').onclick = $('exit').onclick = () => {
  if (controller) return controller.abort()
  run(async () => { await close(true); port = null; show(0) })
}
// Only retry static reads before verification. Never replay a USB operation.
async function fetchImage(path) {
  for (let attempt = 0; attempt < 3; attempt++) {
    if (attempt) await new Promise(resolve => setTimeout(resolve, attempt * 1000))
    try {
      const response = await fetch(path, { cache: 'no-store', redirect: 'error', signal: AbortSignal.timeout(45000) })
      if (response.ok) return new Uint8Array(await response.arrayBuffer())
      if (response.status < 500) break
    } catch (error) {
      if (!(error instanceof TypeError) && error.name !== 'TimeoutError') throw error
    }
  }
  throw new Stop('Firmware download failed. Nothing was written. Keep your backup, reconnect and try again.')
}
$('write').onclick = () => run(async () => {
  progress('Checking firmware and board…')
  await board.install(manifest, fetchImage, $('confirm').checked && (factory ? $('clearDemo').checked && 'factory-175c' : appOnly ? 'app-only' : true),
  f => progress(f === 1 ? 'Checking written data…' : 'Writing firmware…', f),
  stage => progress('Checking ' + stage + ' before restart…'))
  $('preserved').hidden = !appOnly
  await close(true)
  await checkBoot()
})
async function checkBoot() {
  progress('Checking the running version…')
  const result = await readGadgetVersion(port).catch(() => null)
  const booted = result?.version === manifest.version
  $('result').textContent = booted ? 'Your gadget is ready' : 'Flash verified'
  $('reset').textContent = booted ? 'The gadget started firmware ' + manifest.version + '.' :
    'The written data matches, but the running version is unconfirmed. Reconnect the same gadget and check again before pairing.'
  $('retry').hidden = booted
  $('setup').hidden = readOnly || !booted
  if (readOnly) {
    $('result').textContent = 'Read-only checks passed'
    $('preserved').hidden = false
    $('preserved').textContent = 'Settings, voice storage and full flash checksums matched on both reads. No flash writes were requested.'
    if (!booted) $('reset').textContent = 'Running version unconfirmed. Reconnect the gadget and check again.'
  }
  show(3)
}
$('retry').onclick = () => run(async () => {
  try { port = await navigator.serial.requestPort() } catch { return }
  await checkBoot()
})
$('send').onclick = async () => {
  const token = $('token').value.trim()
  $('token').value = ''
  if (!isSdkToken(token)) return warn('Check the format of your SDK token.')
  await run(async () => {
    progress('Waiting for the gadget…')
    try {
      await sendSdkToken(port, token)
      if (dongle) {
        $('pair').textContent = 'Token saved. Add a community gadget in Muse and press BOOT once when asked to confirm. Choose Wi-Fi in Muse. Once connected, press BOOT to change screens or twice to rotate.'
        return
      }
      $('pair').textContent = 'Token saved. Allow community devices in Muse, add your gadget and follow the Wi-Fi prompts.'
    } catch {
      warn('No confirmation. Check the gadget has started and is still connected to this port, then enter the token again.')
    }
  })
}
$('done').onclick = () => location.reload()
navigator.serial?.addEventListener('disconnect', event => {
  if (event.target !== port || !board) return
  lost = true
  controller?.abort()
  if (!busy) run(async () => { throw new Stop('USB disconnected. Reconnect the gadget and start again.') })
})
window.addEventListener('beforeunload', event => {
  if (busy || board) { event.preventDefault(); event.returnValue = true }
})
if (!dongle) avatarSetup(() => show(4), () => show(0), expectedBoard)
show(0)
buttons()
if (!dongle && location.hash === '#avatars' && navigator.serial) $('avatars').click()
if (!dongle && ['#wake', '#voice-notes'].includes(location.hash) && available && navigator.serial) {
  $('avatars').click()
  const section = $(location.hash.slice(1))
  section.open = true
  section.scrollIntoView({ block: 'start' })
}
if (!available) warn('This board is unavailable. Select a supported model above.')
else if (dongle && specialMode) {
  warn('That shortcut only works with a Waveshare voice gadget. Select a Waveshare model or return to the Home Link installer.')
  const link = document.createElement('a')
  link.href = '?board=pocket-dongle-s3'
  link.textContent = ' Open Home Link'
  $('error').append(link)
}
else if (!supported) warn('Use desktop Chrome or Edge on localhost or HTTPS for Web Serial and local backup access.')
