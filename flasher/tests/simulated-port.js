// Playwright appends this only to its intercepted script in the test page.
// Keep Espressif's actual image handling, compression, progress and checksums.
const flash = new Uint8Array(manifest.flash_mb * 1024 * 1024).fill(255)
if (manifest.flash_mb === 32) flash[flash.length - 1] = 77
let sink, destination, blocks, saved = new Blob()
window.testBackupSize = () => saved.size
const serialPort = {
  getInfo: () => ({ usbVendorId: 0x303a, usbProductId: 0x1001 }),
  setSignals: async () => {},
  async open() {
    this.readable = new ReadableStream({start(controller) { sink = controller }})
    this.writable = new WritableStream({async write(bytes) {
      const command = new TextDecoder().decode(bytes)
      const answer = (tag,obj) => sink.enqueue(new TextEncoder().encode('@'+tag+' '+JSON.stringify(obj)+'\n'))
      if (command.includes('>status')) return answer('status',{board:window.wrongModel ? 'Waveshare ESP32-S3-Touch-AMOLED-1.75' : (manifest.flash_mb === 32 ? 'Waveshare ESP32-S3-Touch-AMOLED-1.75C' : 'Waveshare ESP32-S3-Touch-AMOLED-1.8'),device:{link:{paired:!window.unpaired}}})
      if (command.includes('>avatar\n')) return answer('avatar',{source:'personal',width:256})
      if (command.includes('>clock=')) {
        window.clockSet = command.trim()
        return sink.enqueue(new TextEncoder().encode('@clock set\r\n'))
      }
      if (command.includes('>personal.')) {
        const cmd = command.trim().slice('>personal.'.length)
        if (cmd === 'check') return answer('personal',{state:'supported'})
        if (cmd === 'begin') { window.gotBytes=0; return answer('personal',{state:'ready'}) }
        if (cmd.startsWith('notes=')) window.noteHex=cmd.slice(6)
        if (cmd.startsWith('part=')) {
          const [offset, payload] = cmd.slice(5).split(',')
          if (+offset !== window.gotBytes) throw Error('Invalid offset')
          window.gotBytes+=payload.length/2
          return answer('personal',{state:'received'})
        }
        return answer('personal',{state:'saved'})
      }
      if (command.includes('>avatar.cloud')) {
        if (command.includes('.off')) { window.disabledSync = true; return answer('avatar_cloud',{state:'off'}) }
        if (command.includes('.set=')) {
          const [host,key] = command.trim().split('=')[1].split(' ')
          window.provisioned = {host,digest:hexForTest(await crypto.subtle.digest('SHA-256',new TextEncoder().encode(key)))}
          return answer('avatar_cloud',{state:window.rejectSetup?'rejected':'queued'})
        }
        return answer('avatar_cloud',{state:'current'})
      }
      if (command.includes('>version')) {
        const version = window.badBoot ? 'old' : manifest.version
        sink.enqueue(new TextEncoder().encode('@version ' + version + '\n'))
        return
      }
      if (!command.includes('>sdk_token=')) throw Error('bad command')
      sink.enqueue(new TextEncoder().encode('@sdk_token ok\n'))
    }})
  },
  async close() { this.readable = this.writable = null }
}
navigator.serial.requestPort = async () => serialPort
const hexForTest = data => bytesToHex(new Uint8Array(data))
window.showOpenFilePicker = async () => [{name: 'existing.bin', getFile: async () => saved}]
window.prepareNote = async () => {
  for (const part of manifest.parts) {
    flash.set(new Uint8Array(await (await fetch(part.path)).arrayBuffer()), part.offset)
  }
  const word = (offset, value) => new DataView(flash.buffer).setUint32(offset, value, true)
  word(0x1d000, 1)
  word(0x1d018, 2)
  word(0x1d01c, 0x4743989a)
  word(0xe30000, 0x314e564d)
  word(0xe30004, 17)
  word(0xe30008, 0)
  word(0xe3000c, 12)
  saved = new Blob([flash])
}
window.showDirectoryPicker = async () => ({
  async getFileHandle(name, options) {
    if (!options?.create) throw new DOMException('', 'NotFoundError')
    return {
      name, getFile: async () => saved,
      createWritable: async () => ({
        write: async data => { saved = new Blob([data]) },
        close: async () => {}
      })
    }
  }
})
window.writes = []
// Exercise the actual 0.7.1 reader and a split checksum frame. The next
// command flushes its header if the previous read did not consume it.
window.checkSplitFrame = async () => {
  const transport = new Transport(serialPort)
  const loader = new ESPLoader({transport, baudrate:115200, terminal:silent})
  const data = new Uint8Array(4096)
  const trailer = transport.slipWriter(md5(data))
  loader.checkCommand = async () => {
    transport.buffer = transport.slipWriter(data)
    return 0
  }
  transport.write = async () => { transport.buffer = trailer.slice(0, 1) }
  await readStub.call(loader, 0, data.length)
  if (transport.buffer.length !== 1) throw Error('Recheck the pinned reader')
  transport.flushInput()
  transport.buffer = trailer.slice(1)
  try { await transport.read(200) } catch (e) { return e.message.includes('Invalid head of packet') }
  return false
}
const readStub = ESPLoader.prototype.readFlash
Object.assign(ESPLoader.prototype, {
  async detectChip() {
    this.chip = {
      CHIP_NAME: 'ESP32-S3', readMac: () => 'simulator', postConnect: () => {},
      BOOTLOADER_FLASH_OFFSET: 0
    }
  },
  getSecurityInfo: () => ({ chipId:9, flashCryptCnt:0,
    parsedFlags:{ SECURE_BOOT_EN:false, SECURE_DOWNLOAD_ENABLE:false } }),
  async runStub() {
    const stub = await getStubJsonByChipName('ESP32-S3', 2)
    if (!stub?.decodedText?.length) throw Error('Missing stub')
    this.IS_STUB = true
  },
  readFlashId: () => manifest.flash_mb === 32 ? 0x1940ef : 0x1840ef,
  checkCommand(desc, op, data) {
    if (op !== 11 || new DataView(data.buffer).getUint32(4,true) !== flash.length)
      throw Error('Unexpected flash setup')
    this.configured = true
  },
  readFlash(offset, size) {
    if (manifest.flash_mb === 32 && !this.configured) throw Error('Missing flash setup')
    const block = flash.slice(offset, offset + size)
    const trailer = this.transport.slipWriter(md5(block))
    this.transport.buffer = trailer.slice(0, 1)
    setTimeout(() => { this.transport.buffer = this.transport.appendArray(this.transport.buffer, trailer.slice(1)) }, 1)
    return block
  },
  flashMd5sum: (offset, size) => bytesToHex(md5(flash.subarray(offset, offset + size))),
  flashDeflBegin(size, compressed, offset) {
    destination = offset
    blocks = []
    window.writes.push(offset)
    return Math.ceil(compressed / this.FLASH_WRITE_SIZE)
  },
  flashDeflBlock(block) { blocks.push(block.slice()) },
  async flashDeflFinish() {
    const stream = new Blob(blocks).stream().pipeThrough(new DecompressionStream('deflate'))
    flash.set(new Uint8Array(await new Response(stream).arrayBuffer()), destination)
  },
  after: async () => {}
})
