import { extract, crop, fit, matches } from './matcher.mjs'

const $ = (id) => document.getElementById(id)
const examples = [
  'Hey Molly',
  'Hey Molly',
  'Hey Molly',
  'Hey Polly',
  'Hey Marley',
  'Hey Mummy',
  'Hey Ollie',
  'Hey Holly',
  'Hey Muse',
]
const takes = []
const compare = globalThis.museComparison
let profile = null
const canTest = () => banks.length || profile
let banks = [],
  recording = null,
  generation = 0

function message(text, kind = '') {
  $('status').className = kind
  $('status').textContent = text
}
function render() {
  const i = takes.length,
    test = i === examples.length
  $('steps').innerHTML = examples.map((_, j) => (j < i ? '<i class="done"></i>' : '<i></i>')).join('')
  $('stage').textContent = test ? 'Test your detector' : i < 3 ? 'Your wake phrase' : 'Similar sounds'
  $('count').textContent = test ? '9 of 9 recorded' : 'Take ' + (i + 1) + ' of 9'
  $('phrase').textContent = test ? 'Try a fresh example' : '“' + examples[i] + '”'
  $('hint').textContent = test
    ? canTest()
      ? 'Try “Hey Molly” followed by a question. Then try “Hey Dolly” or ordinary speech. Test takes never change the detector.'
      : 'The examples overlapped too much to set a threshold. Reset and repeat in a quieter room using a consistent voice.'
    : i < 3
      ? [
          'Say it naturally, as if talking to your gadget.',
          'Repeat the phrase at a slightly different pace.',
          'Say it once more in your normal voice.',
        ][i]
      : 'Say the words above once, in the same tone as your wake phrase.'
  $('back').disabled = !i || test || !!recording
  $('record').disabled = test && !canTest()
  $('record').className = ''
  $('record').textContent = test ? 'Test phrase' : 'Record example'
  $('time').style.width = '0'
}
function clear(all) {
  generation++
  recording?.cancel()
  recording = null
  for (const take of takes.splice(all ? 0 : -1)) take.fill(0)
  banks = []
  profile = null
  if (compare) $('results').hidden = true
  render()
  message(all ? 'Session cleared.' : 'Ready to repeat this take.')
}

async function capture() {
  if (recording) return
  const token = ++generation
  let stream, recorder, frame, timeout
  const stop = () => {
    clearTimeout(timeout)
    cancelAnimationFrame(frame)
    if (recorder?.state === 'recording') recorder.stop()
    stream?.getTracks().forEach((t) => t.stop())
  }
  recording = { cancel: stop }
  if (compare) $('results').hidden = true
  $('record').disabled = $('back').disabled = true
  $('record').textContent = 'Preparing…'
  message('Waiting for microphone access…')
  try {
    stream = await navigator.mediaDevices.getUserMedia({ audio: { channelCount: 1 }, video: false })
    if (token !== generation) return
    recorder = new MediaRecorder(stream)
    const chunks = []
    const completed = new Promise((resolve, reject) => {
      recorder.ondataavailable = (e) => chunks.push(e.data)
      recorder.onerror = reject
      recorder.onstop = resolve
    })
    const test = takes.length === examples.length,
      duration = test ? 3000 : 2400
    recorder.start()
    const start = performance.now()
    const tick = () => {
      $('time').style.width = Math.min(100, ((performance.now() - start) * 100) / duration) + '%'
      frame = requestAnimationFrame(tick)
    }
    tick()
    timeout = setTimeout(stop, duration)
    $('record').textContent = 'Recording…'
    $('record').className = 'live'
    message('Speak now')
    await completed
    stop()
    if (token !== generation) return
    message('Checking this take…')
    const context = new OfflineAudioContext(1, 1, 16000)
    const buffer = await context.decodeAudioData(await new Blob(chunks).arrayBuffer())
    if (token !== generation) return
    const pcm = buffer.getChannelData(0)
    const frames = extract(pcm)
    if (test) {
      const heard = matches(banks, frames)
      if (compare) {
        const neural = await compare.evaluate(profile, pcm)
        if (token !== generation) return
        $('original').textContent = !banks.length ? 'Unavailable' : heard ? 'Match' : 'No match'
        $('learned').textContent = neural >= 1 ? 'Match' : 'No match'
        $('results').hidden = false
        message('Try again with a similar name or background speech.')
        return
      }
      message(heard ? 'Match · “Hey Molly” detected' : 'No match on this take', heard ? 'good' : '')
      return
    }
    crop(frames, frames)
    const next = [...takes, pcm]
    if (next.length === examples.length) {
      const classic = fit(next.slice(0, 3), next.slice(3))
      if (compare) {
        message('Learning from your nine examples…')
        const fitted = await compare.train(next, () => token === generation)
        if (token !== generation) return
        profile = fitted
      }
      banks = classic
    }
    takes.push(pcm)
    if (next.length === examples.length) {
      takes.forEach((t) => t.fill(0))
      const clean = banks.find((b) => !b.db)
      if (!clean || clean.hi >= clean.lo || profile?.overlap) {
        message(
          canTest()
            ? 'Similar sounds overlapped. Test carefully or reset and repeat.'
            : 'No reliable separation. Try again.',
          'bad',
        )
      } else message('Ready for a test. Your training clips have been cleared.', 'good')
    } else message('Take saved in memory. Ready for the next one.', 'good')
  } catch (error) {
    if (token === generation)
      message(
        error.name === 'NotAllowedError'
          ? 'Allow microphone access in Chrome to record a take.'
          : ['Too quiet', 'Say just the phrase'].includes(error.message)
            ? error.message + '. Try again.'
            : 'Could not record this take. Check your microphone and retry.',
        'bad',
      )
  } finally {
    stop()
    if (token === generation) {
      recording = null
      render()
    }
  }
}
$('record').onclick = capture
$('back').onclick = () => clear(false)
$('reset').onclick = () => clear(true)
window.addEventListener('pagehide', () => clear(true))
document.addEventListener('visibilitychange', () => {
  if (document.hidden && recording) {
    generation++
    recording.cancel()
    recording = null
    render()
    message('Capture cancelled when the tab was hidden.')
  }
})
render()
