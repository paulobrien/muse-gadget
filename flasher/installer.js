import { md5 } from '@noble/hashes/legacy.js'
import { bytesToHex } from '@noble/hashes/utils.js'

import pocket from './pocket.json' with { type: 'json' }

const MiB = 1024 * 1024
const upperStart = 16 * MiB
function supported(build) {
  return (build?.board === 's3-18' && build.flash_mb === 16) ||
    (build?.board === 's3-175c' && build.flash_mb === 32) ||
    (build?.board === pocket.board && build.flash_mb === 16)
}

// esptool-js 0.7.1 detects capacity but does not send SPI_SET_PARAMS.
// Match esptool's RAM stub configuration before addressing beyond 16 MiB.
async function configureLargeFlash(loader, size) {
  const data = new Uint8Array(24)
  const view = new DataView(data.buffer)
  ;[0, size, 65536, 4096, 256, 0xffff].forEach((word, i) => view.setUint32(i * 4, word, true))
  await loader.checkCommand('configure 32 MiB flash', 0x0b, data)
}
const tableHash = '4294c3a9a4ee2882eeb99ef3a01bed674130eb8fdacac390ef4c5e4576a3afe7'
const layout = [[0, 65536], [0x10000, 4096], [0x1d000, 8192], [0x20000, 4194304]]
const checksum = bytes => bytesToHex(md5(bytes))
const digest = async bytes => bytesToHex(new Uint8Array(await crypto.subtle.digest('SHA-256', bytes)))

// A specific unmodified 1.75C demo overlaps both Muse file partitions.
// Neither its NVS nor a whole-device fingerprint is part of this allowlist.
const demoStart = 0xa30000
const demoName = new TextEncoder().encode('esp32-s3-touch-amoled-1-75c-fac' + String.fromCharCode(0))
async function originalDemo(bytes) {
  return bytes[0x200000] === 0xe9 &&
    demoName.every((v, i) => bytes[0x200050 + i] === v) &&
    blank(bytes.subarray(0x11000, 0x1d000)) &&
    await digest(bytes.subarray(0x8000, 0x8c00)) === '922bc52f1c5451bb6f8f12fc864696b5308283df69e54d3e82582459de044ade' &&
    await digest(bytes.subarray(demoStart, upperStart)) === 'cb89757b5bb2498b50de9ea53657af755e91d97fe14f706fb4887e880fb35377'
}

export class Stop extends Error {}
export class BackupHeld extends Stop {}
// esptool-js 0.7.1 releases RTS without asserting it first. On the native
// S3 USB serial/JTAG port that leaves the RAM loader running after a read.
export async function restartGadget(loader) {
  if (loader.chip?.CHIP_NAME !== 'ESP32-S3' || !loader.IS_STUB || !loader.isUsbJtagSerialPort())
    return loader.after()
  const serial = loader.transport
  await serial.setDTR(false)
  try {
    await serial.setRTS(true)
    await new Promise(resolve => setTimeout(resolve, 100))
  } finally {
    await serial.setRTS(false)
  }
}
function requireThat(ok, message) {
  if (!ok) throw new Stop(message)
}

export async function loadImages(manifest, fetchPart) {
  requireThat(supported(manifest) && Array.isArray(manifest.parts), 'Unsupported board or capacity.')
  const dongle = manifest.board === pocket.board
  if (dongle) {
    requireThat(manifest.profile === pocket.profile && manifest.version === pocket.version &&
      manifest.channel === pocket.channel && manifest.parts.length === pocket.parts.length &&
      pocket.parts.every(({ offset, size, sha256 }, i) =>
        manifest.parts[i]?.offset === offset && manifest.parts[i].size === size && manifest.parts[i].sha256 === sha256),
      'This Home Link build differs from the verified Pocket-Dongle release.')
  } else {
    requireThat(manifest.profile === 'wifi-conversation' && ['local-test','community-preview'].includes(manifest.channel) &&
      manifest.parts.length === 4 && manifest.parts[1].sha256 === tableHash,
      'This build does not match a supported board layout.')
  }
  const images = []
  for (const [i, part] of manifest.parts.entries()) {
    const [address, limit] = dongle ? [pocket.parts[i].offset, pocket.parts[i].size] : layout[i]
    requireThat(part.offset === address && part.size > 0 && part.size <= limit &&
      part.size % 4 === 0 && /^[a-f0-9]{64}$/.test(part.sha256) &&
      part.path === part.sha256 + '.bin', 'Unexpected image layout.')
    const data = await fetchPart(part.path)
    requireThat(data.length === part.size && await digest(data) === part.sha256,
      'A firmware file failed verification. Rebuild and reload the installer.')
    if (i === 1) requireThat(data.length === 0xc00, 'Invalid partition table size.')
    if (i === 2) requireThat(data.length === limit && data.every(b => b === 255), 'Invalid slot selection.')
    if (i === 0 || i === manifest.parts.length - 1) requireThat(data[0] === 0xe9 && data[12] === 9 &&
      data[13] === 0 && data[3] >> 4 === (manifest.flash_mb === 32 ? 5 : 4), 'Wrong chip or flash size in image.')
    images.push({ address, data })
  }
  return images
}

async function checkChip(loader) {
  requireThat(loader.chip?.CHIP_NAME === 'ESP32-S3', 'Wrong chip. This build requires an ESP32-S3.')
  const info = await loader.getSecurityInfo()
  requireThat(info?.chipId === 9 && info.flashCryptCnt === 0 &&
    info.parsedFlags?.SECURE_BOOT_EN === false && info.parsedFlags.SECURE_DOWNLOAD_ENABLE === false &&
    !loader.secureDownloadMode, 'Protected or unknown device. This installer cannot write to it.')
}

const settings = [0x11000, 0xc000]
const journal = [0xe30000, 0x1d0000]
const blank = bytes => bytes.every(b => b === 255)

// Recognise only our contiguous MVN1 journal. We don't open the recording.
function knownJournal(bytes) {
  const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength)
  const word = offset => view.getUint32(offset, true)
  let ended = false
  for (let i = 0; i < bytes.length; i += 4096) {
    if (blank(bytes.subarray(i, i + 4096))) return blank(bytes.subarray(i))
    const frames = word(i + 12)
    if (ended || word(i) !== 0x314e564d || word(i + 4) !== word(4) ||
        word(i + 8) !== i / 4096 || frames < 1 || frames > 160) return false
    ended = frames < 160
  }
  return true
}

async function exactReinstall(bytes, manifest) {
  // Deliberately narrow. A confirmed first boot of slot 0 has sequence 1,
  // ESP_OTA_IMG_VALID (2), the IDF CRC for sequence 1, and no second record.
  const ota = new DataView(bytes.buffer, 0x1d000, 0x2000)
  if (ota.getUint32(0, true) !== 1 || ota.getUint32(24, true) !== 2 ||
      ota.getUint32(28, true) !== 0x4743989a || !blank(bytes.subarray(0x1e000, 0x1f000))) return false
  if (!supported(manifest) || manifest.parts[3].size % 4096 !== 0) return false
  for (const i of [0, 3]) {
    const part = manifest.parts[i]
    const start = layout[i][0]
    if (await digest(bytes.subarray(start, start + part.size)) !== part.sha256) return false
  }
  return true
}

async function readRange(loader, start, length, progress, signal) {
  const bytes = new Uint8Array(length)
  const chunk = 256 * 1024
  for (let offset = 0; offset < length; offset += chunk) {
    signal?.throwIfAborted()
    const count = Math.min(chunk, length - offset)
    const block = await loader.readFlash(start + offset, count)
    requireThat(block.length === count, 'Incomplete flash read. Reconnect and retry.')
    // esptool-js 0.7.1 returns after the last data ACK. The stub sends one
    // further SLIP frame. Consume it before command() flushes partial input.
    const trailer = await loader.transport.read(10000)
    requireThat(trailer.length === 16 && bytesToHex(trailer) === checksum(block),
      'USB read checksum failed. Keep your existing backup.')
    bytes.set(block, offset)
    progress?.((offset + count) / length)
  }
  return bytes
}

// A save picker can truncate a selected file before JS can inspect it.
// Only create a fresh name in the chosen directory after the USB read verifies.
export async function newBackupFile(folder, stem) {
  for (let i = 1; i <= 100; ++i) {
    const name = stem + (i === 1 ? '' : '-' + i) + '.bin'
    try {
      await folder.getFileHandle(name)
    } catch (e) {
      if (e.name === 'TypeMismatchError') continue // A directory with that name.
      if (e.name !== 'NotFoundError') throw new Stop('Cannot check the backup folder. Choose a writable private folder.')
      return folder.getFileHandle(name, { create: true })
    }
  }
  throw new Stop('No unused backup filename. Choose another folder.')
}

// Bind a backup to one open serial session. No persisted "backed up" flag.
export function session(loader, build, { reinstallOnly = false, readOnly = false } = {}) {
  requireThat(supported(build), 'Unsupported board or capacity.')
  const size = build.flash_mb * MiB
  const flashName = build.flash_mb + 'MB'
  const selected = build.board
  const dongle = selected === pocket.board
  requireThat(!dongle || !(reinstallOnly || readOnly), 'This mode is only for Waveshare voice gadgets.')
  let upperHash, factory = false
  let state = 'new'
  let identity, original
  let protectedApp, settingsHash, journalHash
  let verification = ''
  async function verifyPreservation(report) {
    try {
      for (const [name, range, expected] of [
        ['settings', settings, settingsHash], ['saved note', journal, journalHash]
      ]) {
        verification = name
        report(name)
        const actual = await digest(await readRange(loader, ...range))
        requireThat(actual === expected, 'The readback differs from the backup.')
      }
      verification = 'full flash'
      report(verification)
      requireThat(await loader.flashMd5sum(0, size) === original, 'The device checksum differs from the backup.')
    } catch (error) {
      const reason = error instanceof Stop ? error.message : 'USB read did not finish.'
      throw new Stop((readOnly ? 'No write attempted. ' : 'App written and checked. ') + 'Preservation check failed (' + verification + '). ' +
        reason + ' Keep USB connected and the original backup. Do not reinstall.')
    }
  }
  async function classify(bytes, hash, filename) {
    // ESP-IDF emits a 0xc00-byte table inside its 4 KiB sector.
    const table = await digest(bytes.subarray(0x10000, 0x10c00))
    // The S3 and 16 MiB flash size alone cannot distinguish these boards.
    if (dongle ? table === tableHash : table === pocket.parts[1].sha256) {
      state = 'held'
      throw new BackupHeld('Verified ' + filename + '. The installed layout belongs to a different board family. Check the model before continuing.')
    }
    const matched = table === (dongle ? pocket.parts[1].sha256 : tableHash)
    const audio = bytes.subarray(journal[0], journal[0] + journal[1])
    if (size > upperStart) {
      upperHash = checksum(bytes.subarray(upperStart))
      requireThat(upperHash !== checksum(bytes.subarray(0, upperStart)),
        'Both flash halves read identically. Cannot verify 32 MiB addressing. No firmware written.')
    }
    const hasNoteHeader = new DataView(audio.buffer, audio.byteOffset).getUint32(0, true) === 0x314e564d
    if (reinstallOnly || hasNoteHeader || (!dongle && matched && !blank(audio))) {
      if (!matched || !hasNoteHeader || !knownJournal(audio) || !await exactReinstall(bytes, build)) {
        state = 'held'
        throw new BackupHeld('Verified ' + filename + '. The audio partition contains data. This build cannot safely reinstall around it. No firmware was written.')
      }
      protectedApp = build.parts[3].sha256
      settingsHash = await digest(bytes.subarray(settings[0], settings[0] + settings[1]))
      journalHash = await digest(audio)
    }
    if (selected === 's3-175c' && !matched && !blank(bytes.subarray(demoStart, upperStart))) {
      factory = await originalDemo(bytes)
      if (!factory) {
        state = 'held'
        throw new BackupHeld('Backup verified. Unrecognized files occupy the avatar or voice note storage. Keep the backup and ask for help before installing. No firmware was written.')
      }
    }
    state = 'saved'
    return { hash, filename, matched, appOnly: !!protectedApp, factory }
  }
  return {
    async inspect() {
      requireThat(state === 'new', 'Reconnect the board.')
      await loader.detectChip()
      await checkChip(loader)
      identity = await loader.chip.readMac(loader)
      requireThat(identity && !loader.syncStubDetected, 'Unplug and reconnect the board before continuing.')
      await loader.chip.postConnect(loader)
      await loader.runStub()
      requireThat(loader.IS_STUB && await loader.detectFlashSize() === flashName,
        'Flash size mismatch. This model needs ' + build.flash_mb + ' MiB. Check the PCB marking.')
      if (size > upperStart) await configureLargeFlash(loader, size)
      state = 'connected'
    },
    async verifyOnly(report) {
      requireThat(readOnly && state === 'connected', 'Connect in read-only mode first.')
      state = 'reading'
      report('partition table')
      const table = await readRange(loader, 0x10000, 4096)
      requireThat(await digest(table.subarray(0, 0xc00)) === tableHash, 'Unexpected layout. No changes made.')
      report('initial flash checksum')
      original = await loader.flashMd5sum(0, size)
      requireThat(/^[a-f0-9]{32}$/.test(original), 'Invalid device checksum.')
      report('initial settings and voice storage')
      settingsHash = await digest(await readRange(loader, ...settings))
      journalHash = await digest(await readRange(loader, ...journal))
      await verifyPreservation(report)
      state = 'verified'
    },
    async backup(folder, progress, signal) {
      requireThat(!readOnly && state === 'connected', 'Connect first.')
      const bytes = await readRange(loader, 0, size, progress, signal)
      signal.throwIfAborted()
      original = checksum(bytes)
      requireThat(original === await loader.flashMd5sum(0, size), 'The backup differs from the device. Retry before installing.')
      const hash = await digest(bytes)
      signal.throwIfAborted()
      const handle = await newBackupFile(folder, 'private-' + selected + '-' + Date.now())
      const writer = await handle.createWritable({ mode: 'exclusive' })
      try {
        requireThat((await handle.getFile()).size === 0, 'The new file is already in use. Choose another folder.')
        signal.throwIfAborted()
        await writer.write(bytes)
        signal.throwIfAborted()
        await writer.close()
      } catch (error) {
        try { await writer.abort() } catch {}
        throw error
      }
      const saved = await handle.getFile()
      requireThat(saved.size === size && await digest(await saved.arrayBuffer()) === hash,
        'The saved file did not verify. Choose a new file and retry.')
      return classify(bytes, hash, handle.name)
    },
    async reuse(handle) {
      requireThat(!readOnly && state === 'connected', 'Connect first.')
      const saved = await handle.getFile()
      if (saved.size !== size) return null
      const bytes = new Uint8Array(await saved.arrayBuffer())
      const sum = checksum(bytes)
      if (sum !== await loader.flashMd5sum(0, size)) return null
      original = sum
      return classify(bytes, await digest(bytes), handle.name)
    },
    async install(manifest, fetchPart, confirmed, progress, onVerify = () => {}) {
      requireThat(manifest.board === selected && manifest.flash_mb * MiB === size,
        'Board selection changed. Reconnect and back up again.')
      requireThat(!readOnly && state === 'saved' && confirmed === (factory ? 'factory-175c' : protectedApp ? 'app-only' : true),
        'A verified backup and confirmation are required.')
      state = 'checking'
      const images = await loadImages(manifest, fetchPart)
      if (protectedApp) requireThat(await digest(images[3].data) === protectedApp, 'Firmware changed. Reconnect.')
      const fileArray = protectedApp ? [images[3]] : images
      requireThat(await loader.chip.readMac(loader) === identity &&
        await loader.detectFlashSize() === flashName && await loader.flashMd5sum(0, size) === original,
        'The board or its contents changed. Reconnect and back up again.')
      state = 'writing'
      // Write the application before selecting it. The bootloader goes last.
      fileArray.reverse()
      if (factory) {
        // Bounded sector-aligned chunks avoid long stub erase timeouts. The
        // firmware images and bootloader are still written in their usual order.
        const blankChunk = new Uint8Array(0x10000).fill(255)
        for (let address = demoStart; address < upperStart; address += blankChunk.length) {
          fileArray.splice(fileArray.length - 1, 0, { address, data: blankChunk })
        }
      }
      const total = fileArray.reduce((sum, f) => sum + f.data.length, 0)
      await loader.writeFlash({
        fileArray, flashMode: 'keep', flashFreq: 'keep', flashSize: 'keep',
        compress: true, eraseAll: false, calculateMD5Hash: checksum,
        reportProgress(i, sent, count) {
          const done = fileArray.slice(0, i).reduce((sum, f) => sum + f.data.length, 0)
          progress((done + fileArray[i].data.length * sent / count) / total)
        }
      })
      for (const {address, data} of fileArray) {
        requireThat(await loader.flashMd5sum(address, data.length) === checksum(data),
          'Write verification failed. Keep USB connected and use recovery instructions.')
      }
      if (protectedApp) await verifyPreservation(onVerify)
      else if (size > upperStart) {
        onVerify('upper 16 MiB')
        requireThat(await loader.flashMd5sum(upperStart, size - upperStart) === upperHash,
          'The upper flash differs from the backup. Keep USB connected and retain the backup.')
      }
      state = 'verified'
    },
    get state() { return state }
  }
}
