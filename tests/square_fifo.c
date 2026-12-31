// SPDX-License-Identifier: Apache-2.0
#include <assert.h>
#include <string.h>
#include "muse_motion.h"
#include "boards/qmi8658_motion.h"
#include "boards/s3_18_motion.h"

static bool asleep = true, lift = true, scheduled, timeout, legacy, read_fault;
static uint8_t reg[256] = {[0] = 5, [0x4d] = 0x80, [0x2e] = 1, [0x3a] = 192};
static uint8_t fifo[60];
static int resets, bursts;
static int reset_wait;
static int enable(bool on) { return muse_qmi8658_enable(NULL, on); }
static int sample(muse_motion_sample_t *a) {
    int err = muse_qmi8658_read(a);
    if (!err) *a = muse_s3_18_axes(*a);
    return err;
}
const board_t *muse_board = &(board_t){ enable, sample };
bool muse_settings_lift_wake(void) { return lift; }
bool muse_state_asleep(void) { return asleep; }
bool muse_settings_face_down_quiet(void) { return false; }
bool muse_settings_quiet_hours(void) { return scheduled; }
unsigned muse_settings_quiet_hour(bool end) { return end ? 7 : 23; }
bool muse_clock_local(struct tm *out) { out->tm_hour = 0; return true; }
int muse_settings_rotation(void) { return 4; }
int muse_settings_upright(void) { return 0; }
void vTaskDelay(int ticks) {}

int i2c_master_bus_add_device(i2c_master_bus_handle_t b, const i2c_device_config_t *cfg,
                              i2c_master_dev_handle_t *dev) {
    *dev = (void *)reg;
    return 0;
}
int i2c_master_transmit(i2c_master_dev_handle_t d, const uint8_t *p, size_t n, int ms) {
    assert(n == 2);
    reg[p[0]] = p[1];
    if (*p == 0x60) {
        ++resets;
        reg[0x14] = reg[9] = reg[10] = reg[0x2d] = 0;
    }
    if (*p == 10) {
        assert(reg[9] == 128);
        if (p[1] == 4) assert(reg[8] == 0);
        if (p[1] == 5) {
            assert(reg[8] == 0x21 && reg[3] == 0x0d && reg[0x14] == 1);
            reg[0x14] |= 0x80;
        }
        reg[0x2d] = p[1] && !legacy && !timeout && !reset_wait ? 128 : 0;
        if (legacy && p[1]) reg[0x2f] = 1;
    }
    return 0;
}
int i2c_master_transmit_receive(i2c_master_dev_handle_t d, const uint8_t *p, size_t n,
                                uint8_t *dst, size_t len, int ms) {
    if (*p == 0x2d && reg[10] == 4 && reset_wait > 0) {
        if (--reset_wait == 0) reg[0x2d] = 128;
    }
    if (*p == 0x35 || *p == 0x2e) assert(!reg[0x14]);
    if (*p == 0x17) {
        assert(reg[0x14] == 129 && len == reg[0x15]*2u && len <= sizeof(fifo));
        if (read_fault) return ESP_FAIL;
        ++bursts;
        memcpy(dst, fifo, len);
    } else {
        memcpy(dst, reg + *p, len);
        if (*p == 0x2f) reg[*p] = 0;
    }
    return 0;
}

int main(int argc, char **argv) {
    assert(argc == 2);
    #define IS(x) (!strcmp(argv[1], (x)))
    uint32_t now = IS("wrap") ? UINT32_MAX - 1700 : 0;
    timeout = IS("start");
    reset_wait = IS("delay") ? 17 : 0;
    legacy = IS("legacy");
    for (int i = 0; i < 40 && !reg[0x14]; i++, now += 50) assert(!muse_motion_tick(now));
    assert(muse_motion_active());
    if (IS("start")) {
        assert(resets == 2 && muse_motion_poll_ms() == 50);
        return 0;
    }
    assert(muse_motion_poll_ms() == 150 && reg[0x14] == 1);
    now -= 50;
    reg[0x15] = 9;
    for (int j = 0; j < 3; ++j) fifo[j*6+5] = 192;
    for (int j = 0; j < 20; ++j) {
        assert(!muse_motion_tick(now + 120));
        assert(bursts == j);
        now += 150;
        assert(!muse_motion_tick(now) && bursts == j + 1);
    }
    if (IS("four")) {
        /* A four-sample batch with exactly two samples above 1.15 g.
         * A 37 ms interval would miss the classifier's 40 ms dwell. */
        reg[0x15] = 12;
        fifo[11] = fifo[17] = 179;
        fifo[23] = 192;
        assert(muse_motion_tick(now + 150));
        assert(muse_motion_wake_count() == 1 && !reg[0x14]);
        return 0;
    }
    if (IS("delay")) {
        assert(!reset_wait && resets == 1 && bursts == 20);
        return 0;
    }
    if (IS("button")) asleep = false;
    if (IS("schedule")) scheduled = true;
    if (IS("disable")) lift = false;
    if (IS("overflow")) reg[0x16] = 32;
    if (IS("oversize")) reg[0x15] = 33;
    if (IS("partial")) reg[0x15] = 8;
    if (IS("empty")) reg[0x15] = 0;
    if (IS("slow")) reg[0x15] = 3;
    if (IS("read")) read_fault = true;
    if (IS("timeout")) timeout = true;
    if (IS("late")) now += 600;
    if (IS("lift") || IS("wrap") || IS("legacy")) {
        for (int i = 0; i < 3; ++i) {
            fifo[6*i+1] = 60;
            fifo[6*i+5] = 234;
        }
        bool woke = false;
        for (int i = 0; i < 4 && !woke; ++i) woke = muse_motion_tick(now += 150);
        assert(woke && muse_motion_wake_count() == 1 && !reg[0x14]);
        asleep = false;
        assert(!muse_motion_tick(now+20) && muse_motion_poll_ms() == 20);
        return 0;
    }
    for (int i = 0; i < 20 && reg[0x14]; ++i) assert(!muse_motion_tick(now += 150));
    assert(!reg[0x14] && resets == 2 && !muse_motion_wake_count());
    if (IS("button")) assert(muse_motion_poll_ms() == 20);
    else if (IS("schedule") || IS("disable")) assert(!muse_motion_active());
    else {
        assert(muse_motion_poll_ms() == 50);
        for (int i = 0; i < 40; ++i) assert(!muse_motion_tick(now += 50));
        assert(muse_motion_active() && !reg[0x14] && resets == 2);
    }
}
