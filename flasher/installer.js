import { md5 } from '@noble/hashes/legacy.js'
import { bytesToHex } from '@noble/hashes/utils.js'

const size = 16 * 1024 * 1024
const tableHash = '4294c3a9a4ee2882eeb99ef3a01bed674130eb8fdacac390ef4c5e4576a3afe7'
const layout = [[0, 65536], [0x10000, 4096], [0x1d000, 8192], [0x20000, 4194304]]
const checksum = bytes => bytesToHex(md5(bytes))
const digest = async bytes => bytesToHex(new Uint8Array(await crypto.subtle.digest('SHA-256', bytes)))

export class Stop extends Error {}
function requireThat(ok, message) {
  if (!ok) throw new Stop(message)
}

export async function loadImages(manifest, fetchPart) {
  requireThat(manifest.board === 's3-18' && manifest.flash_mb === 16 &&
    manifest.profile === 'wifi-conversation' && manifest.channel === 'local-test' &&
    manifest.parts.length === 4 && manifest.parts[1].sha256 === tableHash,
    'This build does not match the supported S3-18 layout.')
  const images = []
  for (const [i, part] of manifest.parts.entries()) {
    const [address, limit] = layout[i]
    requireThat(part.offset === address && part.size > 0 && part.size <= limit &&
      part.size % 4 === 0 && /^[a-f0-9]{64}$/.test(part.sha256) &&
      part.path === part.sha256 + '.bin', 'Unexpected image layout.')
    const data = await fetchPart(part.path)
    requireThat(data.length === part.size && await digest(data) === part.sha256,
      'A firmware file failed verification. Rebuild and reload the installer.')
    if (i === 1) requireThat(data.length === 0xc00, 'Invalid partition table size.')
    if (i === 2) requireThat(data.length === limit && data.every(b => b === 255), 'Invalid slot selection.')
    if (i === 0 || i === 3) requireThat(data[0] === 0xe9 && data[12] === 9 &&
      data[13] === 0 && data[3] >> 4 === 4, 'Wrong chip or flash size in image.')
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

// Bind a backup to one open serial session. No persisted "backed up" flag.
export function session(loader) {
  let state = 'new'
  let identity, original
  return {
    async inspect() {
      requireThat(state === 'new', 'Reconnect the board.')
      await loader.detectChip()
      await checkChip(loader)
      identity = await loader.chip.readMac(loader)
      requireThat(identity && !loader.syncStubDetected, 'Unplug and reconnect the board before continuing.')
      await loader.chip.postConnect(loader)
      await loader.runStub()
      requireThat(loader.IS_STUB && await loader.detectFlashSize() === '16MB',
        'Flash size mismatch. The S3-18 V2 needs 16 MiB.')
      state = 'connected'
    },
    async backup(handle, progress, signal) {
      requireThat(state === 'connected', 'Connect first.')
      requireThat((await handle.getFile()).size === 0, 'Choose a new filename to keep your existing backup.')
      const bytes = new Uint8Array(size)
      const chunk = 256 * 1024
      for (let offset = 0; offset < size; offset += chunk) {
        signal.throwIfAborted()
        const block = await loader.readFlash(offset, chunk)
        requireThat(block.length === chunk, 'Incomplete backup. Reconnect and retry.')
        bytes.set(block, offset)
        progress((offset + chunk) / size)
      }
      signal.throwIfAborted()
      original = checksum(bytes)
      requireThat(original === await loader.flashMd5sum(0, size), 'The backup differs from the device. Retry before installing.')
      const hash = await digest(bytes)
      signal.throwIfAborted()
      const writer = await handle.createWritable()
      try {
        await writer.write(bytes)
        await writer.close()
      } catch (error) {
        await writer.abort().catch(() => {})
        throw error
      }
      const saved = await handle.getFile()
      requireThat(saved.size === size && await digest(await saved.arrayBuffer()) === hash,
        'The saved file did not verify. Choose a new file and retry.')
      // ESP-IDF emits a 0xc00-byte table inside its 4 KiB sector.
      const matched = await digest(bytes.subarray(0x10000, 0x10c00)) === tableHash
      if (matched && bytes.subarray(0xe30000).some(b => b !== 255)) {
        throw new Stop('Backup saved. The audio queue contains data. Review and clear saved notes on the gadget before installing.')
      }
      state = 'saved'
      return { hash, matched }
    },
    async install(manifest, fetchPart, confirmed, progress) {
      requireThat(state === 'saved' && confirmed === true, 'A verified backup and confirmation are required.')
      state = 'checking'
      const fileArray = await loadImages(manifest, fetchPart)
      requireThat(await loader.chip.readMac(loader) === identity &&
        await loader.detectFlashSize() === '16MB' && await loader.flashMd5sum(0, size) === original,
        'The board or its contents changed. Reconnect and back up again.')
      state = 'writing'
      // Write the application before selecting it. The bootloader goes last.
      fileArray.reverse()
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
      state = 'verified'
    },
    get state() { return state }
  }
}
