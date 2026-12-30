// SPDX-License-Identifier: Apache-2.0
#include <assert.h>
#include <stdio.h>
#include "boards/muse_round_slide.h"

enum { D = MUSE_SLIDE_DIAMETER, DMA = D * 4 };
static uint16_t src[D * D];
#if !CONFIG_MUSE_BOARD_WAVESHARE_S3_18
static uint16_t dst[DMA + 1];
#endif

#include <stdatomic.h>
#define PANEL_EDGE 1
#define CONFIG_MUSE_SCREEN_ROTATION 1
#include "state.inc"
typedef int esp_err_t;
typedef void lv_display_t;
typedef void *esp_lcd_panel_handle_t;
static band_t band;
static unsigned edge_epoch, s_band_gen, turn, sim_time;
static bool s_band_busy;
static int s_cols = D, s_rows = D;
enum { ESP_OK, ESP_FAIL, pdTRUE = 1 };
#define muse_display_turn() turn
#define esp_timer_get_time() sim_time
#define xSemaphoreTake(a,b) ((void)0)
#define xQueueSend(q,p,t) (band = *(p), pdTRUE)
#define muse_display_fault() assert(0)
#include "queue.inc"

int main(void)
{
#if CONFIG_MUSE_BOARD_WAVESHARE_S3_18
    s_cols = SLIDE_W;
    s_rows = SLIDE_SCREEN_H;
    muse_edge_slide(true);
    for (turn = 0; turn <= 2; turn += 2) {
        int bands = 0;
        for (int y = 0; y < 448; y += SLIDE_H) {
            assert(queue_band(NULL, NULL, 0, y, 368, y+SLIDE_H, src, NULL) == ESP_OK);
            assert(band.slide && !band.inset && band.continuation == (y != 0));
            assert(band.x1 == 0 && band.x2 == 368);
            assert(band.y1 == (turn ? 448-y-SLIDE_H : y));
            assert(band.y2 == band.y1 + SLIDE_H);
            ++bands;
        }
        assert(bands == 7);
    }
    assert(queue_band(NULL, NULL, 2, 0, 368, 64, src, NULL) == ESP_OK && !band.slide);
    edge_epoch = 1;
    assert(queue_band(NULL, NULL, 0, 0, 368, 64, src, NULL) == ESP_OK && !band.slide);
    slide_status();
    return 0;
#else
    assert(queue_band(NULL, NULL, 0, 0, D, 76, src, NULL) == ESP_OK && !band.slide);
    muse_edge_slide(true);
    edge_epoch = 1;
    assert(queue_band(NULL, NULL, 0, 0, D, 76, src, NULL) == ESP_OK && !band.slide && band.epoch);
    edge_epoch = 0;
    assert(queue_band(NULL, NULL, 2, 0, D, 76, src, NULL) == ESP_OK && !band.slide);
    assert(queue_band(NULL, NULL, 0, 76, D, 152, src, NULL) == ESP_OK && !band.continuation);
    for (unsigned i = 0; i < D * D; ++i) src[i] = (uint16_t)(i * 271u);
    for (turn = 0; turn < 4; ++turn) {
        for (int lines = 2; lines <= 118; lines += 2) {
            int bytes = 0, pieces = 0, bands = 0;
            for (int top = 0; top < D; top += lines) {
                int end = top + lines > D ? D : top + lines;
                if (!top) sim_time += 40000;
                assert(queue_band(NULL, NULL, 0, top, D, end, src + top*D, NULL) == ESP_OK);
                assert(band.burst == (!top && sim_time != 40000));
                assert(band.slide && band.continuation == (top != 0) && band.turn == turn && !band.epoch);
                int cut = band.inset;
                assert(cut >= 0 && cut < D / 2 && !(cut & 1));
                for (int y = top; y < end; ++y) {
                    int dx = D - 2 * cut, dy = D - (2 * y + 1);
                    if (cut) assert(dx * dx + dy * dy >= (D + 4) * (D + 4));
                }
                muse_rect_t r = muse_panel_window((muse_rect_t){cut, top, D-cut, end}, D, D, turn);
                assert(r.x1 == band.x1 && r.x2 == band.x2 && r.y1 == band.y1 && r.y2 == band.y2);
                int w = r.x2 - r.x1, h = r.y2 - r.y1;
                assert(!((r.x1 | r.y1 | w | h) & 1));
                int rows = DMA / w & ~1;
                ++bands;
                for (int first = 0; first < h; first += rows) {
                    int n = h - first < rows ? h - first : rows;
                    assert(n * w <= DMA);
                    dst[n*w] = 0x5a5a;
                    muse_slide_copy(dst, src + top*D, end-top, cut, first, n, turn);
                    assert(dst[n*w] == 0x5a5a);
                    for (int j = 0; j < n*w; ++j) {
                        muse_xy_t p = muse_touch_position(r.x1+j%w, r.y1+first+j/w, D, D, turn);
                        assert(p.y >= top && p.y < end && p.x >= cut && p.x < D-cut);
                        assert(dst[j] == src[p.y*D+p.x]);
                    }
                    bytes += 2*n*w;
                    ++pieces;
                }
            }
            if (lines == 76) {
                assert(bands == 7 && bytes < D*D*2 * 9/10);
                printf("%u degrees, %d bytes, %d bands, %d DMA pieces\n", turn*90, bytes, bands, pieces);
            }
        }
    }
    muse_edge_slide(false);
    assert(!s_slide_last && !s_slide_next);
    assert(s_slide_intervals == 4*59-1 && s_slide_max == 40000);
    assert(s_slide_us == s_slide_intervals * 40000);
    assert(queue_band(NULL, NULL, 0, 0, D, 76, src, NULL) == ESP_OK && !band.slide);
    muse_edge_slide(true);
    assert(queue_band(NULL, NULL, 0, 0, D, 76, src, NULL) == ESP_OK && !band.burst);
    sim_time += 30000;
    assert(queue_band(NULL, NULL, 0, 0, D, D, src, NULL) == ESP_OK && !band.burst);
    sim_time += 100000;
    assert(queue_band(NULL, NULL, 0, 0, D, D, src, NULL) == ESP_OK && !band.burst);
    /* Exercise the fallback on half-word aligned buffers. */
    for (turn = 1; turn <= 3; turn += 2) {
        muse_slide_copy(dst + 1, src + 1, 76, 4, 2, 4, turn);
        for (int i = 0; i < 4 * 76; ++i) {
            muse_xy_t p = muse_touch_position((turn == 1 ? D-76 : 0)+i%76, 6+i/76, D, D, turn);
            assert(dst[i+1] == src[1+p.y*D+p.x]);
        }
    }
    slide_status();
    return 0;
#endif
}
