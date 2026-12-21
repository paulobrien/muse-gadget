import test from 'node:test'
import assert from 'node:assert/strict'
import { createHash } from 'node:crypto'
import { readFile } from 'node:fs/promises'
import { session, loadImages } from '../installer.js'

const manifest = JSON.parse(await readFile('.stage/manifest.json', 'utf8'))
const file = async path => new Uint8Array(await readFile('dist/' + path))
const images = await loadImages(manifest, file)
const hash = (bytes, type = 'md5') => createHash(type).update(bytes).digest('hex')
const noop = () => {}

function fixture() {
  const memory = new Uint8Array(16 * 1024 * 1024).fill(255)
  memory.set(images[1].data, 0x10000)
  memory[0x11000] = 17
  memory[0x420000] = 21
  const loader = {
    detectChip: noop, IS_STUB: false,
    chip: { CHIP_NAME: 'ESP32-S3', readMac: () => 'test-board', postConnect: noop },
    getSecurityInfo: () => ({chipId:9, flashCryptCnt:0, parsedFlags:{SECURE_BOOT_EN:false, SECURE_DOWNLOAD_ENABLE:false}}),
    runStub() { this.IS_STUB = true },
    detectFlashSize: () => '16MB',
    readFlash: (address, size) => memory.slice(address, address + size),
    flashMd5sum: (address, size) => hash(memory.subarray(address, address + size)),
    writes: 0,
    writeFlash(options) {
      assert.equal(options.eraseAll, false)
      assert.deepEqual(options.fileArray.map(f => f.address), [0x20000, 0x1d000, 0x10000, 0])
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
    createWritable() {
      return { write: data => { this.saved = new Blob([data]) }, close: noop }
    }
  }
  const current = session(loader)
  const backup = () => current.backup(handle, noop, new AbortController().signal)
  return { loader, current, handle, memory, backup }
}

test('real staged images install only after a complete verified backup and consent', async () => {
  const { loader, current, memory, backup } = fixture()
  await current.inspect()
  await assert.rejects(current.install(manifest, file, true, noop))
  const { matched, hash: saved } = await backup()
  assert.equal(saved, hash(memory, 'sha256'))
  assert.equal(matched, true)
  await assert.rejects(current.install(manifest, file, false, noop))
  const progress = []
  await current.install(manifest, file, true, n => progress.push(n))
  assert.equal(current.state, 'verified')
  assert.equal(loader.writes, 4)
  assert.equal(progress.at(-1), 1)
  assert.equal(memory[0x11000], 17)
  assert.equal(memory[0x420000], 21)
  await assert.rejects(current.install(manifest, file, true, noop))
})
test('reject wrong chip, capacity, unknown protection or encrypted flash', async () => {
  for (const change of [
    l => { l.chip.CHIP_NAME = 'ESP32-C6' },
    l => { l.detectFlashSize = () => '32MB' },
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
