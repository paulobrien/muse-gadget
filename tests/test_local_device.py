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

    def test_select_only_one_matching_board(self):
        self.path.write_text(json.dumps(self.config), encoding="utf-8-sig")
        self.assertEqual(muse_usb.device_settings(), ("AABBCC112233", "a" * 64))
        with patch.object(muse_usb, "comports", return_value=[self.port]):
            self.assertEqual(muse_usb.port_name(), "COM42")
        other = SimpleNamespace(vid=0x303A, pid=0x1001, device="COM3", serial_number="112233445566")
        for ports in ([], [other], [self.port, self.port]):
            with patch.object(muse_usb, "comports", return_value=ports), self.assertRaises(SystemExit):
                muse_usb.port_name()
