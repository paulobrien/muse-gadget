import register from 'node:test'
import assert from 'node:assert/strict'
import { createHash } from 'node:crypto'
import { readFile } from 'node:fs/promises'
import { session, loadImages, restartGadget, newBackupFile } from '../installer.js'

const preview = process.env.MUSE_TEST_PREVIEW === '1'
const profiles = JSON.parse(await readFile(preview ? '.stage/preview/profiles.json' : '.stage/profiles.json', 'utf8'))
const file = async path => new Uint8Array(await readFile((preview ? '.stage/preview/site/' : 'dist/') + path))
const hash = (bytes, type = 'md5') => createHash(type).update(bytes).digest('hex')
const noop = () => {}

register('backup chooses a new name and never creates on access errors', async () => {
  const created = []
  const folder = { async getFileHandle(name, options) {
    if (options?.create) { created.push(name); return { name } }
    if (name === 'private.bin') return { name }
    if (name === 'private-2.bin') throw new DOMException('', 'TypeMismatchError')
    throw new DOMException('', 'NotFoundError')
  } }
  assert.equal((await newBackupFile(folder, 'private')).name, 'private-3.bin')
  assert.deepEqual(created, ['private-3.bin'])
  await assert.rejects(newBackupFile({getFileHandle() { throw new DOMException('', 'NotAllowedError') }}, 'private'), /writable/)
  await assert.rejects(newBackupFile({getFileHandle() { return {} }}, 'private'), /unused/)
})

register('restart pulses RTS with BOOT released on native S3 only', async () => {
  const events = []
  const loader = {
    chip: {CHIP_NAME:'ESP32-S3'}, IS_STUB:true, isUsbJtagSerialPort:()=>true,
    transport:{setDTR:value=>events.push(['DTR',value]),setRTS:value=>events.push(['RTS',value])},
    after:()=>events.push('default')
  }
  await restartGadget(loader)
  assert.deepEqual(events,[['DTR',false],['RTS',true],['RTS',false]])
  events.length = 0
  loader.isUsbJtagSerialPort = () => false
  await restartGadget(loader)
  assert.deepEqual(events,['default'])
})

for (const manifest of Object.values(profiles)) await suite(manifest)

async function suite(manifest) {
const test = (name, fn) => register(manifest.board + ' ' + name, fn)
const images = await loadImages(manifest, file)
const capacity = manifest.flash_mb * 1024 * 1024
const round = manifest.board === 's3-175c'
const pocket = manifest.board === 'pocket-dongle-s3'
function fixture() {
  const memory = new Uint8Array(capacity).fill(255)
  if (round) memory[capacity - 1] = 73
  memory.set(images[1].data, 0x10000)
  memory[0x11000] = 17
  memory[0x420000] = 21
  const loader = {
    detectChip: noop, IS_STUB: false,
    chip: { CHIP_NAME: 'ESP32-S3', readMac: () => 'test-board', postConnect: noop },
    getSecurityInfo: () => ({chipId:9, flashCryptCnt:0, parsedFlags:{SECURE_BOOT_EN:false, SECURE_DOWNLOAD_ENABLE:false}}),
    runStub() { this.IS_STUB = true },
    detectFlashSize: () => manifest.flash_mb + 'MB',
    checkCommand(_, op, params) {
      assert.ok(round)
      assert.equal(op, 11)
      assert.deepEqual([...new Uint32Array(params.buffer)], [0, capacity, 65536, 4096, 256, 65535])
      this.configured = true
    },
    transport: { read() { const result = this.pending; this.pending = null; return result } },
    readFlash(address, size) {
      assert.ok(!this.transport.pending)
      const block = memory.slice(address, address + size)
      this.transport.pending = createHash('md5').update(block).digest()
      return block
    },
    flashMd5sum: (address, size) => hash(memory.subarray(address, address + size)),
    writes: 0,
    writeFlash(options) {
      assert.equal(options.eraseAll, false)
      assert.deepEqual(options.fileArray.map(f => f.address), pocket ? [0x20000, 0x19000, 0x17000, 0x10000, 0] : [0x20000, 0x1d000, 0x10000, 0])
      for (const [index, {address, data}] of options.fileArray.entries()) {
        assert.equal(options.calculateMD5Hash(data), hash(data))
        options.reportProgress(index, data.length, data.length)
        this.writes++
        memory.set(data, address)
      }
    }
  }
  const handle = {
    saved: new Blob(),
    getFile() { return this.saved },
    createWritable(options) {
      assert.equal(options.mode, 'exclusive')
      return { write: data => { this.saved = new Blob([data]) }, close: noop, abort: noop }
    }
  }
  const current = session(loader, manifest)
  const folder = { async getFileHandle(name, options) {
    if (!options?.create) throw new DOMException('', 'NotFoundError')
    handle.name = name
    return handle
  } }
  const backup = () => current.backup(folder, noop, new AbortController().signal)
  return { loader, current, handle, memory, backup }
}

if (preview && !round) test('rejects the other 16 MiB family after backup', async () => {
  const f = fixture()
  const other = profiles[pocket ? 's3-18' : 'pocket-dongle-s3']
  f.memory.set(await file(other.parts[1].path), 0x10000)
  await f.current.inspect()
  await assert.rejects(f.backup(), /different board family/)
  assert.equal(f.loader.writes, 0)
})
if (pocket) {
  test('requires all five pinned Home Link parts and the correct capacity', async () => {
    for (const patch of [{ flash_mb: 32 }, { version: 'changed' }, { profile: 'wifi-conversation' },
      { parts: manifest.parts.slice(0, 4) },
      { parts: manifest.parts.map((p, i) => i === 3 ? {...p, offset: 0x1d000} : p) }]) {
      await assert.rejects(loadImages({ ...manifest, ...patch }, file))
    }
    const f = fixture()
    f.loader.detectFlashSize = () => '32MB'
    await assert.rejects(f.current.inspect(), /size mismatch/)
  })
  test('backs up, requires consent and verifies a Home Link install without erasing settings', async () => {
    const f = fixture()
    await f.current.inspect()
    assert.ok((await f.backup()).matched)
    await assert.rejects(f.current.install(manifest, file, false, noop))
    assert.equal(f.loader.writes, 0)
    await f.current.install(manifest, file, true, noop)
    assert.equal(f.loader.writes, 5)
    assert.equal(f.current.state, 'verified')
    assert.equal(f.memory[0x11000], 17)
    assert.equal(f.memory[0x420000], 21)
  })
  test('a damaged Home Link image stops before writing', async () => {
    const f = fixture()
    f.memory.fill(255, 0x10000, 0x11000)
    await f.current.inspect()
    assert.equal((await f.backup()).matched, false)
    await assert.rejects(f.current.install(manifest, async path => {
      const bytes = await file(path)
      if (path === manifest.parts[4].path) bytes[0] ^= 1
      return bytes
    }, true, noop), /verification/)
    assert.equal(f.loader.writes, 0)
  })
  return
}

test('read-only sessions cannot enter either install path, even on verification failure', async () => {
  for (const fail of [false,true]) {
    const f = withNote()
    const current = session(f.loader,manifest,{readOnly:true})
    await current.inspect()
    await assert.rejects(current.reuse(f.handle))
    await assert.rejects(current.backup(f.handle,noop,new AbortController().signal))
    const check = current.verifyOnly(stage => {
      if (fail && stage === 'settings') f.memory[0x11000] ^= 1
    })
    if (fail) await assert.rejects(check, /No write attempted/)
    else await check
    for (const consent of [true,'app-only']) await assert.rejects(current.install(manifest,file,consent,noop))
    assert.equal(f.loader.writes,0)
  }
})

test('real staged images install only after a complete verified backup and consent', async () => {
  const { loader, current, memory, backup } = fixture()
  await current.inspect()
  await assert.rejects(current.install(manifest, file, true, noop))
  const { matched, hash: saved } = await backup()
  assert.equal(saved, hash(memory, 'sha256'))
  if (round) assert.ok(loader.configured)
  assert.equal(matched, true)
  await assert.rejects(current.install(manifest, file, false, noop))
  const progress = []
  await current.install(manifest, file, true, n => progress.push(n))
  assert.equal(current.state, 'verified')
  assert.equal(loader.writes, 4)
  assert.equal(progress.at(-1), 1)
  if (round) assert.equal(memory[capacity-1], 73)
  assert.equal(memory[0x11000], 17)
  assert.equal(memory[0x420000], 21)
  await assert.rejects(current.install(manifest, file, true, noop))
})
if (round) test('unfamiliar factory storage prevents every write, even after a verified backup', async () => {
  const f = fixture()
  f.memory.fill(255, 0x10000, 0x1d000)
  f.memory[0xa30000] = 0x42
  await f.current.inspect()
  await assert.rejects(f.backup(), /Unrecognized files/)
  assert.equal(f.current.state, 'held')
  assert.equal(f.handle.saved.size, capacity)
  await assert.rejects(f.current.install(manifest, file, 'factory-175c', noop))
  assert.equal(f.loader.writes, 0)
})

// Optional local regression. Never include a private factory dump in the repository.
if (round && process.env.MUSE_FACTORY_FIXTURE) test('matched factory assets need extra consent and only the approved range is cleared', async () => {
  const f = fixture()
  const source = await readFile(process.env.MUSE_FACTORY_FIXTURE)
  assert.equal(source.length, capacity)
  f.memory.set(source)
  await f.current.inspect()
  const result = await f.backup()
  assert.equal(result.factory, true)
  await assert.rejects(f.current.install(manifest, file, true, noop))
  assert.equal(f.loader.writes, 0)
  f.loader.writeFlash = ({fileArray, eraseAll}) => {
    assert.equal(eraseAll, false)
    assert.equal(fileArray.at(-1).address, 0)
    for (const { address, data } of fileArray) {
      if (!manifest.parts.some(p => p.offset === address && p.size === data.length)) {
        assert.ok(address >= 0xa30000 && address + data.length <= 0x1000000)
        assert.ok(data.every(b => b === 255))
      }
      f.memory.set(data, address)
    }
  }
  await f.current.install(manifest, file, 'factory-175c', noop)
  assert.equal(f.current.state, 'verified')
  const expected = new Uint8Array(source)
  expected.fill(255, 0xa30000, 0x1000000)
  for (const {address, data} of images) expected.set(data, address)
  assert.equal(hash(f.memory, 'sha256'), hash(expected, 'sha256'))
  const other = fixture()
  other.memory.set(source)
  other.memory[0xe30001] ^= 1
  await other.current.inspect()
  await assert.rejects(other.backup(), /Unrecognized files/)
  assert.equal(other.loader.writes, 0)
})

if (round) test('reject mirrored storage, changed upper flash and cross-board writes', async () => {
  const f = fixture()
  await f.current.inspect()
  f.memory.copyWithin(capacity / 2, 0, capacity / 2)
  await assert.rejects(f.backup(), /identically/)
  assert.equal(f.loader.writes, 0)
  const g = fixture()
  await g.current.inspect()
  await g.backup()
  assert.equal(g.handle.saved.size, capacity)
  await assert.rejects(g.current.install(profiles['s3-18'], file, true, noop), /selection changed/)
  assert.equal(g.loader.writes, 0)
  const write = g.loader.writeFlash.bind(g.loader)
  g.loader.writeFlash = opts => { write(opts); g.memory[capacity-1]++ }
  await assert.rejects(g.current.install(manifest, file, true, noop), /upper flash differs/)
  assert.equal(g.current.state, 'writing')
  const h = fixture()
  await h.current.inspect()
  await h.backup()
  h.memory[capacity-1]++
  await assert.rejects(h.current.install(manifest, file, true, noop), /contents changed/)
  assert.equal(h.loader.writes, 0)
  const j = fixture()
  await j.current.inspect()
  await j.backup()
  j.loader.detectFlashSize = () => '16MB'
  await assert.rejects(j.current.install(manifest, file, true, noop), /contents changed/)
  assert.equal(j.loader.writes, 0)
  const swapped = { ...manifest, parts: profiles['s3-18'].parts }
  await assert.rejects(loadImages(swapped, file), /Wrong chip or flash size/)
})
test('reject wrong chip, capacity, unknown protection or encrypted flash', async () => {
  for (const change of [
    l => { l.chip.CHIP_NAME = 'ESP32-C6' },
    l => { l.detectFlashSize = () => round ? '16MB' : '32MB' },
    l => { l.getSecurityInfo = () => undefined },
    l => { l.getSecurityInfo = () => ({ chipId:9, flashCryptCnt:1 }) },
    l => { l.secureDownloadMode = true }
  ]) {
    const {current,loader} = fixture()
    change(loader)
    await assert.rejects(current.inspect())
    assert.equal(loader.writes, 0)
  }
})
test('reject tampered images and writes outside the allowlist', async () => {
  for (const change of [
    m => { m.board = 's3-175' },
    m => { m.parts[2].offset = 0x11000 },
    m => { m.parts[1].path = '../private' },
    m => { m.parts[3].size++ }
  ]) {
    const bad = structuredClone(manifest)
    change(bad)
    await assert.rejects(loadImages(bad, file))
  }
  await assert.rejects(loadImages(manifest, async path => {
    const data = await file(path)
    data[9] ^= 1
    return data
  }))
})
test('cancelled or corrupt backups, existing files and saved audio block writes', async () => {
  for (const change of [
    f => { f.memory[0xe30001] = 0 },
    f => { f.loader.readFlash = () => new Uint8Array(4) },
    f => { f.loader.flashMd5sum = () => 'different' },
    f => { f.handle.saved = new Blob(['previous']) },
    f => { f.handle.createWritable = () => ({write:noop, close:noop}) },
    f => { f.backup = () => f.current.backup(f.handle, noop, AbortSignal.abort()) }
  ]) {
    const f = fixture()
    await f.current.inspect()
    change(f)
    await assert.rejects(f.backup())
    await assert.rejects(f.current.install(manifest, file, true, noop))
    assert.equal(f.loader.writes, 0)
  }
})
test('swapped boards and changed contents invalidate a saved backup', async () => {
  for (const change of [f => { f.loader.chip.readMac = () => 'different' }, f => { f.memory[0]++ }]) {
    const f = fixture()
    await f.current.inspect()
    await f.backup()
    change(f)
    await assert.rejects(f.current.install(manifest, file, true, noop))
    assert.equal(f.loader.writes, 0)
  }
})
test('interruption or failed readback never reports success or retries', async () => {
  for (const fail of [() => { throw Error('unplugged') },noop]) {
    const {current, loader, backup} = fixture()
    await current.inspect()
    await backup()
    loader.writeFlash = fail
    await assert.rejects(current.install(manifest, file, true, noop))
    assert.equal(current.state, 'writing')
    await assert.rejects(current.install(manifest, file, true, noop))
  }
})

function withNote() {
  const f = fixture()
  for (const {address, data} of images) f.memory.set(data, address)
  const word = (offset, value) => new DataView(f.memory.buffer).setUint32(offset, value, true)
  word(0x1d000, 1)
  word(0x1d018, 2)
  word(0x1d01c, 0x4743989a)
  word(0xe30000, 0x314e564d)
  word(0xe30004, 17)
  word(0xe30008, 0)
  word(0xe3000c, 12)
  f.loader.writeFlash = ({fileArray, eraseAll}) => {
    assert.equal(eraseAll, false)
    assert.deepEqual(fileArray.map(f => f.address), [0x20000])
    f.memory.set(fileArray[0].data, fileArray[0].address)
    f.loader.writes++
  }
  return f
}

test('saved note requires explicit app-only consent and identical flash after the write', async () => {
  const f = withNote()
  await f.current.inspect()
  assert.equal((await f.backup()).appOnly, true)
  await assert.rejects(f.current.install(manifest, file, true, noop))
  const checking = []
  await f.current.install(manifest, file, 'app-only', noop, stage => checking.push(stage))
  assert.equal(f.current.state, 'verified')
  assert.deepEqual(checking, ['settings', 'saved note', 'full flash'])
  assert.equal(f.loader.writes, 1)
})

test('existing backup must match the entire connected flash', async () => {
  const f = withNote()
  await f.current.inspect()
  f.handle.saved = new Blob([f.memory])
  f.memory[0x11001] ^= 1
  assert.equal(await f.current.reuse(f.handle), null)
  assert.equal(f.current.state, 'connected')
  f.memory[0x11001] ^= 1
  assert.equal((await f.current.reuse(f.handle)).appOnly, true)
  assert.equal(f.loader.writes, 0)
})

test('saved note stays protected on bootloader, OTA, journal or app mismatch', async () => {
  for (const offset of [32, 0x10000, 0x1d000, 0x1d018, 0x1d01c, 0x1e000, 0xe30000, 0xe30008, 0xe32000, 0x20040]) {
    const f = withNote()
    await f.current.inspect()
    f.memory[offset] ^= 1
    await assert.rejects(f.backup(), /audio partition/)
    await assert.rejects(f.current.install(manifest, file, 'app-only', noop))
    assert.equal(f.loader.writes, 0)
  }
})

test('never approve restart if settings, note or another region changed', async () => {
  for (const offset of [0x11000, 0xe30060, 0x420000]) {
    const f = withNote()
    await f.current.inspect()
    await f.backup()
    await assert.rejects(f.current.install(manifest, file, 'app-only', noop,
      stage => { if (stage === 'settings') f.memory[offset] ^= 1 }), /Preservation check/)
    assert.equal(f.current.state, 'writing')
  }
})

test('fail closed on bad read trailers and identify post-write USB errors safely', async () => {
  const f = withNote()
  await f.current.inspect()
  f.loader.transport.read = () => new Uint8Array(16)
  await assert.rejects(f.backup(), /USB read checksum/)
  assert.equal(f.loader.writes, 0)
  for (const failed of ['settings', 'saved note', 'full flash']) {
    const g = withNote()
    await g.current.inspect()
    await g.backup()
    const timeout = () => { throw Error('private serial output') }
    await assert.rejects(g.current.install(manifest, file, 'app-only', noop, stage => {
      if (stage === failed) g.loader.transport.read = g.loader.flashMd5sum = timeout
    }), err => err.message.includes('Preservation check failed (' + failed + ')') &&
      !err.message.includes('private serial output'))
    assert.equal(g.current.state, 'writing')
    assert.equal(g.loader.writes, 1)
  }
})
}
