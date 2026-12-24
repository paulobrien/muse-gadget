"""Run the actual UI and refresh decisions with a simulated panel and decoder."""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ESP = Path(__file__).resolve().parents[1] / "sdk/esp32"
sys.path.insert(0, str(ESP / "tests"))
from test_link_ota import function_source


class AvatarRefresh(unittest.TestCase):
    @unittest.skipUnless(shutil.which("cc"), "requires a host C compiler")
    def test_refresh_and_ring(self):
        ui = (ESP / "components/muse/muse_ui.c").read_text()
        sync = (ESP / "main/avatar_sync.c").read_text()
        motion = (ESP / "components/muse/muse_avatar_motion.c").read_text()
        code = [
            function_source(ui, "static bool ring_background("),
            function_source(ui, "static int ring_run("),
            function_source(ui, "static int ring_letterbox("),
            function_source(ui, "static bool ring_behind_avatar("),
            function_source(ui, "static void ring_stack("),
            function_source(motion, "bool muse_avatar_motion_yield("),
            function_source(motion, "bool muse_avatar_motion_playing("),
            function_source(sync, "static bool busy(void)"),
            function_source(sync, "static void end_refresh("),
            function_source(sync, "static bool begin_refresh("),
        ]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            (path / "avatar_decisions.h").write_text("\n".join(code))
            subprocess.run(["cc", "-std=c11", "-Wall", "-Wextra", "-Werror", "-I", path,
                            Path(__file__).with_name("avatar_refresh.c"), "-o", path / "check"], check=True)
            subprocess.run([path / "check"], check=True, timeout=5)
