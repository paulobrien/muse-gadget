// Local screening experiment. 16 kHz float mono, 25 ms frames every 20 ms.
const N = 512,
  bands = 24,
  dim = 12
const cos = (x) => Math.cos(2 * Math.PI * x)
const lookup = (n, fn) => Float64Array.from({ length: n }, (_, i) => fn(i))
const win = lookup(400, (i) => 0.54 - 0.46 * cos(i / 399))
const re = lookup(256, (i) => cos(i / N)),
  im = lookup(256, (i) => -Math.sin((2 * Math.PI * i) / N))
const mel = (hz) => Math.log(1 + hz / 700)
const bin = lookup(257, (i) => ((mel((i * 16000) / N) - mel(125)) / (mel(7500) - mel(125))) * (bands + 1))
const dct = lookup(bands * dim, (i) => cos(((1 + Math.floor(i / bands)) * ((i % bands) + 0.5)) / (2 * bands)))

function frame(input, at) {
  const x = new Float64Array(N),
    y = new Float64Array(N)
  let power = 0
  for (let i = 0, j = 0; i < N; i++) {
    if (i < 400) {
      const a = input[i + at]
      power += a * a
      x[j] = win[i] * (a - 0.97 * (input[i + at - 1] || 0))
    }
    let m = N >> 1
    while (j & m) {
      j ^= m
      m >>= 1
    }
    j |= m
  }
  for (let n = 1; n < N; n *= 2)
    for (let i = 0; i < N; i += 2 * n)
      for (let j = 0; j < n; j++) {
        const k = (j * N) / (2 * n),
          a = i + j,
          b = a + n
        const u = re[k] * x[b] - im[k] * y[b],
          v = re[k] * y[b] + im[k] * x[b]
        x[b] = x[a] - u
        y[b] = y[a] - v
        x[a] += u
        y[a] += v
      }
  const spec = new Float64Array(bands + 2)
  for (let i = 1; i < 256; i++) {
    const f = bin[i],
      j = Math.floor(f)
    if (j < 0 || j > bands) continue
    const p = x[i] * x[i] + y[i] * y[i]
    spec[j] += p * (1 - (f - j))
    spec[j + 1] += p * (f - j)
  }
  let sum = 1e-7
  for (let i = 1; i <= bands; i++) sum += spec[i]
  for (let i = 1; i <= bands; i++) spec[i] = Math.log(0.0001 + spec[i] / sum)
  const v = new Float64Array(dim)
  for (let i = 0; i < dim; i++) for (let j = 0; j < bands; j++) v[i] += spec[j + 1] * dct[i * bands + j]
  const scale = 100 / Math.max(0.001, Math.hypot(...v))
  return { v: Int8Array.from(v, (x) => Math.round(x * scale)), power }
}
export function extract(input) {
  const frames = []
  for (let i = 0; i + 400 <= input.length; i += 320) frames.push(frame(input, i))
  return frames
}
export function crop(frames, ref) {
  let max = 0
  for (const f of ref) max = Math.max(max, f.power)
  if (max < 0.004) throw Error('Too quiet')
  const audible = (f) => f.power > max * 0.005
  const result = frames.slice(ref.findIndex(audible), ref.findLastIndex(audible) + 1)
  if (result.length < 16 || result.length > 90) throw Error('Say just the phrase')
  return result.map((f) => f.v)
}

// Subsequence DTW. New paths can start on every frame. At most two input
// frames per reference step or two reference frames per input step.
function scan(template) {
  const m = template.length
  let prev = new Float64Array(m + 1).fill(Infinity),
    older = prev.slice()
  let prior = new Float64Array(m + 1).fill(Infinity)
  prev[0] = older[0] = 0
  return ({ v, power }) => {
    const row = new Float64Array(m + 1),
      d = new Float64Array(m + 1)
    for (let j = 1; j <= m; j++) {
      const t = template[j - 1]
      let dist = 0
      for (let i = 0; i < dim; i++) dist += (t[i] - v[i]) ** 2
      d[j] = power < 0.00004 ? 1 : dist / 20000
      row[j] = Math.min(
        prev[j - 1] + d[j],
        older[j - 1] + (prior[j] + d[j]) * 0.5 + 0.025,
        j < 2 ? Infinity : prev[j - 2] + d[j - 1] + d[j] + 0.05,
      )
    }
    older = prev
    prev = row
    prior = d
    return row[m] / m
  }
}
export function score(templates, frames) {
  const match = templates.map(scan)
  let best = Infinity
  for (const f of frames) {
    const scores = match.map((step) => step(f)).sort((a, b) => a - b)
    best = Math.min(best, (scores[0] + scores[1]) / 2)
  }
  return best
}
export function calibrate(templates, negatives) {
  const positive = templates.map((t, i) =>
    score(
      templates.filter((_, j) => j !== i),
      t.map((v) => ({ v, power: 1 })),
    ),
  )
  const negative = negatives.map((n) => score(templates, n))
  const hi = Math.max(...positive),
    lo = Math.min(...negative)
  // A single outlying take can eliminate the entire clean profile. Keep
  // the stricter side of the contrast limit and report the overlap.
  const cut = hi < lo ? (hi + lo) / 2 : lo * 0.95
  return { hi, lo, cut }
}

export function noisy(x, seed, db, other = null) {
  if (!db) return x
  const noise = () => {
    seed = (Math.imul(1664525, seed) + 1013904223) >>> 0
    return (seed / 4294967296 - 0.5) * Math.sqrt(12)
  }
  const rms = (arr) => Math.sqrt(arr.reduce((s, v) => s + v * v, 0) / arr.length)
  const gain = (rms(x) * 10 ** (-db / 20)) / (other ? rms(other) : 1)
  return x.map((v, i) => v + gain * (other ? other[(i + seed) % other.length] : noise()))
}

// Reject profiles that cannot recognise at least two of their three
// enrollment examples below the contrast limit. Report leave-one-out
// overlap separately. Only fresh tests measure recognition.
export function fit(positive, negative, levels = [0, 34, 29, 24, 19, 14]) {
  if (positive.length !== 3 || negative.length !== 6)
    throw Error('Expected three repetitions and six contrasts')
  const reference = positive.map((x) => extract(x))
  const banks = []
  for (const db of levels) {
    const model = positive.map((x, i) => crop(extract(noisy(x, 85 + i * 15, db)), reference[i]))
    const neg = negative.map((x, i) => extract(noisy(x, i + 1, db)))
    const bounds = calibrate(model, neg)
    const hits = model.filter(
      (t) =>
        score(
          model,
          t.map((v) => ({ v, power: 1 })),
        ) < bounds.cut,
    ).length
    if (hits >= 2 && Number.isFinite(bounds.lo)) banks.push({ model, ...bounds, db })
  }
  return banks
}
export function matches(banks, frames) {
  return banks.some((b) => score(b.model, frames) < b.cut)
}
