import { readFileSync } from 'node:fs'
import { createHash } from 'node:crypto'
const local = new URL('../../.local/', import.meta.url)
export function getAssets() {
  const model = readFileSync(new URL('wake-models/google.onnx', local))
  if (
    createHash('sha256').update(model).digest('hex') !==
    'bfef7f0ace055206df8aeab960bb0fbe6e44898a8549ef79ae6a1ed6591169d3'
  )
    throw Error('Wrong speech model')
  const wasm = readFileSync(
    new URL('wake-web/node_modules/onnxruntime-web/dist/ort-wasm-simd-threaded.wasm', local),
  )
  return { model, wasm }
}
