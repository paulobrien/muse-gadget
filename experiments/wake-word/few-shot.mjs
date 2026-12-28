// Frozen Google speech embeddings, 96 values per 80 ms. Learn a linear
// detector for eight consecutive frames, without updating the network.
import { noisy } from './matcher.mjs'
const width = 8
function dot(a, b) {
  let sum = 0
  for (let i = 0; i < a.length; i++) sum += a[i] * b[i]
  return sum
}
function windows(frames, silence) {
  const z = frames.map((f) => Float32Array.from(f, (x, i) => x - silence[i]))
  return Array.from({ length: Math.max(0, z.length - width + 1) }, (_, start) => {
    const row = new Float32Array(width * 96)
    for (let i = 0; i < width; i++) row.set(z[start + i], i * 96)
    const scale = 1 / (Math.sqrt(dot(row, row)) + 1e-7)
    return row.map((x) => x * scale)
  })
}
function center(pcm) {
  const energy = []
  for (let i = 0; i + 320 <= pcm.length; i += 320) {
    const frame = pcm.subarray(i, i + 320)
    energy.push(dot(frame, frame))
  }
  const threshold = Math.max(...energy) * 0.005
  const loud = (x) => x > threshold
  if (!energy.some(loud)) throw Error('Too quiet')
  return 0.01 * (energy.findIndex(loud) + energy.findLastIndex(loud) + 1)
}
function peak(rows, w) {
  let value = -Infinity,
    row = null
  for (const x of rows) {
    const s = dot(x, w)
    if (s > value) {
      value = s
      row = x
    }
  }
  return { value, row }
}
function weighted(rows, weights) {
  const v = new Float64Array(rows[0].length)
  for (let i = 0; i < rows.length; i++) for (let k = 0; k < v.length; k++) v[k] += weights[i] * rows[i][k]
  return v
}
// Solve dual ridge regression via Cholesky. Every recording contributes
// positive windows or the windows most easily mistaken for a positive.
function ridge(pos, neg, lambda) {
  const x = pos.concat(neg)
  const l = x.map(() => new Float64Array(x.length))
  const y = new Float64Array(x.length)
  for (let i = 0; i < x.length; i++) {
    for (let j = 0; j <= i; j++) {
      let a = dot(x[i], x[j])
      for (let k = 0; k < j; k++) a -= l[i][k] * l[j][k]
      l[i][j] = i === j ? Math.sqrt(a + lambda) : a / l[j][j]
    }
    let a = i < pos.length ? 1 : 0
    for (let j = 0; j < i; j++) a -= l[i][j] * y[j]
    y[i] = a / l[i][i]
  }
  for (let i = x.length - 1; i >= 0; i--) {
    for (let j = i + 1; j < x.length; j++) y[i] -= l[j][i] * y[j]
    y[i] /= l[i][i]
  }
  return weighted(x, y)
}
export function learn(groups, neg, lambda = 1) {
  function train(sets) {
    const pos = sets.flatMap((g) => g.focus)
    const average = weighted(
      pos,
      pos.map(() => 1 / pos.length),
    )
    const hard = (w) => neg.map((f) => peak(f, w).row)
    const first = hard(average)
    return ridge(pos, first.concat(hard(ridge(pos, first, lambda))), lambda)
  }
  const w = train(groups)
  const miss = Math.max(...neg.map((f) => peak(f, w).value))
  const heldOut = groups.map((g, i) => peak(g.clean, train(groups.filter((_, j) => j !== i))).value)
  const low = Math.min(...heldOut)
  const cut = Math.max(miss + 0.04, (miss + low) / 2)
  if (!Number.isFinite(cut) || cut <= 0) throw Error('Insufficient examples')
  return { w, cut, overlap: low <= miss }
}
export function prepare(silence, embed) {
  async function features(pcm) {
    const padded = new Float32Array(pcm.length + 6400)
    padded.set(pcm)
    return windows(await embed(padded), silence)
  }
  async function train(takes, valid = () => true) {
    const groups = [],
      neg = []
    for (const [i, pcm] of takes.entries()) {
      const focus = []
      let clean
      const mid = Math.round(center(pcm) / 0.08)
      for (const db of [0, 34, 29, 24, 19, 14]) {
        if (!valid()) throw Error('Session cleared')
        const rows = await features(noisy(pcm, i < 3 ? 85 + 15 * i : i - 2, db))
        if (i < 3) {
          if (!db) clean = rows
          focus.push(...rows.slice(Math.max(mid - 1, 0), mid + 2))
        } else neg.push(rows)
      }
      if (i < 3) groups.push({ focus, clean })
    }
    return learn(groups, neg)
  }
  async function evaluate(profile, pcm) {
    const rows = await features(pcm)
    return peak(rows, profile.w).value / profile.cut
  }
  return { train, evaluate }
}
