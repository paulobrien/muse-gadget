import test from 'node:test'
import assert from 'node:assert/strict'
import { makePhrase, writePersonal } from '../personal.js'

const take = () => Float32Array.from({ length: 16000 }, (_, i) => .3 * Math.sin(.07*i + .000001*i*i))
test('personal wake uses three quantised templates and a separate practice take', async () => {
  const samples = Array.from({length: 4}, take)
  const profile = makePhrase(samples)
  assert.equal(profile[0], 1)
  assert.equal(profile.length, 4 + 12 * (profile[1] + profile[2] + profile[3]))
  assert.throws(() => makePhrase(samples.slice(1)))
  assert.throws(() => makePhrase([...samples.slice(1), new Float32Array(16000)]))
  assert.throws(() => makePhrase([...samples.slice(1), new Float32Array(65000)]))
  const incoming = []
  const mock = async command => {
    if (command === 'personal.check') return {state:'supported'}
    if (command === 'personal.begin') return {state:'ready'}
    const match = command.match(/^personal\.part=(\d+),([a-f0-9]+)$/)
    if (match) {
      assert.equal(+match[1],incoming.length)
      assert.ok(match[2].length<=192)
      incoming.push(...Buffer.from(match[2],'hex'))
      return {state:'received'}
    }
    assert.match(command,/^personal\.commit=[0-9a-f]{8}$/)
    assert.deepEqual(Uint8Array.from(incoming),profile)
    return {state:'saved'}
  }
  globalThis.OfflineAudioContext = class {
    async decodeAudioData() { return {duration: 1, getChannelData: take} }
  }
  try {
    const files = samples.map(() => ({size:32000,arrayBuffer:async()=>null}))
    assert.match(await writePersonal(mock,'phrase',files,()=>{}),/Restart/)
  } finally { delete globalThis.OfflineAudioContext }
})

test('only a matching protocol receives note text and resets are separate', async () => {
  const sent = []
  const mock = async command => {
    sent.push(command)
    return {state:command==='personal.check'?'supported':'saved'}
  }
  const value = 'Résumé "decisions"\n>restart'
  await writePersonal(mock,'instructions',value)
  assert.equal(sent.pop(),'personal.notes='+Buffer.from(value).toString('hex'))
  await assert.rejects(writePersonal(mock,'instructions','é'.repeat(161)))
  await assert.rejects(writePersonal(mock,'instructions','  '))
  await writePersonal(mock,'resetInstructions','ignore')
  assert.equal(sent.pop(),'personal.notes=')
  await writePersonal(mock,'resetPhrase',null)
  assert.equal(sent.pop(),'personal.default')
  let probes = 0
  await assert.rejects(writePersonal(async cmd => {
    ++probes
    assert.equal(cmd,'personal.check')
    return {state:'unsupported'}
  },'instructions',value))
  assert.equal(probes,1)
})
