import { prepare } from './few-shot.mjs'
export async function loadModel(ort, wasm, model) {
  ort.env.wasm.numThreads = 1
  ort.env.wasm.wasmBinary = wasm
  const session = await ort.InferenceSession.create(model, { executionProviders: ['wasm'] })
  async function embed(pcm) {
    const input = new ort.Tensor('float32', pcm, [pcm.length])
    try {
      const { embeddings } = await session.run({ waveform: input })
      try {
        const data = embeddings.data
        if (data.length !== Math.floor(pcm.length / 1280) * 96) throw Error('Unexpected embedding shape')
        return Array.from({ length: data.length / 96 }, (_, i) => data.slice(i * 96, i * 96 + 96))
      } finally {
        embeddings.dispose()
      }
    } finally {
      input.dispose()
    }
  }
  return prepare((await embed(new Float32Array(32000))).at(-1), embed)
}
