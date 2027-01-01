"""Host regression checks for both AMOLED glass overlays."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

MUSE = Path(__file__).resolve().parents[1] / "sdk/esp32/components/muse"


class Glass(unittest.TestCase):
    @unittest.skipUnless(shutil.which("gcc"), "requires GCC")
    def test_panel_slide(self):
        driver = (MUSE / "boards/muse_lcd_bands.c").read_text(encoding="utf8")
        state = driver.index('#include "muse_round_slide.h"')
        queue = driver.index("static esp_err_t queue_band(")
        with tempfile.TemporaryDirectory() as d:
            path = Path(d)
            (path / "state.inc").write_text(driver[state:driver.index("#endif", state)] +
                                             driver[driver.index("typedef struct {", state):driver.index("static const char *TAG", state)])
            (path / "queue.inc").write_text(driver[queue:driver.index("static void redraw_all", queue)])
            exe = path / "slide"
            for square in (0, 1):
                subprocess.run(["gcc", f"-DCONFIG_MUSE_BOARD_WAVESHARE_S3_18={square}", "-O2", "-std=c11", "-Wall", "-Wextra", "-Werror",
                                "-I", d, "-I", str(MUSE / "boards"), "-I", str(MUSE), str(Path(__file__).with_name("glass_slide.c")),
                                "-o", str(exe)], check=True)
                subprocess.run([str(exe)], check=True)

    @unittest.skipUnless(shutil.which("gcc"), "requires GCC")
    def test_call_mic(self):
        ui = (MUSE / "muse_ui.c").read_text(encoding="utf8")
        start = ui.index("static void mic_ring_sync(void)")
        end = ui.index("\n}", start) + 2
        with tempfile.TemporaryDirectory() as d:
            exe = Path(d) / "call"
            (Path(d) / "call.inc").write_text(ui[start:end])
            subprocess.run(["gcc", "-std=c11", "-Wall", "-Wextra", "-Werror",
                            "-I", d, "-I", str(MUSE), str(Path(__file__).with_name("glass_call.c")),
                            "-o", str(exe)], check=True)
            subprocess.run([exe], check=True)

    @unittest.skipUnless(shutil.which("gcc"), "requires GCC")
    def test_reply_expansion_keeps_a_readable_prefix(self):
        with tempfile.TemporaryDirectory() as d:
            exe = Path(d) / "reply_text"
            source = r"""
#include <assert.h>
#include <string.h>
#include "muse_text.h"
int main(void) {
    char fits[12] = "\xc2\xbd pounds";
    muse_text_prepare_reply(fits, sizeof fits, false);
    assert(!strcmp(fits, "1/2 pounds"));
    char full[12] = "\xc2\xbd teaspoon";
    muse_text_prepare_reply(full, sizeof full, false);
    assert(!strcmp(full, "1/2 teas..."));
    muse_text_keep_latin();
    char utf8[11] = "\xc2\xbd a\xc3\xa9wxyz";
    muse_text_prepare_reply(utf8, sizeof utf8, false);
    assert(!strcmp(utf8, "1/2 a\xc3\xa9..."));
    char tiny[3] = "\xc2\xbc";
    muse_text_prepare_reply(tiny, sizeof tiny, false);
    assert(!tiny[0]);
}
"""
            subprocess.run(["gcc", "-std=c11", "-Wall", "-Wextra", "-Werror", "-I", str(MUSE),
                            "-include", str(MUSE.parents[1] / "tests" / "host_compat.h"),
                            str(MUSE / "muse_text.c"), "-x", "c", "-", "-o", str(exe)],
                           input=source, text=True, check=True)
            subprocess.run([exe], check=True)

    @unittest.skipUnless(shutil.which("gcc"), "requires GCC")
    def test_reply_layout(self):
        ui = (MUSE / "muse_ui.c").read_text(encoding="utf8")
        start = ui.index("static bool fits_across(")
        layout = ui.index("static void layout_read(int size)\n{")
        code = ui[start:ui.index("/* o's box", start)] + ui[layout:ui.index("\n}", layout) + 2]
        with tempfile.TemporaryDirectory() as d:
            exe = Path(d) / "reply"
            (Path(d) / "reply.inc").write_text(code)
            subprocess.run(["gcc", "-std=c11", "-Wall", "-Wextra", "-Werror",
                            "-I", d, "-I", str(MUSE), str(Path(__file__).with_name("glass_reply.c")),
                            "-lm", "-o", str(exe)], check=True)
            subprocess.run([exe], check=True)

    @unittest.skipUnless(shutil.which("gcc"), "requires GCC")
    def test_renderer(self):
        with tempfile.TemporaryDirectory() as d:
            exe = Path(d) / "glass"
            subprocess.run(["gcc", "-O2", "-std=c11", "-Wall", "-Wextra", "-Werror",
                            "-I", str(MUSE), str(MUSE / "muse_glass.c"),
                            str(Path(__file__).with_name("glass.c")), "-lm", "-o", str(exe)], check=True)
            subprocess.run([str(exe)], check=True)
            for board, dual in (("S3_18", 0), ("S3_18", 1), ("S3_175C", 0), ("S3_175C", 1)):
                subprocess.run(["gcc", "-O2", "-std=c11", "-Wall", "-Wextra", "-Werror",
                                f"-DCONFIG_MUSE_BOARD_WAVESHARE_{board}=1",
                                f"-DCONFIG_MUSE_AMOLED_BT_VOICE={dual}",
                                "-I", str(MUSE), str(MUSE / "muse_glass.c"),
                                str(Path(__file__).with_name("glass_edge.c")), "-lm", "-o", str(exe)], check=True)
                subprocess.run([str(exe)], check=True)

    @unittest.skipUnless(shutil.which("gcc"), "requires GCC")
    def test_modes_and_invalidation(self):
        ui = (MUSE / "muse_ui.c").read_text(encoding="utf8")
        start = ui.index("static void glass_wave_dirty")
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "tick.inc").write_text(ui[start:ui.index("\n#endif", start)])
            swipe = ui.index("static atomic_bool s_swipe_paused;")
            (Path(d) / "swipe.inc").write_text(ui[swipe:ui.index("\n#endif\n\n#if MUSE_GLASS", swipe)])
            exe = Path(d) / "tick"
            subprocess.run(["gcc", "-O2", "-std=c11", "-Wall", "-Wextra", "-Werror",
                            "-I", d, "-I", str(MUSE), str(MUSE / "muse_glass.c"),
                            str(Path(__file__).with_name("glass_tick.c")), "-lm", "-o", str(exe)], check=True)
            for board in ("round", "rectangle"):
                subprocess.run([str(exe), board], check=True)

    @unittest.skipUnless(shutil.which("gcc"), "requires GCC")
    def test_movie_refresh(self):
        ui = (MUSE / "muse_ui.c").read_text(encoding="utf8")
        start = ui.index("static const muse_avatar_image_t *s_movie;")
        watch = ui.index("static void mode_watch(")
        drag = ui.index("static void prioritise_drag(")
        with tempfile.TemporaryDirectory() as d:
            path = Path(d)
            (path / "movie.inc").write_text(
                ui[start:ui.index("\n}", ui.index("static void movie_refresh(", start)) + 2] + "\n" +
                ui[drag:ui.index("\n}", drag) + 2] + "\n" +
                ui[watch:ui.index("\n}", watch) + 2])
            exe = path / "movie"
            for square in (0, 1):
                subprocess.run(["gcc", f"-DCONFIG_MUSE_BOARD_WAVESHARE_S3_18={square}",
                                f"-DCONFIG_MUSE_BOARD_WAVESHARE_S3_175C={1-square}", "-O2", "-std=c11", "-Wall", "-Wextra", "-Werror",
                                "-I", d, str(Path(__file__).with_name("glass_movie.c")),
                                "-o", str(exe)], check=True)
                subprocess.run([str(exe)], check=True)

    @unittest.skipUnless(shutil.which("gcc"), "requires GCC")
    def test_panel_strip_size(self):
        ui = (MUSE / "muse_ui.c").read_text(encoding="utf8")
        state = ui.index('#include "boards/muse_slide_rows.h"')
        paint = ui.index("static void slide_block_overlays(void)\n{")
        start = ui.index("static void slide_render(")
        with tempfile.TemporaryDirectory() as d:
            path = Path(d)
            (path / "size.inc").write_text(
                ui[state:ui.index("\n#if CONFIG_MUSE_AVATAR_SYNC", state)] + "\n" +
                ui[start:ui.index("\n}", start) + 2] + "\n" +
                ui[ui.index("void muse_ui_slide_lines("):ui.index("static void tile_changed_cb(")] +
                ui[paint:ui.index("\n#endif", paint)])
            exe = path / "size"
            for square in (0, 1):
                subprocess.run(["gcc", f"-DCONFIG_MUSE_BOARD_WAVESHARE_S3_18={square}", "-O2", "-std=c11", "-Wall", "-Wextra", "-Werror",
                                "-I", d, "-I", str(MUSE), str(Path(__file__).with_name("glass_strip_size.c")),
                                "-o", str(exe)], check=True)
                subprocess.run([str(exe)], check=True)

    @unittest.skipUnless(shutil.which("gcc"), "requires GCC")
    def test_panel_stream(self):
        driver = (MUSE / "boards/muse_lcd_bands.c").read_text(encoding="utf8")
        start = driver.index("#define QSPI_CMD(")
        end = driver.index("static void send_band_pieces(", start)
        with tempfile.TemporaryDirectory() as d:
            path = Path(d)
            (path / "stream.inc").write_text(driver[start:end])
            exe = path / "stream"
            for square in (0, 1):
                subprocess.run(["gcc", f"-DCONFIG_MUSE_BOARD_WAVESHARE_S3_18={square}", "-O2", "-std=c11", "-Wall", "-Wextra", "-Werror",
                                "-I", d, str(Path(__file__).with_name("glass_stream.c")),
                                "-o", str(exe)], check=True)
                subprocess.run([str(exe)], check=True)

    @unittest.skipUnless(shutil.which("gcc"), "requires GCC")
    def test_panel_worker(self):
        driver = (MUSE / "boards/muse_lcd_bands.c").read_text(encoding="utf8")
        start = driver.index("static glass_edge_t *s_edge;")
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "panel.inc").write_text(driver[start:driver.index("\n#endif", start)])
            exe = Path(d) / "panel"
            subprocess.run(["gcc", "-O2", "-std=c11", "-Wall", "-Wextra", "-Werror",
                            "-I", d, "-I", str(MUSE), str(MUSE / "muse_glass.c"),
                            str(Path(__file__).with_name("glass_panel.c")), "-lm", "-o", str(exe)], check=True)
            subprocess.run([str(exe), "round"], check=True)
            subprocess.run([str(exe)], check=True)

    def test_privacy_and_capture(self):
        ui = (MUSE / "muse_ui.c").read_text(encoding="utf8")
        hook = ui[ui.index("static void on_flush_start"):]
        self.assertLess(hook.index("muse_glass_paint("), hook.index("muse_mic_ring_row("))
        journal = (MUSE / "muse_journal.c").read_text(encoding="utf8")
        self.assertLess(journal.index("journal_store(j, STORE_SEAL"), journal.index("atomic_fetch_add(&saves"))
