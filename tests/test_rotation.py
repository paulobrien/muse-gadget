"""Run the actual firmware geometry and tilt code without an ESP32."""
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class Rotation(unittest.TestCase):
    def test_rotation(self):
        with tempfile.TemporaryDirectory() as temp:
            exe = Path(temp) / "rotation"
            subprocess.run(["cc", "-std=c11", "-Wall", "-Wextra", "-Werror", "-O2",
                            "-I", ROOT / "sdk/esp32/components/muse",
                            ROOT / "tests/rotation.c", ROOT / "sdk/esp32/components/muse/muse_motion_core.c",
                            "-lm", "-o", exe], check=True)
            subprocess.run([exe], check=True, timeout=20)
