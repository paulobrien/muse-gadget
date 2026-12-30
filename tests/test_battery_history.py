# SPDX-License-Identifier: Apache-2.0
"""Exercise the production battery logger against the SDK's host fakes."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
SDK_TESTS = HERE.parent / "sdk" / "esp32" / "tests"


@unittest.skipUnless(shutil.which("gcc") and SDK_TESTS.is_dir(), "needs gcc and SDK host tests")
class BatteryHistoryTest(unittest.TestCase):
    def test_overnight(self):
        for board in ("18", "175C"):
            with self.subTest(board=board), tempfile.TemporaryDirectory() as tmp:
                binary = Path(tmp) / "battery.exe"
                subprocess.run([
                    "gcc", "-std=gnu11", "-Wall", "-Wextra", "-Werror",
                    f"-DCONFIG_MUSE_BOARD_WAVESHARE_S3_{board}=1",
                    "-include", "host_compat.h", "-I.", "-Ibattery_fakes", "-I../components/muse",
                    str(HERE / "battery_history.c"), "../components/muse/muse_battery_policy.c",
                    "-o", str(binary)
                ], cwd=SDK_TESTS, check=True)
                # A fresh process exercises the real boot path, preserving only fake NVS.
                for args in ([], ["restore"], ["cleared"]):
                    subprocess.run([str(binary), *args], cwd=tmp, check=True)
