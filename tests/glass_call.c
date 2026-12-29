// SPDX-License-Identifier: Apache-2.0
#include <assert.h>
#include "muse_glass.h"

#define ROUND_CALL_MIC 1
#define LV_OBJ_FLAG_HIDDEN 1
static muse_glass_t glass, *s_glass = &glass;
static bool s_mic_ring_ready, s_avatar_up, s_face_active, s_dark, s_call_mic_on;
static bool hidden = true, capturing, call;
static bool *s_call_mic = &hidden;
static unsigned generation, invalidations;
static unsigned muse_mic_ring_generation(void) { return generation; }
static bool muse_mic_ring_on(void) { return capturing; }
static bool muse_voice_in_call(void) { return call; }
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
    s_mic_ring_ready = s_avatar_up = s_face_active = true;
    glass.mode = GLASS_HOME;
    check(false, 0);
    capturing = true;
    generation++;
    check(false, 1); // non-call recording
    call = true;
    for(int mode = GLASS_HOME; mode <= GLASS_REPLY; mode++) {
        glass.mode = mode;
        check(true, 2);
    }
    s_face_active = false;
    check(false, 3);
    s_face_active = true;
    check(true, 4);
    glass.mode = GLASS_NOTE;
    check(false, 5);
    glass.mode = GLASS_OFF;
    check(false, 5);
    glass.mode = GLASS_LISTEN;
    s_glass = 0;
    check(false, 5);
    s_glass = &glass;
    check(true, 6);
    capturing = false;
    generation++;
    check(false, 7);
    call = false;
    check(false, 7);
}
