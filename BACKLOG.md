# ESP32 gadget backlog

The current test target is the Waveshare S3-18 using Wi-Fi. Keep Bluetooth voice experiments separate from the daily firmware.

## Next hardware checks

- [ ] Verify the [Wi-Fi conversation build](docs/wifi-conversation.md) on the board. Check greeting on and off, tap to interrupt, hold to speak, follow-ups and the return to voice notes. Restart and confirm both settings persist.
- [ ] Test a new outfit with no idle clip. Verify the breathing portrait, available poses, later upgrade to idle and recovery after an interrupted download.
- [ ] Repeat the overnight battery comparison from a full charge. Record duration, battery percentage, screen state, wake count and firmware revision. Check touch to wake on battery and USB.
- [ ] Collect local turn timings before and after changes. Compare setup, first audible speech, interruptions and echo on the same Wi-Fi connection.

## Maintenance and contributions

- [ ] Test the upstream S3-18 web installer on a backed-up V2 board. Include the revision and backup guidance in both languages. See [firmware distribution](docs/firmware-distribution.md).
- [ ] Prototype a user-confirmed, signed Wi-Fi update with a dedicated release key and a rollback drill on spare hardware.
- [ ] Review outstanding upstream comments and retest changes against the pinned SDK before refreshing the fork. Keep board-specific settings separate from reusable fixes.
- [ ] Verify the phone Wi-Fi setup portal, timeout, cancellation and recovery on a second network. Keep network details and screenshots private.
- [ ] Check that the parent repo pins the tested SDK commit and that a clean checkout reproduces the firmware.

## Parked

- [ ] Evaluate the hybrid Bluetooth voice build on a spare board. Verify backup and recovery first. Booting that profile can clear pairing and Wi-Fi settings.

Keep test notes free of credentials, personal media and recordings. Move verified work to the relevant guide with the tested revision.
