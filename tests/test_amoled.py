"""Compare both AMOLED microphone indicators with their intended glass geometry."""
import os
from pathlib import Path
import shlex
import subprocess
import sys
import tempfile
import unittest

ESP = Path(__file__).resolve().parents[1] / "sdk/esp32"
sys.path.insert(0, str(ESP / "tests"))
from test_muse_mic_ring import HARNESS, MUSE


class Amoled(unittest.TestCase):
    def verify(self, output, w, h, radius, gap, stroke):
        report, mask = output.split("mask\n")
        self.assertIn("off_painted 0\n", report)
        self.assertIn("windows_match 1\n", report)
        self.assertIn("on 1 gen 1 calls 1 last 1\n", report)
        rows = mask.splitlines()
        self.assertEqual(rows.pop(), "after_off 0 calls 2 last 0")
        self.assertEqual(len(rows), h)
        self.assertEqual(rows, rows[::-1])
        for y, row in enumerate(rows):
            self.assertEqual(len(row), w)
            self.assertEqual(row, row[::-1])
            # Distance to the closest point of the inset rectangle at
            # pixel centres. For the round display it collapses to a point.
            dy = max(0, radius - min(y + .5, h - y - .5))
            for x, pixel in enumerate(row):
                dx = max(0, radius - min(x + .5, w - x - .5))
                d2 = dx * dx + dy * dy
                painted = (radius - gap - stroke)**2 <= d2 < (radius - gap)**2
                if pixel != ("R" if painted else "."):
                    self.fail(f"wrong mic indicator at ({x}, {y}) on {w}x{h}")

    def test_idle_avatar_position(self):
        # Exercise the actual transition decision, including re-entry from a reply.
        source = (MUSE / "muse_ui.c").read_text()
        begin = source.index("    int face_y = s_big_y;")
        code = source[begin:source.index("    if (fresh) {", begin)]
        harness = r"""
#include <assert.h>
#include <stdbool.h>
#define MUSE_MODE_IDLE 0
#define AMOLED_FACE 1
static int s_big_y = -25, s_to_y = -25, s_answer = -1, moves;
static int s_canvas_px = 320;
static bool s_home, call;
bool muse_voice_in_call(void) { return call; }
void move_muse(int size, int y) { assert(size==320); s_to_y=y; moves++; }
void set_answer(int a, int y) { s_answer=a; move_muse(s_canvas_px,a<0?y:-60); }
void tick(int mode,const char *shown,int answer) {
    bool relaid=false,fresh=false;
    /* TRANSITION */
    (void)fresh;
}
int main(void) {
    int idle = EXPECTED;
    tick(0,"",-1); assert(s_to_y==idle);
    int count=moves;
    tick(0,"",-1); assert(moves==count);
    tick(0,"Caption",-1); assert(s_to_y==-25);
    tick(0,"",-1); assert(s_to_y==idle);
    call=true; tick(0,"",-1); assert(s_to_y==-25);
    call=false; tick(0,"",-1); assert(s_to_y==idle);
    tick(1,"",-1); assert(s_to_y==-25);
    tick(2,"Reply",0); assert(s_to_y==-60);
    tick(0,"",-1); assert(s_to_y==idle);
    s_home=true; s_to_y=-25; tick(0,"",-1); assert(s_to_y==-25);
}
""".replace("/* TRANSITION */", code)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)
            fixture = path / "layout.c"
            fixture.write_text(harness)
            for board, idle, glass in (("175C", -9, 0), ("175", -9, 0), ("18", -25, 0),
                                       ("18", -9, 1), ("175C", 6, 1)):
                with self.subTest(board=board):
                    binary = path / "layout"
                    subprocess.run(["cc", "-std=c11", "-Werror", f"-DEXPECTED={idle}",
                                    f"-DCONFIG_MUSE_BOARD_WAVESHARE_S3_{board}=1",
                                    f"-DMUSE_GLASS={glass}", f"-DCOMPACT_BADGES={int(board == '18')}",
                                    fixture, "-o", binary], check=True)
                    subprocess.run([binary], check=True, timeout=10)

    def test_capture_outline(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)
            harness = path / "test.c"
            harness.write_text(HARNESS)
            for board, w, h, radius, gap, stroke in (
                ("18", 368, 448, 56, 4, 4),
                ("175C", 466, 466, 233, 3, 5),
            ):
                with self.subTest(board=board):
                    binary = path / "check"
                    subprocess.run([*shlex.split(os.getenv("CC", "cc")), "-std=c11", "-Wall",
                                    "-Wextra", "-Werror", "-O2", "-DCONFIG_MUSE_ENHANCED_UI=1",
                                    f"-DCONFIG_MUSE_BOARD_WAVESHARE_S3_{board}=1",
                                    "-I", MUSE, harness, MUSE / "muse_mic_ring.c", "-lm", "-o", binary],
                                   check=True)
                    output = subprocess.check_output([binary, str(w), str(h), str(int(w == h)),
                                                      str(radius)], text=True, timeout=10)
                    self.verify(output, w, h, radius, gap, stroke)
