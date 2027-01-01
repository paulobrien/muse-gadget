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
static lv_indev_t *active;
#define lv_indev_active() active
#define LV_INDEV_STATE_RELEASED 0
static struct {bool gone, unsure;} s_muse_lcd_touch;
static bool muse_ui_touch_swiped(void) {return false;}
static void muse_input_touch_unread(void) {}
static void muse_lcd_touch_lose(void) {s_muse_lcd_touch.gone=true;}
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
typedef int lv_timer_t;
typedef int lv_display_t;
typedef struct { struct { int int_gpio_num; } config; } panel_t, *esp_lcd_touch_handle_t;
#define GPIO_NUM_NC (-1)
#define LV_DEF_REFR_PERIOD 15
#define LV_EVENT_FLUSH_START 7
static int period;
static lv_indev_read_cb_t installed;
#define lv_indev_get_read_cb(i) read_panel
#define lv_indev_set_read_cb(i, cb) (installed = (cb))
#define lv_timer_set_period(t, ms) (period = (ms))
#define lv_display_add_event_cb(d, cb, code, i) assert((d) && (code) == LV_EVENT_FLUSH_START)
#include "touch.inc"
static void read_touch(lv_indev_t *input, lv_indev_data_t *out) {
    active = input;
    *out = (lv_indev_data_t){0};
    touch_read(input, out);
    active = NULL;
}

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
    lv_indev_t input = 0;
    lv_display_t display = 0;
    panel_t hw = {{GPIO_NUM_NC}};
    touch_capture(&display, &input, &hw, NULL);
    assert(!installed);
    hw.config.int_gpio_num = 3;
    touch_capture(&display, &input, &hw, retry_touch_speed);
    assert(installed == touch_read && period == 8);
    lv_indev_data_t out = {0};
    device = (lv_indev_data_t){{70, 220}, 1, false};
    touch_between_strips(&input);
    device.point.x = 155;
    touch_between_strips(&input);
    assert(reads == 2 && input == 1);
    read_touch(&input, &out);
    assert(out.state && out.point.x == 70 && out.continue_reading && reg && !s_retry);
    read_touch(&input, &out);
    assert(out.state && out.point.x == 155 && out.continue_reading && s_downs == 1);
    read_touch(&input, &out);
    assert(out.state && out.point.x == 155 && !out.continue_reading);
    touch_between_strips(&input);
    assert(reads == 3);
    device.state = 0;
    read_touch(&input, &out);
    assert(!out.state);
    // Short tap that ended during the frame.
    device.state = 1;
    touch_between_strips(&input);
    device.state = 0;
    read_touch(&input, &out);
    assert(out.state && out.continue_reading);
    read_touch(&input, &out);
    assert(!out.state && s_early == 2);
    // A new pairing prompt or a long stall discards old contact.
    device.state = 1;
    touch_between_strips(&input);
    ++seq;
    device.state = 0;
    read_touch(&input, &out);
    assert(!out.state);
    device.state = 1;
    touch_between_strips(&input);
    now += 110000;
    device.state = 0;
    read_touch(&input, &out);
    assert(!out.state && s_early == 2);
    touch_pause(true);
    assert(period == LV_DEF_REFR_PERIOD);
    device.state = 1;
    touch_between_strips(&input);
    assert(!s_pending);
    touch_pause(false);
    assert(period == 8);
    // Round panel has no CST820 power hook.
    touch_capture(&display, &input, &hw, NULL);
    int before = writes;
    s_retry = true;
    touch_between_strips(&input);
    assert(s_pending);
    touch_pause(true);
    assert(!s_pending);
    touch_pause(false);
    installed(&input, &out);
    assert(out.state && writes == before && s_retry);
}
