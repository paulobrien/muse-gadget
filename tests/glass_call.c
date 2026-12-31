// SPDX-License-Identifier: Apache-2.0
#include <assert.h>
#include "muse_glass.h"

#define MUSE_GLASS 1
#define LV_OBJ_FLAG_HIDDEN 1
static muse_glass_t glass, *s_glass = &glass;
static bool s_mic_ring_ready, s_dark, s_call_mic_on;
static bool hidden = true, capturing;
static bool *s_call_mic = &hidden;
static int page, *s_notes=&page, *active, s_h=448, icon_x, icon_y;
#define lv_tileview_get_tile_active(tv) active
#define COMPACT_BADGES 1
#define FACE_ICONS_TOP 39
#define lv_obj_align(o, a, x, y) do { icon_x=(x); icon_y=(y); } while(0)
static unsigned generation, invalidations;
static unsigned muse_mic_ring_generation(void) { return generation; }
static bool muse_mic_ring_on(void) { return capturing; }
static void invalidate_ring(void) { invalidations++; }
static void lv_obj_set_flag(bool *icon, int flag, bool value) {
    assert(icon == &hidden && flag == LV_OBJ_FLAG_HIDDEN);
    *icon = value;
}
#include "call.inc"

static void check(bool compact, unsigned changes) {
    mic_ring_sync();
    assert(hidden != compact && s_call_mic_on == compact);
    assert(invalidations == changes);
}
int main(void) {
    s_mic_ring_ready = true;
    check(false, 0);
    capturing = true;
    generation++;
    for(int mode = GLASS_OFF; mode <= GLASS_SAVED; mode++) {
        glass.mode = mode;
        check(true, 1);
    }
    active = s_notes;
    check(true, 1);
    assert(icon_x==84 && icon_y==50);
    active = 0;
    check(true, 1);
    assert(icon_x==56 && icon_y==40);
    s_dark = true;
    check(false, 2);
    s_dark = false;
    check(true, 3);
    s_glass = 0;
    check(false, 4);
    s_glass = &glass;
    check(true, 5);
    capturing = false;
    generation++;
    check(false, 6);
}
