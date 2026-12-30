// SPDX-License-Identifier: Apache-2.0
#include <assert.h>
#include <stdbool.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stddef.h>

typedef struct { int x, y; } lv_point_t;
typedef struct { lv_point_t point; int state; bool continue_reading; } lv_indev_data_t;
typedef int lv_indev_t;
typedef lv_indev_t lv_event_t;
typedef void (*lv_indev_read_cb_t)(lv_indev_t *, lv_indev_data_t *);
#define ESP_OK 0
#define ESP_LOGW(...) ((void)0)
#define LV_INDEV_STATE_PRESSED 1
#define lv_indev_active() NULL
#define lv_event_get_user_data(e) (e)
#define lv_indev_get_read_timer(i) (i)
#define lv_timer_ready(t) (++*(t))
#define lv_indev_wait_release(i) (--*(i))
static struct { int io; } panel, *s_tp = &panel;
static uint8_t reg;
static int writes, reads, offline;
static int64_t now;
static uint32_t seq;
static lv_indev_data_t device;
static int64_t esp_timer_get_time(void) {return now;}
static uint32_t muse_link_prompt_seq(void) {return seq;}
static int esp_lcd_panel_io_rx_param(int io, int addr, uint8_t *v, int n) {
    assert(!io && addr == 0xfe && n == 1);
    *v = reg;
    return offline;
}
static int esp_lcd_panel_io_tx_param(int io, int addr, uint8_t *v, int n) {
    assert(!io && addr == 0xfe && n == 1);
    ++writes;
    reg = *v;
    return 0;
}
static void read_panel(lv_indev_t *i, lv_indev_data_t *out) {
    assert(i);
    ++reads;
    *out = device;
}
#include "touch.inc"

int main(void) {
    touch_speed(true);
    assert(!writes); // V1
    s_cst = true;
    reg = 1;
    touch_speed(true);
    touch_speed(false);
    assert(!writes && reg == 1);
    reg = 0;
    touch_speed(true);
    assert(reg == 1 && s_fast && s_restore);
    touch_speed(false);
    assert(!reg && !s_fast && !s_restore);
    offline = 1;
    touch_speed(true);
    assert(s_retry && !reg);
    offline = 0;
    s_adapter_read = read_panel;
    lv_indev_t input = 0;
    lv_indev_data_t out = {0};
    device = (lv_indev_data_t){{70, 220}, 1, false};
    touch_between_strips(&input);
    device.point.x = 155;
    touch_between_strips(&input);
    assert(reads == 1 && input == 1);
    touch_read(&input, &out);
    assert(out.state && out.point.x == 70 && out.continue_reading && reg && !s_retry);
    touch_read(&input, &out);
    assert(out.state && out.point.x == 155 && !out.continue_reading && s_downs == 1);
    touch_between_strips(&input);
    assert(reads == 2);
    device.state = 0;
    touch_read(&input, &out);
    assert(!out.state);
    // Short tap that ended during the frame.
    device.state = 1;
    touch_between_strips(&input);
    device.state = 0;
    touch_read(&input, &out);
    assert(out.state && out.continue_reading);
    touch_read(&input, &out);
    assert(!out.state && s_early == 2);
    // A new pairing prompt or a long stall discards old contact.
    device.state = 1;
    touch_between_strips(&input);
    ++seq;
    device.state = 0;
    touch_read(&input, &out);
    assert(!out.state);
    device.state = 1;
    touch_between_strips(&input);
    now += 110000;
    device.state = 0;
    touch_read(&input, &out);
    assert(!out.state && s_early == 2);
    s_dark = true;
    device.state = 1;
    touch_between_strips(&input);
    assert(!s_pending);
}
