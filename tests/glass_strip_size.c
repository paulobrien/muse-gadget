// SPDX-License-Identifier: Apache-2.0
#include <assert.h>
#include <stdatomic.h>
#include <stddef.h>
#include <stdint.h>
#include <stdbool.h>
#include <stdlib.h>
#define MUSE_GLASS 1
#include "boards/muse_slide_rows.h"
static int s_w = SLIDE_W, s_h = SLIDE_SCREEN_H;
typedef struct { unsigned data_size; uint8_t *data; struct { int stride; } header; } lv_draw_buf_t;
typedef struct { unsigned mode; lv_draw_buf_t *active; } lv_display_t;
typedef struct { unsigned code; lv_display_t *disp; } lv_event_t;
enum { LV_EVENT_RENDER_START, LV_EVENT_RENDER_READY, LV_DISPLAY_RENDER_MODE_PARTIAL };
#define lv_event_get_target(e) ((e)->disp)
#define lv_event_get_code(e) ((e)->code)
#define lv_display_get_render_mode(d) ((d)->mode)
#define lv_display_get_buf_active(d) ((d)->active)
static unsigned s_saved_tiles, us;
#define esp_timer_get_time() (us)
#define lv_obj_get_scroll_x(o) scroll
#define lv_obj_get_x(o) (o)
#define muse_state_mode(x) 0
#define MUSE_MODE_IDLE 0
#define muse_state_asleep() false
#define muse_passcode_ui_covering() locked
#define muse_settings_ui_in_subpage() false
#define heap_caps_free free
#define heap_caps_malloc(n, caps) malloc(n)
#define heap_caps_get_free_size(caps) available
static size_t available = 1024 * 1024;
static bool locked;
static int s_notes = SLIDE_W, s_face = 2*SLIDE_W, scroll = SLIDE_W+150;
typedef struct { int x1, y1, x2, y2; } lv_area_t;
typedef struct {
    int parent, color_format, draw_task_head;
    lv_area_t buf_area, _clip_area;
    lv_draw_buf_t *draw_buf;
} lv_layer_t;
static lv_layer_t storage;
static lv_display_t *s_tv;
#define lv_event_get_layer(e) (&storage)
#define LV_COLOR_FORMAT_RGB565_SWAPPED 1
#define LV_MIN(a,b) ((a) < (b) ? (a) : (b))
#define LV_EVENT_DRAW_MAIN_BEGIN 10
typedef lv_display_t lv_obj_t;
static lv_obj_t overlay;
#define lv_screen_active() s_tv
#define lv_layer_top() (&overlay)
#define lv_layer_sys() NULL
#define lv_obj_get_child_count(o) ((o) ? 1 : 0)
#define lv_obj_get_child(o,j) (o)
#define lv_obj_has_flag(o,f) false
#define lv_obj_get_coords(o,a) (*(a)=(lv_area_t){0,SLIDE_H,20,SLIDE_H+10})
static void muse_edge_slide_drain(void) {}
#include "size.inc"
#define layer storage

int main(void)
{
    enum { row = SLIDE_W * 2 };
    lv_draw_buf_t a = {.data_size=row * SLIDE_H}, b = {.data_size=row * SLIDE_H};
    lv_display_t d = {LV_DISPLAY_RENDER_MODE_PARTIAL, &a};
    lv_event_t begin = {LV_EVENT_RENDER_START, &d}, end = {LV_EVENT_RENDER_READY, &d};
    muse_ui_slide_lines(28);
    muse_ui_slide_lines(27);
    muse_ui_slide_lines(0);
    muse_ui_slide_lines(SLIDE_H+2);
    assert(s_slide_lines == 28 && s_slide_blit == 0);
    slide_render(&begin);
    assert(a.data_size == row * SLIDE_H);
    s_saved_tiles = 2;
    slide_render(&begin);
    assert(a.data_size == row * 28);
    d.active = &b;
    muse_ui_slide_lines(40);
    slide_render(&begin);
    assert(b.data_size == row * SLIDE_H);
    us = 1234;
    slide_render(&end);
    assert(s_slide_render == us && s_slide_passes == 1 && a.data_size == row * SLIDE_H);
    b.data_size = row * 32;
#if CONFIG_MUSE_BOARD_WAVESHARE_S3_18
    s_drag_start = 100;
    s_drag_recognised_us = 800;
    s_drag_first = true;
#endif
    slide_render(&begin);
#if CONFIG_MUSE_BOARD_WAVESHARE_S3_18
    assert(!s_drag_first && s_drag_render_us == 1134 && s_drag_recognised_us == 800);
#endif
    assert(b.data_size == row * 32);
    slide_render(&end);
    assert(!s_slide_buf && s_slide_passes == 2 && s_slide_render == us);
    /* Paint just the uncovered rectangle, then check the whole frame.
     * Require the fixed overlay and its margin to bypass the cache. */
    s_tv = &d;
    d.active = &a;
    lv_event_t pre = {LV_EVENT_DRAW_MAIN_BEGIN, &d};
    static uint16_t pixels[SLIDE_W * SLIDE_H];
    lv_draw_buf_t buf = {.data_size=sizeof pixels, .header={row}, .data=(uint8_t *)pixels};
    layer.draw_buf = &buf;
    layer.color_format = LV_COLOR_FORMAT_RGB565_SWAPPED;
    muse_ui_slide_lines(SLIDE_H);
    const int offsets[] = {0, 1, 40, 41, 130, 300, SLIDE_W-36, SLIDE_W-36, SLIDE_W-61, 129, 92, 30,
                           -10, -45, -255, -SLIDE_W+87, -SLIDE_W+66, -SLIDE_W+55, -SLIDE_W+8, -SLIDE_W+1, -SLIDE_W};
    for (unsigned i = 0; i < sizeof offsets / sizeof *offsets; ++i) {
        scroll = s_face + offsets[i];
        locked = i == 5;
        if (i == 12) slide_cache_drop();
        available = i == 12 ? 0 : 1024 * 1024;
        slide_render(&begin);
        for (int y = 0; y < SLIDE_SCREEN_H; y += SLIDE_H) {
            memset(pixels, 0x5a, sizeof pixels);
            int h = LV_MIN(SLIDE_H, SLIDE_SCREEN_H-y);
            layer._clip_area = layer.buf_area = (lv_area_t){0,y,SLIDE_W-1,y+h-1};
            slide_paint(&pre);
            uint16_t *drawn = (uint16_t *)buf.data;
            if (y < 2*SLIDE_H) assert(drawn == pixels);
            if (locked || !available || !s_rows_on) assert(layer._clip_area.x2-layer._clip_area.x1 == SLIDE_W-1);
            for (int k = 0; k < h; ++k) {
                for (int j = layer._clip_area.x1; j <= layer._clip_area.x2; ++j)
                    drawn[k * SLIDE_W + j] = (uint16_t)((y+k)*73 + scroll + j);
            }
            for (int k = 0; k < h; ++k)
                for (int j = 0; j < SLIDE_W; ++j)
                    assert(drawn[k * SLIDE_W + j] == (uint16_t)((y+k)*73 + scroll + j));
            slide_submitted(NULL);
            assert(buf.data == (uint8_t *)pixels);
        }
        slide_render(&end);
    }
    assert(s_reused > 500000 && s_reuse_us == 0);
    slide_cache_drop();
    for (int i = 0; i < SLIDE_GROUPS; ++i) assert(s_rows[i].pixels == NULL);
    return 0;
}
