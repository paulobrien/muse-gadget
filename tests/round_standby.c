// SPDX-License-Identifier: Apache-2.0
#include <assert.h>
#include <string.h>
#include "muse_motion.h"
#include "boards/qmi8658_motion.h"

static bool scheduled, face;
static bool asleep = true, lift = true, irq, wake, floating, timeout;
static uint8_t reg[256] = {[0] = 5, [0x4d] = 0x80, [0x2e] = 1, [0x3a] = 64};
static int signals, delay;
static bool legacy, slow;
static void (*fire)(void *);
static int enable(bool on) { return muse_qmi8658_enable(NULL, on); }
const board_t *muse_board = &(board_t){ enable, muse_qmi8658_read };
bool muse_settings_lift_wake(void) { return lift; }
bool muse_state_asleep(void) { return asleep; }
bool muse_settings_face_down_quiet(void) { return face; }
bool muse_settings_quiet_hours(void) { return scheduled; }
unsigned muse_settings_quiet_hour(bool end) { return end ? 7 : 23; }
bool muse_clock_local(struct tm *out) { out->tm_hour = 0; return true; }
int muse_settings_rotation(void) { return 4; }
int muse_settings_upright(void) { return 0; }
void vTaskDelay(int ticks) {}
TaskHandle_t xTaskGetCurrentTaskHandle(void) { return reg; }
void vTaskNotifyGiveFromISR(TaskHandle_t owner, int *woken) { assert(owner == reg); signals++; }
int gpio_config(const gpio_config_t *p) {
    assert(p->pin_bit_mask == BIT64(21) && p->mode == GPIO_MODE_INPUT);
    return 0;
}
int gpio_intr_enable(int p) { assert(p == 21 && wake); irq = true; return 0; }
int gpio_intr_disable(int p) { assert(p == 21); irq = false; return 0; }
int gpio_wakeup_enable(int p, int level) {
    assert(p == 21 && level == GPIO_INTR_HIGH_LEVEL);
    wake = true;
    return 0;
}
int gpio_wakeup_disable(int p) { assert(p == 21); wake = false; return 0; }
int gpio_get_level(int p) { assert(p == 21); return !floating && (reg[12] >> 7); }
int gpio_isr_handler_add(int p, void (*fn)(void *), void *arg) {
    assert(p == 21 && !arg);
    fire = fn;
    return 0;
}
int esp_sleep_enable_gpio_wakeup(void) { return 0; }
int muse_gpio_isr_service(void) { return 0; }
int i2c_master_bus_add_device(i2c_master_bus_handle_t b, const i2c_device_config_t *cfg,
                              i2c_master_dev_handle_t *dev) {
    *dev = (void *)reg;
    return 0;
}
int i2c_master_transmit(i2c_master_dev_handle_t d, const uint8_t *p, size_t n, int ms) {
    assert(n == 2);
    reg[p[0]] = p[1];
    if (p[0] == 10) {
        assert(reg[8] == 0 && reg[9] == 128);
        delay = slow && p[1] ? 17 : 0;
        reg[0x2d] = p[1] && !legacy && !slow && !timeout ? 128 : 0;
        if (legacy && p[1]) reg[0x2f] = 1;
    }
    return 0;
}
int i2c_master_transmit_receive(i2c_master_dev_handle_t d, const uint8_t *p, size_t n,
                                uint8_t *dst, size_t len, int ms) {
    if (*p == 0x2d && delay && --delay == 0) reg[*p] = 128;
    memcpy(dst, reg + *p, len);
    if (*p == 0x2f) reg[*p] = 0;
    return 0;
}
int main(int argc, char **argv) {
    assert(argc == 2);
    #define IS(x) (!strcmp(argv[1], (x)))
    floating = IS("pin");
    timeout = IS("timeout");
    slow = IS("slow");
    legacy = IS("legacy");
    for (unsigned ms = 0; ms <= 2000; ms += 50) assert(!muse_motion_tick(ms));
    assert(muse_motion_active());
    if (floating || timeout) {
        assert(!irq && !wake && muse_motion_poll_ms() == 50 && reg[8] == 0x21);
        return 0;
    }
    assert(irq && wake && reg[11] == 45 && reg[2] == 0x48 && muse_motion_poll_ms() == 1000);
    if (IS("silent")) reg[0x2e] = 0;
    if (IS("reset")) {
        reg[8] = 0;
        assert(!muse_motion_tick(3000));
        assert(!irq && !wake && reg[8] == 0x21 && muse_motion_poll_ms() == 50);
        return 0;
    }
    for (unsigned ms = 3000; ms <= 12000; ms += 1000) assert(!muse_motion_tick(ms));
    assert(irq && wake);
    if (IS("repeat")) {
        unsigned now = 12000;
        for (int i = 1; i <= 12; ++i) {
            assert(irq && wake);
            reg[0x2f] = 4;
            fire(NULL);
            now += 20;
            assert(signals == i && !muse_motion_tick(now));
            assert(!irq && !wake);
            for (int j = 0; j < 40; ++j) {
                now += 50;
                assert(!muse_motion_tick(now));
            }
        }
        assert(irq && wake);
        return 0;
    }
    if (IS("button")) asleep = false;
    else if (IS("disable")) lift = false;
    else if (IS("schedule")) scheduled = true;
    else if (IS("drift")) reg[0x36] = 9;
    else {
        if (!IS("spurious")) reg[0x2f] = 4;
        if (IS("lift")) reg[0x3a] = 77;
        if (IS("face")) { face = true; reg[0x3a] = 192; }
        if (!IS("miss")) {
            fire(NULL);
            assert(!irq && signals == 1);
        }
    }
    unsigned t = IS("miss") || IS("drift") ? 13000 : 12020;
    assert(!muse_motion_tick(t));
    assert(!irq && !wake && !reg[11]);
    if (IS("silent")) {
        /* No data-ready during WoM, followed by fresh tilted samples. */
        reg[0x2e] = 1;
        reg[0x36] = 60;
        reg[0x3a] = 22;
        assert(!muse_motion_tick(t+50));
        assert(muse_motion_tick(t+100));
        return 0;
    }
    if (IS("schedule")) assert(muse_motion_quiet() && !muse_motion_active());
    else if (IS("disable")) assert(!muse_motion_active() && !reg[8]);
    else if (IS("button")) assert(muse_motion_poll_ms() == 20);
    else {
        assert(muse_motion_poll_ms() == 50);
        assert(muse_motion_tick(t+50) == IS("lift"));
        if (!face) reg[0x3a] = 64;
        for (int i = 2; i <= 85; i++) assert(!muse_motion_tick(t+50*i));
        assert(irq == (!IS("miss") && !IS("spurious")));
        assert(muse_motion_quiet() == face);
    }
    return 0;
}
