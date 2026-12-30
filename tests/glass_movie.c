// SPDX-License-Identifier: Apache-2.0
/* Exercise both display shapes with a simulated frame producer. */
#include <assert.h>
#include <stdbool.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stddef.h>
#define GLASS_MOVIE 1
enum { MUSE_AVATAR_FAST_SMOOTH=1, GLASS_HOME=1, MUSE_MODE_IDLE=0 };
typedef struct { unsigned revision; } muse_avatar_image_t;
typedef int lv_timer_t;
static int s_frame_timer, ready, refs, invalidations, s_canvas, s_last_mode;
static unsigned s_avatar_revision;
static atomic_uint s_glass_mode;
static bool s_glass=true, s_dark, s_glass_visible=true, s_avatar_visible=true;
static struct { int filter; } s_avatar_transform = { MUSE_AVATAR_FAST_SMOOTH };
static muse_avatar_image_t a={1}, b={2}, *current;
static const muse_avatar_image_t *muse_avatar_motion_acquire(void)
{
    if(current) refs++;
    return current;
}
static void muse_avatar_release(const muse_avatar_image_t *p) {assert(p && refs>0);refs--;}
static void lv_obj_invalidate(int obj) {assert(obj==s_canvas);invalidations++;}
static void lv_timer_ready(int timer) {assert(timer==s_frame_timer);ready++;}
#define muse_state_mode(p) MUSE_MODE_IDLE
#define mic_ring_sync() ((void)0)
#define turn_dot_sync() ((void)0)
#if CONFIG_MUSE_BOARD_WAVESHARE_S3_18
static int64_t s_drag_start, now;
static int s_indev = 1;
static int deferred;
static atomic_bool s_swipe_paused;
#define lv_indev_get_display(i) (i)
#define lv_display_get_refr_timer(d) (d)
#define lv_timer_reset(timer) do {assert((timer) == s_indev); ++deferred;} while (0)
#define esp_timer_get_time() now
#define LV_INDEV_STATE_PRESSED 1
#define lv_indev_get_state(i) (i)
#endif
#include "movie.inc"

int main(void)
{
    atomic_store(&s_glass_mode,GLASS_HOME);
    current=&a;
#if CONFIG_MUSE_BOARD_WAVESHARE_S3_18
    s_drag_start = 5000;
    now = 25000;
    prioritise_drag();
    assert(deferred == 1);
    atomic_store(&s_swipe_paused, true);
    prioritise_drag();
    atomic_store(&s_swipe_paused, false);
    s_last_mode = 1;
    prioritise_drag();
    s_last_mode = MUSE_MODE_IDLE;
    now = 53000;
    prioritise_drag();
    assert(deferred == 1);
    mode_watch(NULL);
    assert(!ready && !refs);
    now = 165000;  // A long press must not keep the movie paused.
#endif
    mode_watch(NULL);
    assert(ready==1 && !refs);
    movie_refresh(true,1000);
    assert(refs==1 && s_movie==&a && invalidations==1);
    /* Publication between bands must leave the older frame valid. */
    current=&b;
    assert(s_movie==&a);
    atomic_store(&s_movie_drawn,true);
    movie_refresh(false,51000);
    assert(!refs && !s_movie && s_movie_frames==1);
    movie_refresh(true,52000);
    assert(s_movie==&b && invalidations==2);
    movie_refresh(false,53000);  /* no avatar draw this time */
    assert(!refs && s_movie_frames==1);
    for(int i=0;i<3;i++) {
        mode_watch(NULL);
        movie_refresh(true,60000);
        atomic_store(&s_movie_drawn,true);
        movie_refresh(false,110000);
    }
    assert(!refs && ready==1 && invalidations==2 && s_movie_frames==2 && !s_movie_stalls);
    current=&a;
    movie_refresh(true,200000);
    atomic_store(&s_movie_drawn,true);
    movie_refresh(false,220000);
    assert(!refs && s_movie_stalls==1);
    for(int i=0;i<4;i++) {
        s_dark=i==0;
        s_glass_visible=i!=1;
        atomic_store(&s_glass_mode,i==2?0:GLASS_HOME);
        if(i==3) current=NULL;
        movie_refresh(true,250000);
        assert(!refs && !s_movie);
        movie_refresh(false,251000);
    }
    assert(!refs && s_movie_frames==3);
}
