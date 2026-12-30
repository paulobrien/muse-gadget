"""Exercise the shared animation and duplex audio settings without hardware."""
from pathlib import Path
import subprocess
import tempfile
import unittest

from check_amoled_builds import compare, shared_settings

MUSE = Path(__file__).resolve().parents[1] / "sdk/esp32/components/muse"


class AmoledParity(unittest.TestCase):
    def test_sleep_when_charged(self):
        for board in ("18", "175c"):
            driver = (MUSE / "boards" / f"board_waveshare_s3_{board}.c").read_text(encoding="utf8")
            self.assertIn(".read_power = muse_pmu_read_power,", driver)
            self.assertIn(".charged = MUSE_CHARGED_DONE,", driver)

    def test_build_drift(self):
        common = ["CONFIG_MUSE_LATEST_REPLY=y", "CONFIG_LV_DEF_REFR_PERIOD=15",
                  "CONFIG_SPIRAM_MALLOC_ALWAYSINTERNAL=64"]
        square = shared_settings(common + ["CONFIG_MUSE_BOARD_WAVESHARE_S3_18=y"])
        round_board = shared_settings(common + ["CONFIG_MUSE_BOARD_WAVESHARE_S3_175C=y"])
        compare(square, round_board)
        for line in common:
            with self.assertRaises(SystemExit) as error:
                compare(square, shared_settings([v for v in common if v != line]))
            self.assertIn(line.split("=")[0], str(error.exception))
            self.assertNotIn("=", str(error.exception))

    def test_motion_fade(self):
        source = (MUSE / "muse_avatar_motion.c").read_text(encoding="utf8")
        start = source.index("static void fade_movie_edges(")
        body = source[start:source.index("\n}", start) + 2]
        with tempfile.TemporaryDirectory() as d:
            path = Path(d)
            (path / "fade.c").write_text('#include "muse_avatar_fade.h"\n' + body + r"""
#include <assert.h>
int main(void) {
    enum { N = 192 };
    uint16_t frame[N][N];
    for (int y=0; y<N; y++) for (int x=0; x<N; x++) frame[y][x]=0xf800;
    fade_movie_edges(&frame[0][0], N, N);
    for (int y=0; y<N; y++) for (int x=0; x<N; x++) {
        assert(frame[y][x]==frame[y][N-1-x]);
        assert((frame[y][x]&0x7ff)==0);
        if (!x || !y || y==N-1) assert(!frame[y][x]);
    }
    assert(frame[N-6][24]==0xf800);
    assert(frame[N-6][96]>0 && frame[N-6][96]<frame[N-6][24]);
    assert(frame[N-13][96]==0xf800);
}
""")
            for board in ("18", "175C"):
                with self.subTest(board=board):
                    subprocess.run(["gcc", "-std=c11", "-Wall", "-Wextra", "-Werror",
                                    "-I", str(MUSE), f"-DCONFIG_MUSE_BOARD_WAVESHARE_S3_{board}=1",
                                    str(path / "fade.c"), "-o", str(path / "fade")], check=True)
                    subprocess.run([str(path / "fade")], check=True)

    def test_live_audio(self):
        boards = MUSE / "boards"
        for board in ("18", "175c"):
            driver = (boards / f"board_waveshare_s3_{board}.c").read_text(encoding="utf8")
            self.assertLess(driver.index("muse_amoled_i2s(&tx, &rx)"), driver.index("muse_audio_attach_tx(tx)"))
            self.assertLess(driver.index("muse_audio_attach_tx(tx)"), driver.index("i2s_channel_enable(tx)"))
            self.assertIn(".i2s_dma_desc = MUSE_AUDIO_DMA_LIVE_DESC", driver)
            self.assertIn(".i2s_dma_frames = MUSE_AUDIO_DMA_LIVE_FRAMES", driver)
            self.assertIn(".i2s_ready_at_init = true", driver)

        channel = (boards / "muse_amoled_i2s.h").read_text(encoding="utf8")
        self.assertIn("chan_cfg.dma_desc_num = MUSE_AUDIO_DMA_LIVE_DESC", channel)
        self.assertIn("chan_cfg.dma_frame_num = MUSE_AUDIO_DMA_LIVE_FRAMES", channel)
        with tempfile.TemporaryDirectory() as d:
            path = Path(d)
            rate = next(line for line in (MUSE / "muse_audio.h").read_text().splitlines()
                        if line.startswith("#define MUSE_AUDIO_RATE "))
            (path / "audio.c").write_text(rate + r"""
#include "muse_audio_dma.h"
#include <assert.h>
int main(void) {
    unsigned n = MUSE_AUDIO_DMA_LIVE_DESC, frames = MUSE_AUDIO_DMA_LIVE_FRAMES;
    assert(muse_audio_dma_depth_us(n, frames, MUSE_AUDIO_RATE)==30000);
    assert(muse_audio_dma_budget(n, frames, 4, 2).need < muse_audio_dma_budget(0, 0, 4, 2).need);
}
""")
            subprocess.run(["gcc", "-std=c11", "-Wall", "-Wextra", "-Werror", "-I", str(MUSE),
                            str(path / "audio.c"), str(MUSE / "muse_audio_dma.c"),
                            "-o", str(path / "audio")], check=True)
            subprocess.run([str(path / "audio")], check=True)
