"""Run the square voice task's tap and playback decisions without a phone or mic."""
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import tempfile
import unittest


MUSE = Path(__file__).resolve().parents[1] / 'sdk/esp32/components/muse'
CC = shlex.split(os.environ.get('CC', 'cc'))


def function(source, decl):
    start = source.index(decl + '\n{')
    return source[start:source.index('\n}', start) + 2]


@unittest.skipUnless(shutil.which(CC[0]), 'requires a host C compiler')
class PhoneTurn(unittest.TestCase):
    def test_square_phone_gestures(self):
        voice = (MUSE / 'muse_voice.c').read_text()
        ui = (MUSE / 'muse_ui.c').read_text()
        start = voice.index('        if (physical && route == MG_ROUTE_BLE')
        tap = voice[start:voice.index('\n#endif', start)]
        start = voice.index('    unsigned stop = atomic_exchange')
        stop = voice[start:voice.index('    if (!muse_settings_bt_voice()', start)]
        code = r'''
#include <assert.h>
#include <stdatomic.h>
#include <stdbool.h>
#define CONFIG_MUSE_SQUARE_BT_VOICE 1
typedef enum { FACE_NONE, FACE_THINKING, FACE_RESPONDING } face_t;
enum { MG_ROUTE_BLE, MG_ROUTE_WIFI, MUSE_VOICE_VIEW_SPEAKING };
static face_t s_face;
static int starts, ends, flushes, holds, route;
static bool s_face_playing, s_phone_held, direct, live, ready, enabled, proof, supported;
static bool physical, gated, pending_down, held, up, locked, asleep, s_dark, menu, s_face_active;
static atomic_bool s_shutdown;
static atomic_uint s_stop_reply, s_reply_id;
static int s_face_pending, s_press_input_epoch, epoch;
#define muse_voice_in_call() direct
#define muse_voice_wifi_busy() direct
#define muse_call_active() live
#define muse_call_owner_active() live
#define muse_voice_phone_busy() (live || s_face_playing)
#define muse_settings_bt_voice() enabled
#define mg_ble_ptt_ready() ready
#define mg_ble_output_ok() proof
#define muse_call_supported() supported
#define muse_call_available() ready
#define muse_voice_ptt_enabled() true
#define muse_input_call_epoch() epoch
#define muse_input_clear_call_pending(x) ((void)0)
#define muse_state_nudge() ((void)0)
#define muse_state_asleep() asleep
#define muse_menu_is_open() menu
#define muse_voice_call_view() 0
#define muse_voice_ptt_call() false
#define call_locked() locked
#define pre_reset() ((void)0)
#define muse_call_end_from(x) (++ends)
#define muse_call_start_from(x) (++starts)
#define too_short(x) ((void)0)
#define mg_voice_claim(x) (flushes += (x))
#define mg_voice_audible() s_face_playing
#define muse_state_set_level(x) ((void)0)
#define face_show(x) (s_face = (x))
static bool ptt_hold_gate(bool *tap) { *tap = up; return held; }
''' + '\n'.join(function(voice, decl) for decl in (
            'bool muse_voice_animating(void)', 'bool muse_voice_phone_reply(void)',
            'void muse_voice_stop_phone_reply(void)', 'bool muse_voice_phone_call_ready(void)',
        )) + '\n' + function(ui, 'static bool can_interrupt_reply(void)') + r'''
static void press(void) {
    bool phone_call = live;
    bool already_gated = gated;
    do {
''' + tap + r'''
        if (gated && !already_gated) holds++;
    } while (0);
}
static void update(void) {
''' + stop + r'''
}
int main(void) {
    route = MG_ROUTE_BLE;
    s_face_active = true;
    for (unsigned mask = 0; mask < 4096; ++mask) {
        ready = mask & 1; enabled = mask & 2; proof = mask & 4; supported = mask & 8;
        physical = mask & 16; up = mask & 32; locked = !(mask & 64); asleep = !(mask & 128);
        gated = !(mask & 256); pending_down = !(mask & 512);
        s_shutdown = !(mask & 1024); epoch = !(mask & 2048);
        press();
        assert(starts == (mask == 4095));
        assert(!holds);
    }
    route = MG_ROUTE_WIFI; press(); assert(starts == 1);
    route = MG_ROUTE_BLE; held = true; press(); assert(starts == 1 && holds == 1);
    held = gated = false; live = true; press(); assert(ends == 1 && starts == 1);
    live = false;
    assert(!muse_voice_animating());
    s_phone_held = true; assert(muse_voice_animating() && !can_interrupt_reply());
    s_phone_held = false; s_face = FACE_THINKING; assert(muse_voice_animating());
    s_face = FACE_RESPONDING; s_face_playing = true; s_reply_id = 1;
    assert(can_interrupt_reply());
    menu = true; assert(!can_interrupt_reply()); menu = false;
    s_dark = true; assert(!can_interrupt_reply()); s_dark = false;
    muse_voice_stop_phone_reply(); s_reply_id++; update(); assert(!flushes);
    muse_voice_stop_phone_reply(); live = true; update(); assert(!flushes && !can_interrupt_reply());
    live = false; direct = true; assert(!can_interrupt_reply()); direct = false;
    press(); update(); update();
    assert(starts == 1 && ends == 1 && flushes == 1 && !muse_voice_animating());
}
'''
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / 'phone.c'
            src.write_text(code)
            exe = src.with_suffix('.exe' if os.name == 'nt' else '')
            subprocess.run([*CC, '-std=c11', '-Wall', '-Werror', str(src), '-o', str(exe)], check=True)
            subprocess.run([str(exe)], check=True)
