// SPDX-License-Identifier: Apache-2.0
/* Compile the firmware's real tick against a minimal, deterministic UI. */
#include "muse_glass.h"
#include "muse_journal.h"
#include <assert.h>
#include <stdatomic.h>
#include <math.h>
#include <string.h>

enum { MUSE_MODE_LISTENING=1, MUSE_MODE_THINKING, MUSE_MODE_SPEAKING, MUSE_THEME_AUTO, MUSE_THEME_DARK };
typedef struct { int x1, y1, x2, y2; } lv_area_t;
typedef struct { int x,y; } muse_xy_t;
typedef struct { int main,second; } muse_outfit_t;
typedef struct { bool usb; } power_t;
static int s_w, s_h, s_glass_meter_y, s_last_mode;
static unsigned saves_now, now_ms, areas;
static bool s_dark, s_card_shown, s_glass_visible, s_face_active, s_avatar_up, capture, powered;
static int s_notes=2, tile, s_tv;
static journal_view_t view;
static muse_glass_t glass, *s_glass;
static atomic_uint s_glass_mode, s_glass_frames, s_glass_setup;
static unsigned s_glass_last;
typedef int lv_timer_t;
#define lv_timer_ready(timer) ((void)0)
static bool dirty[466][466],s_panel_edge,fast;
#define muse_edge_mode(mode,level,p,q) (fast && ((mode)==GLASS_HOME || (mode)==GLASS_LISTEN))
#define lv_obj_invalidate(layer) ((void)++areas)

#define LV_MIN(a,b) ((a)<(b)?(a):(b))
#define LV_MAX(a,b) ((a)>(b)?(a):(b))
#define lv_layer_sys() 0
#define muse_state_asleep() false
#define muse_passcode_ui_covering() false
#define muse_voice_reply_waiting() false
#define muse_theme_mode() MUSE_THEME_AUTO
#define muse_theme_outfit() ((muse_outfit_t){0x112233,0x334455})
#define muse_state_power() ((power_t){powered})
#define lv_tileview_get_tile_active(tv) (tile+(tv))
#define lv_obj_get_scroll_x(tv) (tile+(tv))
#define lv_obj_get_x(obj) (obj)
#define esp_timer_get_time() (now_ms*1000ULL)
#define muse_journal_saves() saves_now
#define muse_journal_view(v) (*(v)=view)
#define muse_journal_level() 160
#define muse_mic_ring_on() capture
static int ax, ay = 500;
#define muse_motion_xy(x,y) (*(x)=ax,*(y)=ay)
#define muse_inverse_vector(a,b,t) ((muse_xy_t){a,b})
static float s_level = .8f;
static void lv_obj_invalidate_area(int layer, const lv_area_t *a)
{
    assert(layer == 0 && ++areas <= 20);
    assert(a->x1 >= 0 && a->x2 < s_w && a->x1 <= a->x2);
    assert(a->y1 >= 0 && a->y2 < s_h && a->y1 <= a->y2);
    for (int y = a->y1; y <= a->y2; y++) memset(&dirty[y][a->x1], 1, a->x2-a->x1+1);
}
#include "tick.inc"
#define CONFIG_MUSE_AVATAR_SYNC 1
#define CONFIG_MUSE_AVATAR_ANIMATIONS 1
typedef struct { int target, code; } lv_event_t;
#define lv_event_get_target(e) ((e)->target)
#define lv_event_get_code(e) ((e)->code)
#define LV_EVENT_SCROLL_BEGIN 1
#define lv_obj_is_scrolling(o) scrolling
static bool decoder_paused, scrolling, slide;
static int64_t s_drag_start;
static atomic_uint s_drag_recognised_us;
static bool s_drag_first;
static int s_indev = 1;
#define lv_indev_active() 1
#define lv_display_get_refr_timer(d) (d)
typedef int lv_anim_t;
typedef unsigned lv_display_t;
static lv_display_t tiles = 2;
#define lv_obj_get_display(obj) (&tiles)
#define lv_display_get_tile_cnt(disp) (*(disp))
#define lv_display_set_tile_cnt(disp, v) (*(disp) = (v))
static lv_anim_t *anim;
#define lv_event_get_scroll_anim(e) anim
#define lv_anim_set_duration(a, v) (*(a) = (v))
#define lv_anim_speed_clamped(speed, lo, hi) ((speed) + (lo) + (hi))
static void slide_cache_drop(void) {}
static void muse_edge_slide(bool enabled) { slide = enabled; }
static void muse_avatar_motion_swiping(bool active) { decoder_paused = active; }
#include "swipe.inc"

static void tick(unsigned ms, glass_mode_t expected, bool redraw)
{
    now_ms += ms;
    areas = 0;
    memset(dirty, 0, sizeof dirty);
    glass_tick(true);
    assert(glass.mode == expected && atomic_load(&s_glass_mode) == (unsigned)expected);
    assert(!!areas == redraw);
    if (!redraw) return;
    for (int y = 0; y < s_h; y++) {
        const glass_row_t *r = &glass.rows[LV_MIN(y, s_h-y-1)];
        for (int x = r->start; x < r->end; x++) assert(dirty[y][x] && dirty[y][s_w-x-1]);
    }
    assert(!dirty[s_h/2][s_w/2]);
}
int main(int argc, char **argv)
{
    bool round = argc == 2 && argv[1][0] == 'r';
    s_w = round ? 466 : 368;
    s_h = round ? 466 : 448;
    s_glass_meter_y = s_h/2+110;
    s_glass = &glass;
    assert(muse_glass_init(&glass, s_w, s_h, round ? 233 : 56));
    s_face_active = s_avatar_up = s_glass_visible = true;
    tick(10, GLASS_HOME, true);
    tick(31, GLASS_HOME, true);
    tick(1300, GLASS_HOME, true);
    tick(80, GLASS_HOME, false);
    tick(40, GLASS_HOME, true);
    ax = 450;
    tick(31, GLASS_HOME, true);       /* move: leave the low-rate path */
    tick(31, GLASS_HOME, true);
    tick(1300, GLASS_HOME, true);
    tick(31, GLASS_HOME, false);
    powered = true;
    glass_timer(NULL);
    tick(31, GLASS_HOME, true);
    now_ms += 31;
    areas = 0;
    glass_tick(false);                /* regular UI timer can't advance the optical clock */
    assert(!areas);
    glass_timer(NULL);
    assert(areas);
    tick(160, GLASS_HOME, true);
    s_last_mode = MUSE_MODE_LISTENING;
    tick(40, GLASS_LISTEN, true);
    assert(dirty[s_glass_meter_y][s_w/2]);
    s_last_mode = MUSE_MODE_THINKING;
    tick(40, GLASS_BUSY, true);
    assert(dirty[s_glass_meter_y][s_w/2]);
    s_last_mode = MUSE_MODE_SPEAKING;
    tick(40, GLASS_REPLY, true);
    s_card_shown = true;
    tick(40, GLASS_OFF, true);
    tick(1000, GLASS_OFF, false);
    s_card_shown = s_avatar_up = s_face_active = false;
    tile = s_notes;
    view.action = J_RECORD;
    tick(40, GLASS_OFF, false);
    capture = true;
    tick(40, GLASS_NOTE, true);
    assert(dirty[s_h/2-116][s_w/2]);
    capture = false;
    view.action = 0;
    tick(40, GLASS_OFF, true);
    view.frames = 50;
    saves_now++;
    tick(40, GLASS_SAVED, true);
    tick(1400, GLASS_OFF, true);
    tile = 0;
    s_last_mode = 0;
    s_avatar_up = s_face_active = true;
    tick(40, GLASS_HOME, true);
    fast=true;
    now_ms += 31;
    glass_tick(true);
    assert(s_panel_edge);
    areas=0;
    now_ms += 31;
    glass_tick(true);
    assert(s_panel_edge && !areas);
    s_last_mode=MUSE_MODE_LISTENING;
    now_ms+=40;
    glass_tick(true);
    assert(s_panel_edge && s_glass->ribbon_only && areas==1);
    s_last_mode=0;
    now_ms+=40;
    glass_tick(true);
    assert(s_panel_edge && !s_glass->ribbon_only && areas==2);

    /* Child scrolls and instant tile placement leave the home image alone. */
    lv_event_t event = {s_tv+1, LV_EVENT_SCROLL_BEGIN};
    tile_scroll_cb(&event);
    event = (lv_event_t){s_tv, 0};
    tile_scroll_cb(&event);
    assert(!decoder_paused && s_panel_edge && !slide);
    event.code = LV_EVENT_SCROLL_BEGIN;
    s_drag_start = esp_timer_get_time() - 21000;
    areas = 0;
    tile_scroll_cb(&event);
    assert(s_drag_first && s_drag_recognised_us == 21000);
    assert(decoder_paused && !s_panel_edge && glass.mode == GLASS_OFF);
    scrolling = true;
    event.code = 0;
    tile_scroll_cb(&event);
    swipe_pause(scrolling);
    assert(s_swipe_count == 1 && decoder_paused && slide);
    int duration = 0;
    anim = &duration;
    event.code = LV_EVENT_SCROLL_BEGIN;
    tile_scroll_cb(&event);
    assert(duration == s_w * 3 + 100 + 154 && slide && tiles == 1);
    tick(280, GLASS_OFF, false);
    scrolling = false;
    swipe_pause(scrolling);
    assert(!decoder_paused && !s_swipe_paused && !slide && tiles == 2);
    s_glass_visible = true;
    glass_tick(false);
    assert(s_panel_edge && glass.mode == GLASS_HOME);
    s_dark = true;
    tick(40, GLASS_OFF, false);
    tick(1000, GLASS_OFF, false);
    return 0;
}
