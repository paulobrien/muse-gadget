// SPDX-License-Identifier: Apache-2.0
import { checkTake, readPhrase, SetupError } from './personal.js'

export function wakeRecorder($, update) {
  const takes = []
  const say = text => { $('takeStatus').textContent = text }
  const stop = stream => stream?.getTracks().forEach(track => track.stop())
  let current, matched = false
  const supported = !!navigator.mediaDevices?.getUserMedia && !!window.MediaRecorder
  if (!supported) say('Microphone recording is unavailable here. Choose four files below.')

  function render(busy) {
    const n = takes.length
    $('record').textContent = current ? 'Cancel recording' : n === 3 ? 'Record practice check' : 'Record example ' + (n + 1) + ' of 4'
    $('record').hidden = !supported || n === 4
    $('record').disabled = busy || !!$('examples').files.length
    $('undoTake').hidden = !n || !!current
    $('clearTakes').hidden = $('undoTake').hidden && !$('examples').files.length
    $('clearTakes').textContent = n ? 'Discard recordings' : 'Clear file selection'
    $('undoTake').disabled = $('clearTakes').disabled = busy
    $('examples').disabled = busy || !!current || !!n
    document.querySelectorAll('.takes span').forEach((el, i) => {
      el.className = i < n ? 'done' : i === n && current ? 'live' : ''
    })
  }
  function cancel() {
    if (!current) return
    const take = current
    current = null
    clearTimeout(take.timer)
    stop(take.stream)
    say('Cancelled. ' + takes.length + ' of 4 recorded.')
    update()
  }
  function clear() {
    cancel()
    takes.length = 0
    matched = false
    $('examples').value = ''
    if (supported) say('Record three examples and one practice check.')
    update()
  }
  $('undoTake').onclick = () => {
    takes.pop()
    matched = false
    say(takes.length + ' of 4 recorded. Repeat the last take.')
    update()
  }
  $('clearTakes').onclick = clear
  $('record').onclick = async () => {
    if (current) return cancel()
    const take = current = {}
    $('avatarResult').hidden = true
    say('Waiting for microphone access…')
    update()
    try {
      take.stream = await navigator.mediaDevices.getUserMedia({ audio: { channelCount: 1 }, video: false })
      if (take !== current) return
      const recorder = new MediaRecorder(take.stream)
      const chunks = []
      await new Promise((resolve, reject) => {
        recorder.ondataavailable = e => chunks.push(e.data)
        recorder.onerror = reject
        recorder.onstop = resolve
        recorder.start()
        say('Speak now. Recording stops after 3 seconds.')
        take.timer = setTimeout(() => {
          if (recorder.state === 'recording') recorder.stop()
          stop(take.stream)
        }, 3000)
      })
      if (take !== current) return
      stop(take.stream)
      say('Checking recording…')
      const file = new Blob(chunks, { type: recorder.mimeType })
      await checkTake(file)
      if (take !== current) return
      if (takes.length === 3) await readPhrase([...takes, file])
      if (take !== current) return
      takes.push(file)
      matched = takes.length === 4
      say(matched ? 'Practice matched. Connect your gadget and install below.' : takes.length + ' of 4 recorded. Ready for the next take.')
    } catch (error) {
      if (take === current) say(error instanceof SetupError ? error.message :
        'Check microphone access in your browser, or choose four audio files below.')
    } finally {
      clearTimeout(take.timer)
      stop(take.stream)
      if (take === current) { current = null; update() }
    }
  }
  $('examples').onchange = () => {
    if (supported) say($('examples').files.length ? 'Using files. Clear the file selection to record here.' : 'Ready to record.')
    update()
  }
  $('wake').addEventListener('toggle', () => { if (!$('wake').open) cancel() })
  document.addEventListener('visibilitychange', () => { if (document.hidden) cancel() })
  window.addEventListener('pagehide', clear)
  return { render, clear, active: () => !!current, files: () => matched ? takes.slice() : Array.from($('examples').files) }
}
