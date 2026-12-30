# EchoMuse ideas for the gadget and watch

[Hugo's post](https://x.com/Hugopvigo/status/2138213506570666321) describes [EchoMuse 3.5.1](https://github.com/Hugopvigo/EchoMuse/tree/v3.5.1) for an Echo Show 5 running LineageOS. This is a source review. The APK was not installed. The experiments below are proposals.

## First choice for both ESP32 boards

Add a three-second **Test Hey Muse** screen. [EchoMuse measures a peak and a short history](https://github.com/Hugopvigo/EchoMuse/blob/v3.5.1/app/src/main/java/io/echomuse/app/service/WakeTest.kt) and [blocks calls while tuning](https://github.com/Hugopvigo/EchoMuse/blob/v3.5.1/app/src/main/java/io/echomuse/app/service/EchoMuseService.kt#L1310). Its sensitivity presets match ours.

Use [the runner score hook](../sdk/esp32/components/muse_wakeword/include/ww_runner.h) at its native 30 ms cadence. Show the peak five-sample mean and mark the real detector trigger, respecting [warm-up and cooldown](../sdk/esp32/components/muse_wakeword/ww_detector.h). Compare the existing cutoffs of 0.26, 0.22 and 0.13 on the same utterance. Do a quiet-room trial and a background-TV trial before recommending a more sensitive setting. Suppress calls, messages and pre-roll forwarding in test mode. Keep scores in memory only and restore the previous microphone policy on exit. This tunes the existing phrase. A new phrase still needs a suitable model.

## First choice for the Active 3 Premium

[EchoMuse prepares a connection for one owner and target](https://github.com/Hugopvigo/EchoMuse/blob/v3.5.1/app/src/main/java/io/echomuse/app/service/LinkCoordinator.kt) and [can reopen it before call admission](https://github.com/Hugopvigo/EchoMuse/blob/v3.5.1/app/src/main/java/io/echomuse/app/service/EchoMuseService.kt#L1604-L1623). Our [relay](https://github.com/paulobrien/muse-gadget-amazfit/blob/main/voice/server.py) already overlaps connection setup with recording and upload. The local checkout gives a prepared connection 35 seconds. Keep this short lifetime on paid infrastructure.

First group comparable requests by mediaReused, lookupReused and controlReused. Compare Stop to first playback, setup failures and later playback gaps separately. In simulation, expire a connection before claim, between claim and admission, and after admission. Only consider one fresh connection when the relay can prove no admission was sent. Preserve the current no-resubmission rule for ambiguous failures. This experiment addresses start latency and failures. It cannot remove the watch player's file boundaries.

## Other useful ideas

- [Quick actions](https://github.com/Hugopvigo/EchoMuse/blob/v3.5.1/app/src/main/java/io/echomuse/app/service/CallCoordinator.kt#L63-L74) use the caller's transcript. The [ESP32 parser](../sdk/esp32/components/muse/muse_voice_call_core.c) receives this event too. Try exact phrases for volume, brightness and ending a call. Use the complete utterance before the UI shortens it. Reject quotes, longer requests and ambiguous matches. This depends on online transcription.
- [Standby motion](https://github.com/Hugopvigo/EchoMuse/blob/v3.5.1/app/src/main/java/io/echomuse/app/ui/StandbyMotion.kt) periodically shifts static elements. A dim clock with small shifts and local timers would make sense on USB power. Keep battery sleep unchanged. Verify the clock after a cold boot before promising an offline alarm.
- [Local web companion](https://github.com/Hugopvigo/EchoMuse/blob/v3.5.1/app/src/main/java/io/echomuse/app/integrations/MetersHttpServer.kt) suggests a short, user-initiated settings session reached through our existing QR setup. Start with non-secret preferences such as display, wake sensitivity and quiet hours. Exclude credentials, private notes and recordings.
