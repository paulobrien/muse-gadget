// This dedicated worker gets only a single-use code and a device-key hash.
// It never receives USB data, an SDK token, a backup or the device key.
self.onmessage = async ({data}) => {
  const parts = /^M1\.([a-z0-9-]{1,63})\.([a-f0-9]{48})$/.exec(data.code)
  if (!parts || !/^[a-f0-9]{64}$/.test(data.digest)) return self.postMessage(400)
  try {
    const result = await fetch('https://muse-avatar-sync.' + parts[1] + '.workers.dev/v1/invites/redeem', {
      method: 'POST', redirect: 'error', credentials: 'omit', cache: 'no-store', referrerPolicy: 'no-referrer',
      headers: {Authorization: 'Bearer ' + parts[2], 'Content-Type': 'text/plain'}, body: data.digest
    })
    self.postMessage(result.status)
  } catch { self.postMessage(0) }
}
