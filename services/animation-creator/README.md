# Private animation updates

This service takes up to six clips supplied by Muse and makes one 192 × 192, 16 fps pack for the Waveshare S3 1.8 V2 and 1.75C (32 MiB). On [firmware 1.4.4](https://muse-gadget-flasher.pages.dev/), **Settings → Avatar → Personal** downloads the portrait directly from Muse. Choose **Enhanced** to use this optional service. Wake phrase setup works independently. The firmware detects a new avatar using the SDK's canonical still path and revision. If Muse publishes a costume without changing either value, the gadget cannot detect it. The service does not generate missing poses, pixel art or speech.

**Status** · Optional community service for the Wi-Fi preview. Deployment uses your own Cloudflare account and may incur charges. See [cost controls](#data-flow-and-cost-controls).

## Get started

1. [Install the firmware, pair in Muse and check a call](../../README.md#get-started). Confirm that **Personal** shows your portrait.
2. Use a private invitation from a host you trust or follow [Deployment](#deployment) to run your own service.
3. In **Gadget settings**, [apply the invitation or service details](../../flasher/README.md#optional-automatic-outfit-updates). Check that **Enhanced** and **Auto updates** are on.

## Everyday use

Keep **Settings → Avatar → Enhanced** selected with **Auto updates** on. Earlier builds use **Settings → Avatar → Source → My Muse**. Leave the gadget online, awake and idle. After a successful refresh the SDK normally waits 15 minutes to check again. Sleeping, calls, poor connectivity and a pending upstream render can delay it. The matching still can appear first. An installed pack plays offline. Normal outfit changes need no USB connection, Windows process or firmware update.

Muse can publish the new still before it renders the video. The gadget then shows the still and waits for a usable clip. If the clip arrives with a second revision, it can take another SDK refresh to appear. A manual sync after the clip becomes available also picks up that revision.

With the board connected from the repository root, use PowerShell 7.

```powershell
$py = '.\.venv\Scripts\python.exe'
& $py animation_sync.py status
& $py animation_sync.py sync
& $py avatar_status.py
```

- `status` reads counters without waking the screen. `watch` observes an update in progress.
- `sync` wakes the gadget, requests an SDK refresh and checks the Worker even with a matching pack on flash. A cache hit reinstalls that pack. An unchanged source normally costs no cloud requests.
- `setup` provisions the service from the Windows profile and starts a sync. Run it once after installing the experimental firmware and pairing. Re-run after clearing pairing, changing accounts or rotating the key.
- `off` erases the service setting on the board. It leaves the existing animation, Windows credentials and cloud deployment intact. Use the [USB workflow](../../docs/local-tools.md#updating-an-outfit) if desired.

`current` means the local pack passed validation. `installed` means the SDK committed a downloaded pack. Compare two awake samples of `avatar_status.py`. Decoded frames should increase with zero errors. A sleeping screen can report zero loaded bytes. The received counter measures MP4 bytes from Muse. The installed counter measures pack bytes staged, so check the final state too.

## Clip coverage

The experimental firmware requests every clip that Muse currently offers for the outfit. All non-empty sets of poses are accepted. Without idle, the S3-18 uses the breathing portrait between available animations. While the catalogue is incomplete the gadget checks again after about 15 minutes when online, awake and idle. A first conversion can take several minutes. The cloud cache retains completed clips across interruptions.

| ID | Muse clip | Playback | Automatic selection |
| --- | --- | --- | --- |
| 0 | idle | Loop | Default, including listening and speaking in live calls at up to 8 fps |
| 1 | waking | Once | Boot and screen wake, if ready |
| 2 | working | Loop | Thinking, including shorter waits |
| 3 | making_something | Loop | After 3 s of thinking (local cue) |
| 4 | waiting_for_subagents | Loop | After 7 s of thinking (local cue) |
| 5 | milestone_level_up | Once | Happy reaction when tapped |

Check `avatar_status.py` while awake. Coverage is a bit mask with one bit per ID. A value of 1 means idle alone and 63 means all six. While idle, send `>avatar.motion.preview=3` in the USB console to preview the making clip for up to eight seconds. Substitute any available ID from the table. One-shot clips return to idle when finished.

## Wake and tap behaviour

Sleep releases the video decoder and its copy of the pack in RAM. The gadget can keep one frame on screen while it reloads the local file. The waking clip is for boot. On a touch wake, the first tap wakes the screen and a second tap on the avatar gives a short bounce. Tapping does not select a different video.

For a frozen avatar, compare two awake samples of `avatar_status.py` a few seconds apart. The `decoded_frames` and `ui_frames` counters should advance. Coverage describes which clips are present, even if the decoder has stopped. Use `animation_sync.py status` to check the separate cloud transfer. The last transfer's byte counts can remain visible after installation.

On the S3-18, the animation task checks for 48 KiB of free DMA-capable internal RAM before starting. It rechecks for 40 KiB once the stack and task have been allocated. If memory is tight it waits a second before retrying. The PSRAM budget for the pack, decoder and other firmware stays unchanged.

## Deployment

Use Node 24, PowerShell 7.4+, Docker Desktop in Linux mode and Wrangler access to a Workers Paid account with Containers, workers.dev and R2 enabled. The deployment script expects one matching account. Review the current login before deploying. Run these commands in this folder.

```powershell
npm ci
npm test
.\tests\Test-AvatarEdges.ps1
.\node_modules\.bin\wrangler.cmd whoami
$email = Read-Host 'Cloudflare login email'
.\Deploy.ps1 -AccountEmail $email
```

For a **new** installation only, add `-FirstDeployment` to the last line. This creates a private `muse-avatar-packs` bucket, adds the 30-day expiration rule for `v1/idle/`, and generates a random 256-bit service key in a Windows user-restricted directory. The deployment uses Worker `muse-avatar-sync` and one basic Container. The existing installation only needs the ordinary redeploy command. After a Worker change, rerun the tests and deploy. A converter change requires a new container image, built by the same command. Existing valid packs are reused. For a deliberate format or filter revision, change the R2 object prefix and its lifecycle rule and request a manual sync.

For the board, follow the [experimental build and flashing steps](../../docs/windows.md#live-voice-and-avatar-profiles), select My Muse, then run `.\.venv\Scripts\python.exe animation_sync.py setup` from the repo root. Check the first sync while the display is awake.

## Hosting for invited friends

Invitations are optional. For an existing deployment, use PowerShell 7 in this directory. The command below adds the invitation registry and a separate administrative secret while leaving the existing converter image in place. On a new deployment use `-FirstDeployment -EnableInvites` instead of `-WorkerOnly`.

```powershell
$email = Read-Host 'Cloudflare login email'
.\Deploy.ps1 -AccountEmail $email -EnableInvites -WorkerOnly
python invites.py check
python invites.py create
python invites.py list
```

**Create** opens a local window. Reveal and copy the code for one friend, share it privately and keep its ID for revocation. Closing the window discards the code. Never send your device key, administrative key, Muse SDK token or a device backup. The recipient should use [Use an invitation](../../flasher/README.md#optional-automatic-outfit-updates) on their own paired device. The host address is visible to invitees. It is absent from the distributed installer.

**List** shows invitation IDs, activation state and today's usage. Run `python invites.py revoke ID` with the 20-character ID to block future requests from that device or cancel an unused code. **Check** creates a temporary invitation, tests redemption, duplicate redemption with the same key, rejection of a different key, an empty guest pack lookup and revocation. It also tests the owner's access. It does not upload artwork or invoke the converter.

Unused codes expire in seven days. The new credential remains valid until revoked. Each credential has its own R2 prefix under the existing 30-day lifecycle. Revocation leaves cached files to expire. The registry retains invitation and key hashes and timestamps for administration. Usage counters older than 31 UTC days are pruned when the next daily counter opens. No Muse login or recording enters this flow. An operator with R2 access can see the converted artwork.

Each invited key can make 240 service requests and 24 conversion attempts per UTC day. The service reserves up to 8 MiB of cache writes per day and 64 MiB over the current and previous 30 UTC days. Retries and failed operations can consume allowances. HTTP 429 indicates a limit. These are per-credential allowances, not an account spending cap. The owner keeps the original cache, credentials and existing behaviour. The administrative secret stays in `invites.local.json` in the protected Windows service directory and in Cloudflare secrets. Keep it separate from the device key.

Test the bundled Worker with synthetic credentials, SQLite and R2 locally using Node 24 after `npm ci`.

```powershell
npm test
.\node_modules\.bin\wrangler.cmd deploy --dry-run --containers-rollout none --outdir .wrangler/invite-test
node tests/runtime.mjs
```

## Data flow and cost controls

1. The board checks the pack against the source hash and pairing binding. A complete match avoids the Worker. On a miss, the board requests `GET /v2/pack/<source>/<mask>` over HTTPS with a separate Bearer credential. The mask is the decimal sum of the available clip bits. The Worker checks authentication before reading R2.
2. A 404 response contains one byte identifying missing clips. The board downloads only those MP4s in 4 KiB ranges and sends them one at a time to `PUT /v2/clip/<source>/<id>`. Each accepted clip returns 204. The source hash is in the path. The Muse token, signed URLs and pairing binding stay off the Worker.
3. Only a missing clip needs FFmpeg. A new outfit can need up to six conversions. The single Container has outbound networking disabled, clears temporary files after conversion and sleeps after 90 seconds of inactivity. Workers, Containers and R2 usage count against the account plan. There is no scheduled polling job.
4. The Worker limits converted idle to 192 KiB, working to 160 KiB and the other four clips to 116 KiB each. It stores converted clips and assembled packs in private R2 under `v1/idle/v2/` with the existing 30-day expiration rule. Raw MP4s are temporary. A second GET assembles the requested set, checking source, lengths, checksums and loop flags. The board validates the result before replacing the installed pack. Cache expiration leaves the board’s copy intact.
5. The original `GET` and `PUT` routes at `/v1/idle/<source>` remain available for older firmware. Deploy the Worker before updating a board to v2.

The hostname and independent device key are in `$HOME\AppData\Local\MuseGadget\AnimationSync\host.txt` and `worker.json`. Wrangler uploads the key as a secret. The board stores it in unencrypted NVS with a hash of the paired Muse VM identifier. Protect USB access and flash dumps. Keep credentials out of logs, Git and command arguments. To rotate, generate a new 32-byte random hex DEVICE_KEY in that protected JSON file, redeploy and run setup again. Never use a Muse token as the service key.

## Troubleshooting

The matte checks for white pixels along at least half of the perimeter and at least two corners. This accommodates close-ups with a sleeve or torso along the lower edge. The colour threshold and feathering are the same for close-ups and centred poses. The offline PowerShell test uses synthetic frames.

A 404 with a missing-clip mask during the initial pack lookup is expected. HTTP 401 suggests a service credential mismatch. HTTP 422 means the converter rejected the clip, for example because the white surround needed by the shared soft-edge filter was missing. HTTP 503 can indicate a busy or starting container. A zero HTTP code can indicate Wi-Fi, TLS, time or memory trouble. The device retries failures with increasing delays while awake and idle. The 2 MiB input limit also depends on free PSRAM. The converter processes up to 10 seconds and the firmware caps a pack at 1 MiB. If the source cannot be converted, retain the personal still and use USB conversion for unusual backgrounds.
