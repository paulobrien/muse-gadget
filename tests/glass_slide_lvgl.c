// SPDX-License-Identifier: Apache-2.0
/* Compare complete frames with and without strip reuse in the same LVGL build. */
#include "lvgl.h"
#include <stdio.h>
#include <stdlib.h>
#include <assert.h>
#include <stdint.h>
#include <stdatomic.h>
#define heap_caps_get_free_size(a) 1000000
#define heap_caps_malloc(n, a) malloc(n)
#define heap_caps_free free
#define esp_timer_get_time() 0
static lv_obj_t *s_tv;
#define muse_edge_slide_drain() ((void)0)
#include "paint.inc"

static uint16_t a[SLIDE_W*SLIDE_H], b[SLIDE_W*SLIDE_H], img[SLIDE_W*SLIDE_SCREEN_H], other[SLIDE_W*SLIDE_SCREEN_H];

static void flush(lv_display_t *d, const lv_area_t *area, uint8_t *src)
{
    for (int y = area->y1;y <= area->y2;y++) {
        int w = (area->x2-area->x1+1)*2;
        memcpy(img+y*SLIDE_W+area->x1, src, w);
        src += w;
    }
    lv_display_flush_ready(d);
}

int main(void)
{
    lv_init();
    lv_display_t *d = lv_display_create(SLIDE_W, SLIDE_SCREEN_H);
    lv_display_set_color_format(d, LV_COLOR_FORMAT_RGB565_SWAPPED);
    lv_display_set_buffers(d, a, b, sizeof(a), LV_DISPLAY_RENDER_MODE_PARTIAL);
    lv_display_set_tile_cnt(d, 1);
    lv_display_set_flush_cb(d, flush);
    lv_obj_t *screen = lv_screen_active();
    s_tv = lv_tileview_create(screen);
    lv_obj_set_scrollbar_mode(s_tv, LV_SCROLLBAR_MODE_OFF);
    lv_obj_set_style_bg_color(s_tv, lv_color_black(), 0);
    lv_obj_set_style_bg_opa(s_tv, LV_OPA_COVER, 0);
    for (int i = 0; i < 4; ++i) {
        lv_obj_t *tile = lv_tileview_add_tile(s_tv, i, 0, LV_DIR_HOR);
        lv_obj_set_style_bg_opa(tile, LV_OPA_TRANSP, 0);
        lv_obj_set_scrollbar_mode(tile, LV_SCROLLBAR_MODE_OFF);
        for (int j = 0; j < 7; ++j) {
            lv_obj_t *btn = lv_button_create(tile);
            lv_obj_set_size(btn, 350, 48);
            lv_obj_set_pos(btn, 30+i*12, j*65);
            lv_obj_set_style_bg_color(btn, lv_color_hex(0x302020+i*0x214033+j*1034), 0);
            lv_obj_t *label = lv_label_create(btn);
            lv_label_set_text(label, "Sample pixels");
            lv_obj_center(label);
        }
    }
    lv_obj_t *overlay = lv_label_create(screen);
    lv_label_set_text(overlay, "fixed dots and overlay");
    lv_obj_center(overlay);
    lv_obj_add_event_cb(s_tv, slide_paint, LV_EVENT_DRAW_MAIN_BEGIN, NULL);
    lv_display_add_event_cb(d, slide_submitted, LV_EVENT_FLUSH_FINISH, NULL);
    lv_obj_update_layout(screen);
    lv_refr_now(d);
    for (int i = 1; i <= 128; i++) {
        int pos = SLIDE_W+14+((i <= 64 ? i : 129-i)*33)%(2*SLIDE_W-32);
        if (i % 13 == 0) lv_obj_set_y(overlay, (i*7)%380 - 190);
        lv_obj_set_hidden(overlay, i%11 < 3);
        lv_obj_scroll_to_x(s_tv, pos, LV_ANIM_OFF);
        lv_obj_update_layout(screen);
        s_rows_x = lv_obj_get_scroll_x(s_tv);
        s_rows_pass = i;
        s_rows_on = false;
        lv_obj_invalidate(screen);
        lv_refr_now(d);
        memcpy(other, img, sizeof(img));
        s_rows_on = true;
        slide_block_overlays();
        lv_obj_invalidate(screen);
        lv_refr_now(d);
        if (memcmp(other, img, sizeof(img))) {
            fprintf(stderr, "Frame %d at x=%d differs from full redraw.\n", i, s_rows_x);
            return 2;
        }
    }
    printf("%dx%d, 128 full screen comparisons passed. Reused %u pixels\n", SLIDE_W, SLIDE_SCREEN_H, s_reused);
    slide_cache_drop();
    return s_reused == 0;
}