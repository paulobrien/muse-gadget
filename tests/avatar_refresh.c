#include <assert.h>
#include <stdint.h>
#include <stdatomic.h>
#include <stdbool.h>
#include <stddef.h>
#include <string.h>

#define LV_MIN(a,b) ((a)<(b)?(a):(b))
#define CONFIG_MUSE_ENHANCED_UI 1
#define CONFIG_MUSE_AVATAR_ANIMATIONS 1
#define pdMS_TO_TICKS(ms) (ms)
typedef struct { uint16_t *pixels; int width, height; } muse_avatar_pixels_t;
typedef struct { muse_avatar_pixels_t data; const uint8_t *mask; } muse_avatar_image_t;
static const uint8_t *muse_avatar_image_alpha(const muse_avatar_image_t *im) { return im->mask; }
static int ring, canvas, *s_ring = &ring, *s_canvas = &canvas;
static int lv_obj_get_index(int *obj) { return *obj; }
static void lv_obj_move_to_index(int *obj, int at) {
    assert(obj == s_ring && at < 3);  /* Captions start at index 3. */
    canvas += at > ring ? -1 : 1;
    ring = at;
}
static atomic_bool s_running;
static atomic_uint s_yields;
static bool call, asleep, stuck;
static size_t available, released;
static int64_t now;
static bool busy_with_reserve(size_t reserve) { return call || available < reserve; }
static bool muse_state_asleep(void) { return asleep; }
static int64_t esp_timer_get_time(void) { return now; }
static void vTaskDelay(int ms) {
    now += ms * 1000;
    if (!stuck) { s_running = false; available += released; }
}
#include "avatar_decisions.h"

int main(void) {
    canvas = 2;  /* ring, face background, canvas, captions */
    ring_stack(false);
    ring_stack(false);
    assert(ring == 2 && canvas == 1);
    ring_stack(true);
    ring_stack(true);
    assert(ring == 0 && canvas == 2);
    uint16_t p[64*64] = {0};
    muse_avatar_image_t im = {{p,64,64},NULL};
    assert(ring_behind_avatar(&im));
    p[0] = 0xffff;  /* A hand at one corner. */
    assert(ring_behind_avatar(&im));
    memset(p, 0xff, sizeof p);
    assert(!ring_behind_avatar(&im));
    memset(p, 0, 8*64*sizeof *p);
    memset(p+56*64, 0, 8*64*sizeof *p);
    assert(!ring_behind_avatar(&im));  /* Bright clip, black bars. */
    memset(p, 0, sizeof p);
    for (int y=0; y<64; ++y) for (int x=8; x<56; ++x) p[64*y+x]=0xffff;
    assert(!ring_behind_avatar(&im));
    im.mask = (const uint8_t *)p;
    assert(ring_behind_avatar(&im));

    int64_t next = 0;
    available = 42*1024;
    released = 8*1024;
    assert(!begin_refresh(&next) && !s_yields);  /* No decoder to park. */
    call = s_running = true;
    assert(!begin_refresh(&next) && s_running && !s_yields);
    call = false;
    assert(begin_refresh(&next) && s_yields == 1 && !s_running);
    end_refresh();
    assert(!s_yields);
    s_running = true;
    available = 34*1024;
    assert(!begin_refresh(&next) && next == now + 30000000 && !s_yields);
    stuck = s_running = true;
    int64_t before = now;
    assert(!begin_refresh(&next) && now-before == 3000000 && !s_yields);
    s_running = false;
    available = 52*1024;
    asleep = true;
    assert(!begin_refresh(&next) && !s_yields);
}
