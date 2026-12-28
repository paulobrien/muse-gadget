"""Offline checks for device selection. These never open a serial port."""
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import muse_usb


class DeviceSelection(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "device.json"
        target = patch.object(muse_usb, "DEVICE_FILE", self.path)
        target.start()
        self.addCleanup(target.stop)
        self.config = {"usb_serial": "aabbcc112233", "original_sha256": "A" * 64}
        self.port = SimpleNamespace(vid=0x303A, pid=0x1001, device="COM42",
                                    serial_number="AA:BB:CC:11:22:33")

    def test_missing_or_invalid_settings_stop_usb_access(self):
        with self.assertRaises(SystemExit):
            muse_usb.device_settings()
        for invalid in ({"usb_serial": ""}, {"original_sha256": "bad"}, {"token": "unused"}):
            self.path.write_text(json.dumps(self.config | invalid), encoding="utf-8")
            with self.assertRaises(SystemExit):
                muse_usb.device_settings()

    def test_clock_only_targets_supported_muse_models(self):
        with patch.object(muse_usb, "comports", return_value=[self.port]), \
             patch.object(muse_usb, "connect") as connect:
            with self.assertRaises(SystemExit):
                muse_usb.set_clock("COM1")
            connect.assert_not_called()
            serial = connect.return_value.__enter__.return_value
            serial.read_until.return_value = b'@status {"board":"another gadget"}\n'
            with patch.object(muse_usb.time, "monotonic", side_effect=[0, 1, 6]), self.assertRaises(SystemExit):
                muse_usb.set_clock("COM42")
            serial.write.assert_called_once_with(b"\n>status\n")
            for model in ("1.75C", "1.8"):
                serial.write.reset_mock()
                serial.read_until.side_effect = [
                    b'@status broken\n',
                    b'@status {"board":"Waveshare ESP32-S3-Touch-AMOLED-' + model.encode() + b'"}\n',
                    b'@clock set\r\n',
                ]
                with patch("builtins.print"):
                    muse_usb.set_clock("COM42")
                self.assertEqual(serial.write.call_count, 2)
                self.assertRegex(serial.write.call_args.args[0], rb"^\n>clock=\d+,-?\d+\n$")

    def test_select_only_one_matching_board(self):
        self.path.write_text(json.dumps(self.config), encoding="utf-8-sig")
        self.assertEqual(muse_usb.device_settings(), ("AABBCC112233", "a" * 64))
        with patch.object(muse_usb, "comports", return_value=[self.port]):
            self.assertEqual(muse_usb.port_name(), "COM42")
        other = SimpleNamespace(vid=0x303A, pid=0x1001, device="COM3", serial_number="112233445566")
        for ports in ([], [other], [self.port, self.port]):
            with patch.object(muse_usb, "comports", return_value=ports), self.assertRaises(SystemExit):
                muse_usb.port_name()
