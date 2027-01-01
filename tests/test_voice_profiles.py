"""Offline checks for the S3-18 voice profiles and filtered serial monitor."""
from pathlib import Path
import unittest

import flash_muse as flash
from muse_usb import echo_summary, live_event


class VoiceProfiles(unittest.TestCase):
    def setUp(self):
        root = Path(flash.__file__).parent
        self.live = (root / 'sdkconfig.live-voice').read_text().splitlines()
        self.experimental = self.live + (root / 'sdkconfig.avatars').read_text().splitlines()
        self.probe = self.experimental + ['CONFIG_MUSE_VOICE_ECHO_PROBE=y']
        self.aec = [s for s in self.experimental if 'SOFTWARE_AEC' not in s]
        self.aec += ['CONFIG_MUSE_VOICE_SOFTWARE_AEC=y', 'CONFIG_MUSE_VOICE_AEC_REF_DELAY_CHUNKS=2']

    def test_matching_profile(self):
        self.assertIn('CONFIG_MUSE_TAP_TO_INTERRUPT=y', self.live)
        for build, cfg in [(flash.LIVE, self.live), (flash.EXPERIMENTAL, self.experimental),
                           (flash.PROBE, self.probe), (flash.AEC[2], self.aec)]:
            flash.verify_voice_profile(build, cfg)

    def test_amoled_fallback_requires_full_features_and_exclusive_note_storage(self):
        config = set(self.experimental)
        config.remove('CONFIG_SPIRAM_MALLOC_ALWAYSINTERNAL=1024')
        config.update({'CONFIG_SPIRAM_MALLOC_ALWAYSINTERNAL=64', 'CONFIG_GADGET_SDK_TOKEN=""',
                       'CONFIG_MUSE_AVATAR_ANIMATIONS_PACK=""', 'CONFIG_HOMEHUB_OTA_ENABLED=y',
                       'CONFIG_BOOTLOADER_APP_ROLLBACK_ENABLE=y', 'CONFIG_MUSE_WAKEWORD_EXECUTORCH="y"',
                       '# CONFIG_MUSE_GADGET_BLE_SMP is not set', '# CONFIG_MUSE_GADGET_BLE_QUEUE is not set'})
        flags = {'S3_CONVERSATION', 'LONG_NOTES', 'WAKEWORD_ENABLE', 'COMMUNITY_OTA', 'HATCH_COMPACT_BUFFERS',
                 'BOARD_WAVESHARE_S3_18', 'AMOLED_BT_VOICE', 'GADGET_BLE_AUDIO', 'GADGET_BLE_LIVE_CALL',
                 'GADGET_BLE_ROUTE_WIFI_FIRST', 'GADGET_KEEP_WIFI_OWNER', 'GADGET_BLE_LC3',
                 'WAKEWORD_STARTS_CALL', 'SCREEN_ROTATION', 'MOTION_GESTURES', 'LATEST_REPLY', 'BOOTGUARD'}
        config.update('CONFIG_MUSE_' + opt + '=y' for opt in flags)
        flash.verify_conversation(config, wake_word=True, bluetooth_voice=True)
        round_board = 'CONFIG_MUSE_BOARD_WAVESHARE_S3_175C=y'
        fallback = config - {'CONFIG_MUSE_BOARD_WAVESHARE_S3_18=y'}
        flash.verify_conversation(fallback | {round_board}, wake_word=True, bluetooth_voice=True)
        for bad in (config | {round_board}, fallback | {'CONFIG_MUSE_BOARD_WAVESHARE_S3_175=y'}):
            with self.assertRaises(SystemExit):
                flash.verify_conversation(bad, wake_word=True, bluetooth_voice=True)
        with self.assertRaises(SystemExit):
            flash.verify_conversation(config, wake_word=True)
        for flag in flags:
            with self.subTest(missing=flag), self.assertRaises(SystemExit):
                flash.verify_conversation(config - {'CONFIG_MUSE_' + flag + '=y'},
                                          wake_word=True, bluetooth_voice=True)
        for opt in ('BLE_QUEUE', 'BLE_SMP', 'BLE_STANDALONE', 'AUTOMATION', 'TEST_BUILD'):
            with self.subTest(forbidden=opt), self.assertRaises(SystemExit):
                flash.verify_conversation(config | {'CONFIG_MUSE_GADGET_' + opt + '=y'},
                                          wake_word=True, bluetooth_voice=True)

    def test_mismatch_stops_before_flash(self):
        for build, cfg in [(flash.EXPERIMENTAL, self.probe), (flash.LIVE, self.aec),
                           (flash.PROBE, self.experimental), (flash.AEC[2], self.probe),
                           (flash.AEC[3], self.aec), (flash.AEC[2], self.experimental),
                           (flash.LIVE, self.live + ['CONFIG_MUSE_VOICE_SOFTWARE_AEC=y']),
                           (flash.PROBE, self.probe + ['CONFIG_MUSE_VOICE_SOFTWARE_AEC=y']),
                           (flash.LIVE, [s for s in self.live if 'TAP_TO_INTERRUPT' not in s])]:
            with self.subTest(build=build), self.assertRaises(SystemExit):
                flash.verify_voice_profile(build, cfg)

    def test_wake_build_requires_explicit_selection_and_long_notes(self):
        wake = [s for s in self.experimental if "ALWAYSINTERNAL" not in s]
        wake += ["CONFIG_MUSE_WAKEWORD_ENABLE=y", "CONFIG_SPIRAM_MALLOC_ALWAYSINTERNAL=64",
                 "CONFIG_MUSE_LONG_NOTES=y", 'CONFIG_MUSE_WAKEWORD_EXECUTORCH="y"',
                 "CONFIG_MUSE_COMMUNITY_OTA=y"]
        flash.verify_voice_profile(flash.EXPERIMENTAL, wake, wake_word=True)
        with self.assertRaises(SystemExit):
            flash.verify_voice_profile(flash.EXPERIMENTAL, wake)
        for key in wake[-5:]:
            with self.subTest(key=key), self.assertRaises(SystemExit):
                flash.verify_voice_profile(flash.EXPERIMENTAL, [s for s in wake if s != key], wake_word=True)


class FilteredEvents(unittest.TestCase):
    def test_echo_suggestion_needs_consistent_measurements(self):
        self.assertIsNone(echo_summary([]))
        for delays in ([48, 48], [44, 100, 140], [52, 56, 56, 116, 124]):
            self.assertIn("Keep half duplex", echo_summary(delays))
        self.assertIn("2 x 20 ms", echo_summary([48, 52, 52, 148]))
        self.assertIn("2 x 20 ms", echo_summary([56, 60, 60, 64]))
        self.assertIn("3 x 20 ms", echo_summary([60, 60, 64]))

    def test_only_known_events_and_numbers(self):
        for line, expected in [
            (b'muse_call: barge-in from the device: the reply cancelled', 'Reply interrupted on gadget'),
            (b'muse_voice: call: full duplex (software echo cancellation)', 'Call full duplex with software echo cancellation'),
            (b'muse_voice: call: half duplex (push-to-talk)', 'Call half duplex'),
            (b'muse_voice: echo probe: delay=52 ms correlation=87%', 'Echo delay 52 ms, correlation 87%'),
            (b'muse_voice: echo probe: inconclusive', 'Echo delay inconclusive'),
            (b'muse_aec: software AEC ready: reference delay 40 ms', 'Echo cancellation ready, reference delay 40 ms'),
            (b'muse_aec: software AEC unavailable', 'Echo cancellation unavailable, using half duplex'),
        ]:
            with self.subTest(line=line):
                self.assertEqual(live_event(b'I (421) ' + line + b' private-text'), expected)

    def test_no_raw_text_or_out_of_range_values(self):
        for line in (b'muse_voice: reply contents', b'muse_call: an unrecognised call identifier',
                     b'muse_voice: echo probe: delay=999 ms correlation=99%',
                     b'muse_voice: echo probe: delay=48 ms correlation=200%',
                     b'muse_aec: software AEC ready: reference delay 23 ms'):
            self.assertIsNone(live_event(line))
