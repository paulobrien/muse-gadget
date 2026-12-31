"Verify the SDK routing policy with a host compiler and no physical radio."
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import tempfile
import unittest

from ble_monitor import event

ROOT = Path(__file__).resolve().parents[1]
MG = ROOT / "sdk/esp32/components/muse_gadget_ble"
CC = shlex.split(os.environ.get("CC", "cc"))


class BluetoothRoute(unittest.TestCase):
    @unittest.skipUnless(shutil.which(CC[0]), "requires a host C compiler")
    def test_routes(self):
        with tempfile.TemporaryDirectory() as tmp:
            exe = Path(tmp) / ("route.exe" if os.name == "nt" else "route")
            subprocess.run([*CC, "-std=c11", "-Wall", "-Werror", "-I", str(MG / "include"),
                            str(ROOT / "tests/ble-route.c"), str(MG / "mg_route.c"), "-o", str(exe)],
                           check=True)
            subprocess.run([str(exe)], check=True)

    def test_hybrid_defaults_do_not_claim_saved_notes(self):
        overlay = (ROOT / "sdkconfig.hybrid").read_text().splitlines()
        self.assertIn("CONFIG_MUSE_GADGET_BLE_AUDIO=y", overlay)
        self.assertIn("CONFIG_MUSE_GADGET_BLE_ROUTE_AUTO=y", overlay)
        self.assertIn("# CONFIG_MUSE_GADGET_BLE_QUEUE is not set", overlay)
        for flag in ("GADGET_BLE_QUEUE", "GADGET_BLE_STANDALONE", "GADGET_AUTOMATION",
                     "LONG_NOTES", "COMMUNITY_OTA"):
            self.assertNotIn("CONFIG_MUSE_" + flag + "=y", overlay)

    def test_passive_monitor(self):
        self.assertEqual(event(b"\x1b[0;32mI (200) mg.voice: press goes to ble\x1b[0m\r\n"), "Talk route ble")
        self.assertEqual(event(b"I (56) mg.call: asked -> connecting"), "Live call connecting")
        self.assertEqual(event(b"mg.play: av play end: t=4023 span=33 underruns=2 new=0"),
                         "Playback ended at 4023 ms, 2 underruns")
        self.assertEqual(event(b"mg.voice: capture over: 2.0 s, 8000 bytes, 0 still held for the link"),
                         "Captured 2.0 s, 8000 bytes, 0 pending")
        self.assertIn("discarded", event(b"mg.voice: held live turn: not proven and ready in time and no clip queue: discarded"))
        self.assertIsNone(event(b"mg.voice: press goes to ble_extra"))
        self.assertIsNone(event(b"unknown: mg.call: none -> live"))
        self.assertIsNone(event(b"mg.ble: status: private data"))
        self.assertEqual(event(b"mg.voice: press goes to wifi private data"), "Talk route wifi")
