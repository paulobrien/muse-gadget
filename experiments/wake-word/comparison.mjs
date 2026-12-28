import * as ort from '../../.local/wake-web/node_modules/onnxruntime-web/dist/ort.wasm.bundle.min.mjs'
import { loadModel } from './embedding.mjs'
function bytes(id) {
  const node = document.getElementById(id)
  const data = Uint8Array.from(atob(node.textContent), (x) => x.charCodeAt(0))
  node.remove()
  return data
}
try {
  globalThis.museComparison = await loadModel(ort, bytes('runtime'), bytes('model'))
  document.getElementById('status').textContent = 'Wait for “Speak now” before you start.'
  // esbuild inlines this import into the single offline bundle.
  await import('./lab.mjs')
} catch (error) {
  document.getElementById('status').textContent = 'Model unavailable. Open this file in desktop Chrome.'
  console.error(error)
}
