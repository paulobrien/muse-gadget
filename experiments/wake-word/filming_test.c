// SPDX-License-Identifier: Apache-2.0
// Override only the constant sensor readings from the SDK's default test board.
#define muse_state_power fixed_power
#define muse_state_asleep fixed_sleep
#define muse_state_on_battery fixed_battery
#define muse_ui_face_active fixed_face
#define muse_settings_speaker_on fixed_sound
#include "muse_wakeword_glue_fakes.h"
#undef muse_state_power
#undef muse_state_asleep
#undef muse_state_on_battery
#undef muse_ui_face_active
#undef muse_settings_speaker_on

static bool battery, asleep, settings, muted, calling;
static fake_power_t muse_state_power(void) { return (fake_power_t){.usb = !battery}; }
static bool muse_state_asleep(void) { return asleep; }
static bool muse_state_on_battery(void) { return battery; }
static bool muse_ui_face_active(void) { return !settings; }
static bool muse_settings_speaker_on(void) { return !muted; }
static bool muse_voice_in_call(void) { return calling; }

#ifdef NDEBUG
#error Filming tests require assertions
#endif
#define main sdk_glue_main
#include "muse_wakeword_glue_harness.c"
#undef main

static void poll_demo(void)
{
    demo_poll();
    apply_requests();
}

// Repeatable noise burst for the state machine. No recordings or voice service.
static void burst(void)
{
    uint32_t seed = 1234;
    for (int frame = 0; frame < PH_TAKE; frame++) {
        poll_demo();
        if (!s_applied_enabled) return;
        int16_t pcm[MUSE_AUDIO_CHUNK] = {0};
        if (frame >= 6 && frame < 41) {
            for (int i = 0; i < MUSE_AUDIO_CHUNK; i++) {
                seed = 1664525u * seed + 1013904223u;
                pcm[i] = (int16_t)((seed >> 19) - 4096);
            }
        }
        muse_wakeword_input_t input = next_input(pcm);
        tick(&input);
        now_us += 20000;
    }
    poll_demo();
}

static void enable_from_menu(void)
{
    settings = true;
    poll_demo();
    muse_phrase_set_filming(true);
    poll_demo();
    assert(muse_phrase_filming() && !s_applied_enabled);
    settings = false;
    poll_demo();
    now_us += 2000000;
    poll_demo();
    assert(muse_phrase_filming() && s_applied_enabled && permitted());
}

int main(void)
{
    start();
    s_mode = MUSE_WAKE_OFF;
    s_applied_enabled = saved_on = false;
    for (int i = 0; i < PH_N; i++) {
        muse_phrase_console("molly.take");
        burst();
    }
    muse_phrase_set_filming(true);
    poll_demo();
    assert(!s_demo && !muse_phrase_trained());
    muse_phrase_console("molly.test");
    burst();
    assert(!wake_calls && muse_phrase_trained());
    battery = true;
    enable_from_menu();
    int64_t end = s_film_until;
    burst();
    assert(wake_calls == 1);
    calling = true;
    burst();
    calling = false;
    s_playback = true;
    burst();
    s_playback = false;
    burst();
    assert(wake_calls == 1);
    burst();
    assert(wake_calls == 2);
    now_us += 9000000;  // call failed to connect
    poll_demo();
    assert(s_result == DEMO_LIVE && s_film_until == end);
    now_us = end;
    poll_demo();
    assert(!s_demo && !s_applied_enabled && muse_phrase_trained());

    enable_from_menu();
    settings = true;
    poll_demo();
    assert(!s_applied_enabled && muse_phrase_filming());
    muse_phrase_set_filming(false);
    poll_demo();
    assert(!s_demo && muse_phrase_trained());

    bool *stops[] = {&muted, &asleep, &locked};
    for (int i = 0; i < 3; i++) {
        enable_from_menu();
        *stops[i] = true;
        poll_demo();
        *stops[i] = false;
        poll_demo();
        assert(!s_demo && !s_applied_enabled && muse_phrase_trained());
    }
    now_us += 1800000001LL;
    poll_demo();
    assert(!s_ph && !muse_phrase_trained() && !saved_calls && !saved_on && !posted_n);
    puts("Filming mode tests passed");
}
