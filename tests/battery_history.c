// SPDX-License-Identifier: Apache-2.0
/* Compile using the SDK's battery fakes and real power meter. */
#include <assert.h>
#define main sdk_meter_main
#include "muse_battery_harness.c"
#undef main

static void sample(int sec, bool usb, int pct, int mv, bool done)
{
    s_clock = (int64_t)sec * 1000000;
    muse_power_t p = { .usb = usb, .battery_pct = pct, .battery_mv = mv,
                       .charging = usb && !done, .charge_done = done };
    muse_battery_note_power(&p, !usb);
}

int main(int argc, char **argv)
{
    static bh_curve_t c;
    uint32_t revision = 0;
    bool ok;
    strcpy(s_flash, "test.nvs");
    if (argc == 2) {
        FILE *f = fopen(s_flash, "rb");
        assert(f && fread(s_nvs_keys, sizeof(s_nvs_keys), 1, f) == 1);
        fclose(f);
        muse_battery_init();
        assert(muse_battery_history(&c, &revision, &ok) && ok);
        if (!strcmp(argv[1], "restore")) {
            assert(c.count == 222 && c.points[220].mv == 3680 && c.points[221].mv == 3810);
            sample(3, true, 77, 3815, false);
            assert(muse_battery_history(&c, &revision, &ok) && c.count == 223);
            assert(c.points[222].sec == 65125 && (c.points[222].flags & BH_BREAK));
            muse_battery_reset();
            assert(muse_battery_history(&c, &revision, &ok) && c.count == 0);
            assert(!nvs_find(HISTORY_KEY, false));
        } else {
            assert(!strcmp(argv[1], "cleared") && c.count == 0);
        }
        return 0;
    }
    muse_battery_init();
    sample(0, true, 90, 4110, false);
    sample(2, true, 95, 4160, true);
    sample(300, true, 95, 4160, true);
    sample(302, false, 95, 4045, false);
    for (int i = 10; i <= 18 * 3600; i += 10) {
        sample(302 + i, false, 95 - i / 3600, 4045 - i / 180, false);
    }
    sample(65112, false, 77, 3680, false);
    sample(65122, true, 77, 3810, false);
    assert(muse_battery_history(&c, &revision, &ok) && ok);
    assert(!muse_battery_history(&c, &revision, &ok));
    assert(c.count == 222 && c.points[0].flags == (BH_BREAK|BH_CHARGING|BH_USB));
    assert(c.points[1].flags == (BH_USB|BH_DONE));
    assert(c.points[3].sec == 302 && c.points[3].flags == 0);
    assert(c.points[c.count-2].mv == 3680 && c.points[c.count-1].mv == 3810);
    nvs_key_t *stored = nvs_find(HISTORY_KEY, false);
    assert(stored && bh_valid(&c, stored->len));
    assert(!memcmp(&c, stored->value, stored->len));
    assert(!bh_valid(&c, stored->len - 1));
    c.points[3].sec = 1;
    assert(!bh_valid(&c, stored->len));
    bh_log_t log = {0};
    unsigned saves = 0;
    for (int i = 0; i < 48 * 3600; i += 10)
        saves += bh_sample(&log, i, 3900, 85, false, false, false);
    assert(saves == 47 && log.curve.count == BH_CAP);
    assert(bh_valid(&log.curve, sizeof(log.curve)));
    bh_log_t restored = { .curve = log.curve };
    bh_sample(&restored, 5, 0, -1, true, false, false);
    const bh_point_t *last = &restored.curve.points[BH_CAP-1];
    assert(last->sec == log.curve.points[BH_CAP-1].sec + 5);
    assert(last->flags == (BH_USB | BH_BREAK) && last->pct == -1 && last->mv == 0);
    bh_log_t bounce = {0};
    assert(!bh_sample(&bounce, 0, 3800, 60, false, false, false));
    assert(bh_sample(&bounce, 10, 3900, 60, true, true, false));
    assert(!bh_sample(&bounce, 12, 3900, 60, false, false, false));
    assert(!bh_sample(&bounce, 14, 3910, 60, true, false, false));
    assert(bh_sample(&bounce, 70, 3920, 60, true, false, false));
    assert(!bh_sample(&bounce, 80, 3920, 60, true, false, false));
    puts("Battery history, transitions, flash, rollover and boot gap passed");
    return 0;
}
