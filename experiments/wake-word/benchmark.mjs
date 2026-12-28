// Run with Node from a directory of synthetic test WAVs.
import { fit, extract, noisy, matches } from './matcher.mjs'
import { readFileSync } from 'node:fs'
// Opt-in only. The original benchmark has no model dependencies.
let neural
if (process.argv.includes('--few-shot')) {
  const { loadModel } = await import('./embedding.mjs')
  const { getAssets } = await import('./model-assets.mjs')
  const { wasm, model } = getAssets()
  const ort = await import('../../.local/wake-web/node_modules/onnxruntime-web/dist/ort.wasm.bundle.min.mjs')
  neural = await loadModel(ort, wasm, model)
}
const input = new Map()
const voices = ['George', 'Hazel', 'Susan']
const get = (who, rate, i) => {
  const id = who + '-' + rate + '-' + i + '.wav'
  if (!input.has(id)) {
    const b = readFileSync(id)
    const at = b.indexOf('data') + 8
    if (b.readUInt32LE(24) !== 16000 || b.readUInt16LE(22) !== 1 || b.readUInt16LE(34) !== 16 || at < 8)
      throw Error('Unexpected PCM format')
    input.set(
      id,
      Float32Array.from({ length: b.readUInt32LE(at - 4) / 2 }, (_, j) => b.readInt16LE(at + j * 2) / 32768),
    )
  }
  return input.get(id)
}
const scenarios = ['clean', 35, 27, 22, 17, 12, 'speech', 'different', 'close']
const totals = {}
for (const voice of voices) {
  const pos = [85, 100, 115].map((r) => get(voice, r, 0))
  const neg = [1, 2, 3, 4, 5, 6].map((i) => get(voice, 100, i))
  const banks = neural ? await neural.train([...pos, ...neg]) : fit(pos, neg)
  console.log(voice, neural ? banks.cut : banks.length)
  for (const mode of scenarios) {
    const z = (totals[mode] ??= {
      yes: 0,
      total: 0,
      falseNear: 0,
      near: 0,
      falseNormal: 0,
      normal: 0,
      fp: [],
    })
    for (const who of mode === 'different' ? voices.filter((v) => v !== voice) : [voice])
      for (const rate of [92, 108])
        for (const i of mode === 'close'
          ? [1, 2, 3, 4, 5, 6]
          : [0, 7, 8, ...Array.from({ length: 17 }, (_, j) => j + 9)]) {
          const x = get(who, rate, i)
          const seed = 1000 + rate + i
          const pcm =
            mode === 'speech'
              ? noisy(x, seed, 15, get(voice === 'George' ? 'Hazel' : 'George', 108, 18))
              : typeof mode === 'number'
                ? noisy(x, seed, mode)
                : x
          const hit = neural ? (await neural.evaluate(banks, pcm)) >= 1 : matches(banks, extract(pcm))
          if (i === 0 || i === 7 || i === 8) {
            z.total++
            z.yes += hit
          } else if (i <= 16) {
            z.near++
            z.falseNear += hit
            if (hit) z.fp.push(voice + ' ' + rate + ' ' + i)
          } else {
            z.normal++
            z.falseNormal += hit
          }
        }
  }
}
console.table(totals, ['yes', 'total', 'falseNear', 'near', 'falseNormal', 'normal'])
for (const [key, v] of Object.entries(totals)) if (v.fp.length) console.log(key, v.fp)
