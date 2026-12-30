# Personal wake phrase experiment

This local Chrome lab tests whether a few examples can recognise "Hey Molly" from the same speaker. It never opens a serial port, triggers a Muse message or changes the installer. It is deliberately separate from the flasher build.

## Film a local “Hey Molly” demo on the round 1.75C

The separate 1.3.11 trial firmware includes an on-device matcher. The normal wake setting still uses “Hey Muse”. Leave that setting **off** during the demo. This experiment is intended for a supervised recording with a trusted USB host. Anyone with console access can operate it.

1. Connect the paired round gadget over USB. Leave it online on the avatar screen with sound on and quiet mode off. Close other serial monitors.
2. From the repository root, run `.\.venv\Scripts\pythonw.exe experiments\wake-word\molly_demo.py --port COM18` with the actual USB port. The controller uses Tk and pyserial.
3. Click **Train**. Wait for the two-second countdown, then say “Hey Molly” once when **Speak now** appears. Leave a little silence at the end. Repeat until the trainer shows three saved examples. Each take captures 2.3 seconds on the gadget.
4. Click **Practice** and say the phrase. The device must match it locally before a live take is allowed. If it misses, repeat or clear and retrain in a quiet room.
5. Once practice passes, unplug and open **Settings → Sound → Filming mode** on the gadget. Turn it on and return to Molly. Alternatively, click **Start filming** in the trainer and wait for **Ready to unplug**. **Arm one call** still gives one 90-second opportunity on USB.
6. Say “Hey Molly”, wait for the call to connect and ask your question. Each detection can start a real Muse call. End the call on the gadget and wait two seconds before the next take. Keep Wi-Fi available.
7. Switch **Filming mode** off in Sound or turn off the screen. Filming keeps the screen awake on Home for up to 15 minutes. Leaving Home pauses detection. Locking, muting, quiet mode and starting Voice Notes end the session.

The practised profile survives unplugging and closing the trainer. You can start another session from Sound on battery for 30 minutes after training or the last session. Click **Clear** while connected or reboot to erase it sooner. The gadget stores no permanent voice profile. Without a successful practice run, unplugging discards the examples.

If you see **Too quiet**, check the two times underneath. **Total** measures the time from the USB capture request to the result, excluding the countdown. **Prompt** measures how long the desktop observed the recording state. A missed or very short prompt suggests delayed status delivery. If both times are around 2.3 seconds, try speaking closer to the round gadget. These times are estimates from the PC. The trainer receives no audio.

Run `python experiments/wake-word/test_trainer.py` with Tk and pyserial to check countdown timing and retry behaviour using simulated USB replies.

The gadget computes 12 cepstral coefficients every 20 ms and compares them with the three examples using dynamic time warping. It learns the sound of whatever you repeat. Similar names can trigger it. There is no speaker authentication. The trainer reads status and scores only. Enrolment and practice never post a call or a note. Voice features live in volatile gadget memory.

### Check the filming controls offline

From the repository root, run `python experiments/wake-word/test_filming.py` with a C11 compiler available as `cc` or via `CC`. The test uses the SDK's simulated clock, microphone, power state and call queue. It checks menu activation, repeated calls, playback suppression, timeout, lock, mute, screen-off and profile expiry. A repeatable noise burst exercises the state machine. Test recognition quality separately with your own voice.

## Try the browser lab

With the flasher dependencies installed (`npm ci --prefix flasher`), run `node experiments/wake-word/build.mjs` from the repository root. Open `.local/Muse-Wake-Lab.html` in desktop Chrome. The standalone file has no network dependencies.

1. Click **Record example**, allow microphone use and wait for **Speak now**. Say the displayed words once. There are three positive examples and six similar phrases. Undo repeats a take during enrolment.
2. Use **Test phrase** for each trial. Try the wake phrase alone, then immediately followed by a question. Count hits out of ten fresh takes at each distance. Try similar names, speech without the phrase and a room with someone else speaking. Check for false matches as well as misses.
3. Reset or close the page to discard the session. The lab keeps clips in memory while enrolling, clears training samples after fitting, and retains the derived templates for testing. No export, storage or upload is implemented. No test take is used for training. A warning means a held-out example scored too close to a contrast or the clean profile failed.

The button captures 2.4 seconds per enrolment example or 3 seconds per test. Switching tabs cancels an active take. The browser can remember its microphone permission independently of this page.

## Findings

The [SDK model card](../../sdk/esp32/components/muse_wakeword/models/README.md) describes a synthetic training set, a PyTorch model and a quantised ExecuTorch export. The [runner contract](../../sdk/esp32/components/muse_wakeword/ww_model.h) fixes the input layout, quantisation and six streaming states. The [build](../../sdk/esp32/components/muse_wakeword/CMakeLists.txt) embeds the model in the signed application. This checkout contains no end-to-end trainer for it. A generic [microWakeWord](https://github.com/OHF-Voice/micro-wake-word) TensorFlow Lite model would need another runner or a compatible export.

This prototype adapts the idea of [multi-example matching](https://arxiv.org/abs/2404.14903). It uses 12 signed bytes per frame of mel-frequency cepstral coefficients from 16 kHz mono audio. Frames last 25 ms with a 20 ms step. Subsequence dynamic time warping compares the temporal pattern at different speaking speeds. Two of three references must agree on average at the same endpoint. A clean profile and five artificial noise levels are calibrated separately against the six contrasts. These features differ from the Muse neural model's inputs.

## Reproduce the screening test

Windows PowerShell with the George, Hazel and Susan English system voices and Node are needed. The fixture generator writes synthetic files under the ignored `.local` directory. Use the following commands from the repository root.

```powershell
powershell.exe -NoProfile -File experiments/wake-word/fixtures.ps1
Push-Location .local/wake-lab
node ../../experiments/wake-word/benchmark.mjs
Pop-Location
```

The 183 synthetic clips cover three voices. Each gets a separate profile using speaking rates 0.85, 1.00 and 1.15 plus six contrasts at 1.00. Testing uses 0.92 and 1.08. The positive set includes two questions that start with the phrase. The experiment reused these test cases during development. These numbers describe a screening test, not independent estimates of field accuracy.

| Condition | Matched target | False matches |
| --- | --- | --- |
| Enrolled voice, clean | 18/18 | 0/102 |
| Same clips with additive hiss at 12, 17, 22, 27 and 35 dB SNR | 89/90 | 0/510 |
| Second synthetic speaker mixed in at nominal 15 dB SNR | 0/18 | 0/102 |
| Other synthetic voices | 6/36 | 0/204 |
| Six calibration contrast phrases at fresh rates | — | 0/36 |

Short negative clips cannot establish false wakes per hour. Matching a voice pattern is unsuitable for authentication. Reference data occupied 4,968 to 6,408 bytes per profile across all six noise levels. This excludes metadata, scratch RAM and code. No ESP32 speed, current or accuracy measurements have been made.

## Compare a pretrained model

Open `.local/Muse-Few-Shot.html` in Chrome. The nine enrolment takes train both detectors, and each new test shows both answers. Try "Hey Molly" from arm's length, "Hey Molly, what time is it?", "Hi Molly", "Hey Wally", and ordinary conversation. Reset and repeat with background speech. If the original profile could not be calibrated it shows **Unavailable**. Keep the detector disabled on the gadget while evaluating false wakes.

The page bundles the [Google speech embedding ONNX conversion](https://huggingface.co/androiddrew/google-speech-embedding-onnx) and [ONNX Runtime Web](https://github.com/microsoft/onnxruntime/tree/v1.23.2/js/web). The comparison includes the model's Apache 2.0 licence and notice and the runtime's MIT licence. It uses a local WebAssembly runtime and needs no server. Training fits a personal linear classifier on top of the frozen network. The network produces 96 numbers per 80 ms. Each decision sees eight consecutive vectors, including the context already captured by the network. The trainer uses the same noise levels as the original, mines the strongest confusing windows from the six contrasts, fits regularised least squares twice and estimates a threshold by withholding each positive take. Test audio never contributes to calibration.

The following are counts from the final JavaScript benchmark. A false match is any negative clip that triggered at least once. The first two columns count recognised wake phrases. Each row uses the same input clips for both detectors.

| Synthetic condition | Original hits | Few-shot hits | Original false matches | Few-shot false matches |
| --- | ---: | ---: | ---: | ---: |
| Clean | 18/18 | 18/18 | 0/102 | 7/102 |
| Hiss | 89/90 | 83/90 | 0/510 | 37/510 |
| Competing speech | 0/18 | 3/18 | 0/102 | 1/102 |
| Different voice | 6/36 | 24/36 | 0/204 | 9/204 |
| Enrolment contrasts at fresh rates | — | — | 0/36 | 0/36 |

All seven clean false matches came from similar phrases. Earlier exploratory Python runs used other thresholds, alignment and augmentation. Their results do not describe the page. The synthetic voice, clip and background sets are small, reused during development and cannot predict real false wakes per hour.

The 2,183,225-byte ONNX model alone exceeds the 1,372,160 bytes remaining in either 4 MiB app slot with the signed 1.1.6 build. That figure excludes a runtime. Quantisation and replacing the model's built-in Fourier transform with device DSP could reduce this. In an exploratory host test, a [53,936-byte MLCommons keyword model](https://github.com/mlcommons/tiny/tree/master/benchmark/training/keyword_spotting/trained_models) with a custom feature reader also struggled with the competing speaker. No model has been flashed or profiled on either board.

### Rebuild the optional comparison

From the project root, install the flasher dependencies as above, then run the following in PowerShell. Downloads stay in the ignored experiment directory. The builder verifies the speech model SHA-256. Only run the last two commands after generating the synthetic WAVs.

```powershell
$models = New-Item -ItemType Directory -Force .local/wake-models
$source = 'https://huggingface.co/androiddrew/google-speech-embedding-onnx'
Invoke-WebRequest "$source/resolve/main/model.onnx" -OutFile (Join-Path $models 'google.onnx')
foreach ($name in 'LICENSE','NOTICE') {
    Invoke-WebRequest "$source/raw/main/$name" -OutFile (Join-Path $models $name)
}
Invoke-WebRequest 'https://raw.githubusercontent.com/microsoft/onnxruntime/v1.23.2/LICENSE' -OutFile (Join-Path $models 'ORT-LICENSE')
npm install --prefix .local/wake-web --ignore-scripts --no-package-lock --save-exact onnxruntime-web@1.23.2
node experiments/wake-word/build-comparison.mjs
Push-Location .local/wake-lab
try { node ../../experiments/wake-word/benchmark.mjs --few-shot } finally { Pop-Location }
```

## Recommended next steps

- Evaluate both detectors with real voices before choosing a design. Include overlapping speech, room reflections, nearby television, and different distances. Reserve fresh speakers and recordings for final evaluation. See [few-shot keyword spotting](https://arxiv.org/abs/2104.01454) for related work.
- Use the gadget microphone for enrolment and evaluation. Have the gadget compute features with the same code used during listening. The browser can guide capture and fit the profile over USB. Keep the signed firmware common to all users. Accept only a bounded, versioned data profile, with physical confirmation, reset and rollback. Treat derived voice features as personal data.
- Start with a counter-only detector that cannot submit audio. Measure false detections over many hours and missed triggers across both boards. Resolve the [long Voice Notes configuration conflict](../../sdk/esp32/components/muse/Kconfig#L939), microphone handoff, quiet hours, mute, lock and unplug behaviour before enabling any voice action.
