"""Run the V2 panel's capture and power callbacks against a mock adapter."""
from pathlib import Path
import subprocess
import tempfile
import unittest


class SquareTouch(unittest.TestCase):
    def test_v2(self):
        board = Path(__file__).resolve().parents[1] / "sdk/esp32/components/muse/boards/board_waveshare_s3_18.c"
        code = board.read_text(encoding="utf-8")
        power = code[code.index("#define CST820_DIS_AUTO_SLEEP"):code.index('#include "muse_amoled_touch.h"')]
        adapter = board.with_name("muse_amoled_touch.h").read_text(encoding="utf-8")
        region = power + adapter[adapter.index("static lv_timer_t *s_input_timer"):adapter.index("static void touch_counters")]
        with tempfile.TemporaryDirectory() as d:
            path = Path(d)
            (path / "touch.inc").write_text(region)
            exe = path / "touch"
            subprocess.run(["gcc", "-std=c11", "-Wall", "-Wextra", "-Werror", "-I", d,
                            str(Path(__file__).with_name("square_touch.c")), "-o", str(exe)], check=True)
            subprocess.run([str(exe)], check=True)
