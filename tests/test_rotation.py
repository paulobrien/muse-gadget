"""Run the actual firmware geometry and tilt code without an ESP32."""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
ESP = ROOT / "sdk/esp32"
sys.path.insert(0, str(ESP / "tests"))
from test_link_ota import function_source


class Rotation(unittest.TestCase):
    def test_turned_face(self):
        ui = (ESP / "components/muse/muse_ui.c").read_text(encoding="utf8")
        code = [line for line in ui.splitlines() if line.startswith((
            "#define CAPTION_W ", "#define SPEAKER_PX ", "#define SPEAKER_GROW_PX ",
            "#define SPEAKER_TOUCH_PX "))]
        for signature in ("lv_area_t tile_coords", "void add_hides",
                          "void hide_hints_under_replies", "int read_top_under"):
            code.append(function_source(ui, "static " + signature + "("))
        start = ui.index("static void orient_hint(")
        code.append(ui[start:ui.index("\n#endif\n\nstatic void frame_tick(", start)])
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)
            (path / "turned_face.h").write_text("\n".join(code))
            exe = path / "face"
            subprocess.run(["cc", "-std=c11", "-Wall", "-Wextra", "-Werror", "-O2",
                            "-I", path, "-I", ESP / "components/muse",
                            ROOT / "tests/turned_face.c", "-lm", "-o", exe], check=True)
            subprocess.run([exe], check=True, timeout=20)
            subprocess.run(["cc", "-std=c11", "-Wall", "-Wextra", "-Werror", "-O2",
                            "-DCONFIG_MUSE_BOARD_WAVESHARE_S3_175C=1",
                            "-I", path, "-I", ESP / "components/muse",
                            ROOT / "tests/turned_face.c", "-lm", "-o", exe], check=True)
            subprocess.run([exe], check=True, timeout=20)

    def test_rotation(self):
        with tempfile.TemporaryDirectory() as temp:
            exe = Path(temp) / "rotation"
            subprocess.run(["cc", "-std=c11", "-Wall", "-Wextra", "-Werror", "-O2",
                            "-I", ROOT / "sdk/esp32/components/muse",
                            ROOT / "tests/rotation.c", ROOT / "sdk/esp32/components/muse/muse_motion_core.c",
                            "-lm", "-o", exe], check=True)
            subprocess.run([exe], check=True, timeout=20)
