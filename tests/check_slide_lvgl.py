# SPDX-License-Identifier: Apache-2.0
"""Optional Linux pixel comparison against the same LVGL sources as the firmware."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import shutil
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
ESP = HERE.parent / "sdk/esp32"
MUSE = ESP / "components/muse"
LV = ESP / "managed_components/lvgl__lvgl"


def check(out):
    for name in ("src", "include"):
        shutil.copytree(LV / name, out / name)
    shutil.copyfile(LV / "lvgl.h", out / "lvgl.h")
    config = (LV / "lv_conf_template.h").read_text()
    for before, after in (
        ("#if 0 ", "#if 1 "),
        ("LV_MEM_SIZE 65536", "LV_MEM_SIZE 8388608"),
        ("LV_USE_OS LV_OS_NONE", "LV_USE_OS LV_OS_PTHREAD"),
        ("LV_DRAW_SW_DRAW_UNIT_CNT 1", "LV_DRAW_SW_DRAW_UNIT_CNT 2"),
    ):
        if before not in config:
            raise ValueError(f"Review the current LVGL template for {before}")
        config = config.replace(before, after, 1)
    (out / "lv_conf.h").write_text(config)
    ui = (MUSE / "muse_ui.c").read_text()
    state = ui.index('#include "boards/muse_slide_rows.h"')
    paint = ui.index("static void slide_block_overlays(void)\n{")
    (out / "paint.inc").write_text(ui[state:ui.index("\n#if CONFIG_MUSE_AVATAR_SYNC", state)] + "\n" +
                                    ui[paint:ui.index("\n#endif", paint)])
    gcc = ["gcc", "-pthread", "-DLV_CONF_INCLUDE_SIMPLE", "-I.", "-Iinclude", "-I", str(MUSE)]

    def compile_object(item):
        index, path = item
        obj = f"{index}.o"
        subprocess.run([*gcc, "-c", path, "-o", obj], cwd=out, check=True)
        return obj

    with ThreadPoolExecutor(max_workers=8) as pool:
        objects = list(pool.map(compile_object, enumerate((out / "src").rglob("*.c"))))
    subprocess.run(["ar", "rcs", "liblv.a", *objects], cwd=out, check=True)
    for square in (0, 1):
        subprocess.run([*gcc, f"-DCONFIG_MUSE_BOARD_WAVESHARE_S3_18={square}", HERE / "glass_slide_lvgl.c", "liblv.a", "-lm", "-o", "check"],
                       cwd=out, check=True)
        subprocess.run(["./check"], cwd=out, timeout=30, check=True)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as directory:
        check(Path(directory))
