const hex = bytes => Array.from(new Uint8Array(bytes), b => b.toString(16).padStart(2, '0')).join('')
const byId = id => document.getElementById(id)
const sleep = ms => new Promise(resolve => setTimeout(resolve, ms))
import { SetupError, writePersonal } from './personal.js'
import { wakeRecorder } from './record.js'
const personal = ['phrase','resetPhrase','instructions','resetInstructions']

export function serviceHost(value) {
  const match = /^(?:https:\/\/)?(muse-avatar-sync\.[a-z0-9-]{1,63}\.workers\.dev)\/?$/.exec(value.trim())
  return match?.[1] || ''
}
export function invitedHost(code) {
  const match = /^M1\.([a-z0-9-]{1,63})\.[a-f0-9]{48}$/.exec(code.trim())
  return match ? 'muse-avatar-sync.' + match[1] + '.workers.dev' : ''
}
async function redeem(code, key) {
  const digest = hex(await crypto.subtle.digest('SHA-256', new TextEncoder().encode(key)))
  const worker = new Worker('redeem.js')
  let timer
  try {
    const status = await new Promise(resolve => {
      timer = setTimeout(() => resolve(0), 20000)
      worker.onmessage = event => resolve(event.data)
      worker.onerror = () => resolve(0)
      worker.postMessage({code,digest})
    })
    if (status === 403) throw new SetupError('Invitation expired, used or revoked. Request a new code from your host.')
    if (status !== 204) throw new SetupError('Could not confirm the invitation. Keep this tab open and retry with the same code.')
  } finally {
    clearTimeout(timer)
    worker.terminate()
  }
}

// A setup-only connection uses the running application's console, never the ROM loader.
export async function configure(port, mode, credentials, report, expectedBoard) {
  await port.open({baudRate:115200})
  let reader, writer
  try {
    await port.setSignals({dataTerminalReady:false, requestToSend:false})
    reader = port.readable.getReader()
    writer = port.writable.getWriter()
    const decoder = new TextDecoder()
    const query = async (word, tag) => {
      let timer
      const exchange = async () => {
        await writer.write(new TextEncoder().encode('\n>' + word + '\n'))
        let text = ''
        for (;;) {
          const {value,done} = await reader.read()
          if (done) throw new SetupError('USB disconnected. Keep this tab open and reconnect the same gadget.')
          text += decoder.decode(value, {stream:true})
          const lines = text.split('\n')
          text = lines.pop().slice(-16384)
          for (const line of lines) {
            const start = line.indexOf(tag)
            if (start < 0) continue
            if (tag === '@clock ') return line.slice(start + tag.length).trim()
            try { return JSON.parse(line.slice(start + tag.length)) } catch {}
          }
        }
      }
      try {
        return await Promise.race([exchange(), new Promise((_, reject) => {
          timer = setTimeout(() => reject(new SetupError('No USB confirmation. Check the running firmware and retry in this tab.')), 8500)
        })])
      } finally { clearTimeout(timer) }
    }
    report('Checking the gadget…')
    await sleep(450)
    const status = await query('status','@status ')
    if (status.board !== expectedBoard || !status.device?.link?.paired)
      throw new SetupError('Connect a paired gadget matching the selected model and finish Muse setup first.')
    if (personal.includes(mode)) return await writePersonal(query, mode, await credentials(), report)
    if (mode === 'clock') {
      const now = new Date()
      const reply = await query('clock=' + Math.floor(now.getTime()/1000) + ',' + (-now.getTimezoneOffset()), '@clock ')
      if (reply !== 'set') throw new SetupError('The gadget did not confirm the time.')
      return 'Clock set to ' + now.toLocaleTimeString() + '. Avatar settings are unchanged.'
    }
    const current = await query('avatar.cloud','@avatar_cloud ')
    if (!current?.state || current.state === 'rejected') throw new SetupError('This firmware does not support avatar setup.')
    if (mode === 'local') {
      const off = await query('avatar.cloud.off','@avatar_cloud ')
      if (off.state !== 'off') throw new SetupError('The gadget did not confirm that sync is off.')
      return 'Automatic updates are off. Existing artwork is unchanged.'
    }
    const avatar = await query('avatar','@avatar ')
    if (avatar.source !== 'personal' || !(avatar.width > 0))
      throw new SetupError('Choose Enhanced (My Muse on older firmware) and wait for your portrait. Then retry.')
    const {host,key} = await credentials()
    if (host !== serviceHost(host) || !host || !/^[a-f0-9]{64}$/.test(key)) throw new SetupError('Check the Worker settings.')
    report('Saving settings over USB…')
    const saved = await query('avatar.cloud.set=' + host + ' ' + key,'@avatar_cloud ')
    if (!saved.state || ['rejected','off'].includes(saved.state))
      throw new SetupError('Setup was rejected. Keep this tab open, check Settings → Avatar and retry.')
    return 'Settings saved. Leave the gadget awake on Wi-Fi while it syncs. The first download can take several minutes.'
  } finally {
    await reader?.cancel().catch(() => {})
    reader?.releaseLock()
    writer?.releaseLock()
    await port.close().catch(() => {})
  }
}

export function avatarSetup(open, leave, expectedBoard) {
  const $ = byId
  const radios = [...document.querySelectorAll('input[name=mode]')]
  const mode = () => radios.find(r => r.checked).value
  let pending, busy = false
  const recorder = wakeRecorder($, update)
  function reset() {
    pending = null
    for (const id of ['serviceKey','invite','hostname']) $(id).value = ''
    $('change').checked = false
    $('avatarResult').hidden = true
    $('destination').textContent = ''
  }
  function update() {
    const m = mode(), host = invitedHost($('invite').value)
    $('own').hidden = m !== 'own'
    $('guest').hidden = m !== 'guest'
    $('privacy').hidden = m === 'local'
    $('changeText').textContent = m === 'local' ? 'Remove any saved animation service from this gadget.' :
      'I trust this service and want to replace any existing sync settings.'
    $('destination').textContent = host ? 'Host · ' + host : 'Only redeem an invitation from someone you trust.'
    const valid = m === 'local' || (m === 'guest' ? !!host :
      !!serviceHost($('hostname').value) && /^[a-f0-9]{64}$/.test($('serviceKey').value.trim()))
    $('apply').disabled = busy || !$('change').checked || !valid || !navigator.serial
    for (const el of [...radios,$('change'),$('hostname'),$('serviceKey'),$('invite'),$('leave')]) el.disabled = busy
    $('syncClock').disabled = busy || !navigator.serial
    for (const id of personal) $(id).disabled = busy || !navigator.serial || !!pending
    const bytes = new TextEncoder().encode($('noteText').value.trim()).length
    $('noteBytes').textContent = bytes + ' / 320 UTF-8 bytes'
    $('instructions').disabled ||= !bytes || bytes > 320
    $('phrase').disabled ||= recorder.files().length !== 4
    $('noteText').disabled = busy
    recorder.render(busy)
    if (recorder.active()) {
      for (const id of ['apply','syncClock',...personal]) $(id).disabled = true
    }
  }
  function report(text) {
    $('avatarResult').hidden = false
    $('avatarResult').textContent = text
  }
  for (const radio of radios) radio.onchange = () => { reset(); update() }
  for (const id of ['hostname','serviceKey','invite']) $(id).oninput = () => {
    $('change').checked = false
    update()
  }
  $('change').onchange = update
  $('leave').onclick = () => { reset(); recorder.clear(); $('noteText').value = ''; leave() }
  $('avatars').onclick = $('afterPair').onclick = () => {
    reset()
    radios[0].checked = true
    open()
    update()
  }
  window.addEventListener('pagehide', reset)
  window.addEventListener('beforeunload', event => {
    if (busy || pending) { event.preventDefault(); event.returnValue = true }
  })
  $('apply').onclick = () => apply(mode())
  $('syncClock').onclick = () => apply('clock')
  $('noteText').oninput = update
  for (const id of personal) $(id).onclick = () => apply(id)
  async function apply(m) {
    if ($(personal.includes(m) ? m : m === 'clock' ? 'syncClock' : 'apply').disabled) return
    busy = true
    update()
    try {
      const port = await navigator.serial.requestPort()
      const result = await configure(port,m,async () => {
        if (personal.includes(m)) return m === 'phrase' ? recorder.files() : $('noteText').value
        if (m === 'own') return {host:serviceHost($('hostname').value),key:$('serviceKey').value.trim()}
        const code = $('invite').value.trim()
        if (pending?.code === code && pending.port !== port)
          throw new SetupError('Reconnect the same gadget to finish this invitation.')
        if (pending?.code !== code) pending = {port,code,key:hex(crypto.getRandomValues(new Uint8Array(32)))}
        report('Confirming invitation…')
        try { await redeem(code,pending.key) }
        catch (error) {
          if (error instanceof SetupError && error.message.startsWith('Invitation expired')) pending = null
          throw error
        }
        return {host:invitedHost(code),key:pending.key}
      },report,expectedBoard)
      if (personal.includes(m)) {
        if (m === 'phrase' || m === 'resetPhrase') recorder.clear()
        else $('noteText').value = ''
      } else if (m !== 'clock') reset()
      report(result)
    } catch (e) {
      report(e instanceof SetupError ? e.message : 'USB setup incomplete. Keep this tab open, connect the gadget and retry.')
    } finally { busy = false; update() }
  }
}
