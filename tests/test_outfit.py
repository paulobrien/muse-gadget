"""Run the AMOLED palette, appearance and still-revision code with a fake portrait."""
from pathlib import Path
import subprocess
import tempfile
import unittest

MUSE = Path(__file__).resolve().parents[1] / "sdk/esp32/components/muse"


class Outfit(unittest.TestCase):
    def test_outfit(self):
        with tempfile.TemporaryDirectory() as folder:
            tmp = Path(folder)
            (tmp / "sdkconfig.h").write_text(
                "#define CONFIG_MUSE_UI_THEME 1\n#define CONFIG_MUSE_OUTFIT_COLORS 1\n"
                "#define CONFIG_MUSE_AVATAR_SYNC 1\n#define CONFIG_MUSE_AVATAR_WHITE_MATTE 1\n")
            (tmp / "esp_err.h").write_text("#pragma once\ntypedef int esp_err_t;\n#define ESP_OK 0\n")
            exe = tmp / "test"
            subprocess.run(["cc", "-std=c11", "-Wall", "-Wextra", "-Werror", "-O2",
                            "-I", tmp, "-I", MUSE, Path(__file__).with_suffix(".c"),
                            *[MUSE / f"muse_{name}.c" for name in
                              ("outfit", "avatar_theme", "theme", "theme_policy")],
                            "-lm", "-o", exe], check=True)
            subprocess.run([exe], check=True, timeout=10)
