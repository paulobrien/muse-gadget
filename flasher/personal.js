// SPDX-License-Identifier: Apache-2.0
import { crop, extract, score, calibrate } from '../experiments/wake-word/matcher.mjs'

export class SetupError extends Error {}
const hex = bytes => Array.from(bytes, b => b.toString(16).padStart(2, '0')).join('')

export function makePhrase(samples) {
  if (samples.length !== 4) throw new SetupError('Choose four separate recordings of the same phrase.')
  const frames = samples.map(s => {
    if (s.length > 64000) throw new SetupError('Each recording must be four seconds or shorter.')
    return extract(s)
  })
  let templates
  try { templates = frames.map(f => crop(f, f)) }
  catch { throw new SetupError('Say just the phrase in each recording, with 0.32 to 1.8 seconds of clear speech.') }
  const practice = frames.pop()
  templates.pop()
  const {hi} = calibrate(templates, [])
  const cutoff = Math.min(.155, Math.max(.034, hi * 1.16 + .006))
  if (!(hi < .20 && score(templates, practice) < cutoff))
    throw new SetupError('The four examples did not match closely enough. Repeat at a consistent pace and distance.')
  const data = [1, ...templates.map(t => t.length)]
  for (const t of templates) for (const frame of t) data.push(...frame)
  return Uint8Array.from(data)
}

export async function checkTake(file) {
  const ctx = new OfflineAudioContext(1, 1, 16000)
  try {
    const audio = await ctx.decodeAudioData(await file.arrayBuffer())
    if (audio.duration > 4) throw Error()
    const frames = extract(audio.getChannelData(0))
    crop(frames, frames)
  } catch { throw new SetupError('Try again. Say the phrase once for 0.32 to 1.8 seconds, with quiet before and after.') }
}

export async function readPhrase(files) {
  if (files.length !== 4 || files.some(f => !f.size || f.size > 2 * 1024 * 1024))
    throw new SetupError('Choose four short audio files, up to 2 MiB each.')
  const ctx = new OfflineAudioContext(1, 1, 16000)
  const samples = []
  for (const file of files) {
    try {
      const audio = await ctx.decodeAudioData(await file.arrayBuffer())
      if (audio.duration > 4) throw Error()
      samples.push(audio.getChannelData(0))
    } catch { throw new SetupError('Use short recordings in a supported format such as WAV, up to four seconds each.') }
  }
  return makePhrase(samples)
}

export async function writePersonal(query, mode, value, report) {
  const send = async (cmd, expected) => {
    const {state} = await query('personal.' + cmd, '@personal ')
    if (state === expected) return
    throw new SetupError(({
      busy: 'Unlock the paired gadget and finish any call or note, then retry.',
      listening: 'Turn listening off under Settings → Sound before changing the wake phrase.',
      invalid: 'Invalid or inconsistent examples. Check the recordings and try again.',
      storage: 'Could not save the setting. Check device storage.',
    })[state] || 'Update both the flasher and firmware, reconnect and retry.')
  }
  await send('check', 'supported')
  if (mode === 'instructions' || mode === 'resetInstructions') {
    const bytes = new TextEncoder().encode(mode === 'instructions' ? value.trim() : '')
    if (bytes.length > 320 || (!bytes.length && mode === 'instructions'))
      throw new SetupError('Enter instructions up to 320 UTF-8 bytes.')
    await send('notes=' + hex(bytes), 'saved')
    return bytes.length ? 'Instructions saved for future Voice Note sends.' : 'Restored transcript, summary and action items.'
  }
  if (mode === 'phrase') {
    report('Checking examples on this computer…')
    const bytes = await readPhrase(value)
    report('Writing the wake phrase over USB…')
    await send('begin', 'ready')
    let hash = 2166136261
    for (const b of bytes) hash = Math.imul(hash ^ b, 16777619) >>> 0
    for (let i = 0; i < bytes.length; i += 96)
      await send('part=' + i + ',' + hex(bytes.subarray(i, i + 96)), 'received')
    await send('commit=' + hash.toString(16).padStart(8, '0'), 'saved')
  } else if (mode === 'resetPhrase') await send('default', 'saved')
  else throw new SetupError('Unknown setting.')
  return 'Saved. Restart the gadget, then enable ' + (mode === 'phrase' ? 'My phrase' : 'Hey Muse') + ' in Settings → Sound.'
}
