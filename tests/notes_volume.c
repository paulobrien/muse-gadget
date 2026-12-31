// SPDX-License-Identifier: Apache-2.0
/* Feed the production recognizer, page guard, release and click callbacks
 * the same events LVGL sends for a drag starting on the Stop control. */
#include "muse_journal.h"
#include "muse_volume_swipe.h"
#include <assert.h>

#define CONFIG_MUSE_LONG_NOTES 1
typedef int lv_obj_t;
typedef int lv_event_t;
typedef int lv_event_code_t;
typedef struct { int x,y; } lv_point_t;
enum { LV_EVENT_PRESSED, LV_EVENT_PRESSING, LV_EVENT_LONG_PRESSED, LV_EVENT_RELEASED, LV_EVENT_PRESS_LOST };
static int tile, face, tv, *s_notes=&tile, *s_face=&face, *s_tv=&tv, *active=&tile;
static int scroll_x, volume=50, codec=50, writes, hint, s_h;
static bool s_face_active, s_swipe_enabled=true, s_touch_talk_down, scrolling, blocked;
static bool s_volume_swiping, speaker=true, asleep, s_speaker;
static struct { bool audio_init; } board={true}, *muse_board=&board;
static struct { bool data; } s_image_dsc;
static muse_volume_swipe_t s_volume_swipe;
static journal_view_t state;
void muse_journal_view(journal_view_t *v) { *v=state; }
#define lv_tileview_get_tile_active(t) active
#define lv_obj_is_scrolling(t) scrolling
#define lv_obj_get_scroll_x(t) scroll_x
#define lv_obj_get_x(p) (*(p))
#define muse_state_asleep() asleep
#define muse_menu_is_open() false
#define lv_obj_has_flag(o,f) true
#define lv_event_get_target(e) (e)
static lv_event_t *lv_event_get_current_target(lv_event_t *e) { return e; }
#define lv_event_get_code(e) (*(e))
#define lv_event_stop_processing(e) ((void)(e),blocked=true)
static lv_point_t cursor;
#define lv_indev_get_point(i,p) (*(p)=cursor)
#define muse_settings_volume() volume
#define muse_settings_set_volume(v) (volume=(v),++writes)
#define muse_audio_set_volume(v) (codec=(v))
#define muse_settings_speaker_on() speaker
#define muse_settings_set_speaker_on(b) (speaker=(b))
#define show_speaker(b) ((void)0)
#define show_volume_hint(v) (hint=(v))
#define update_tileview_swipe() ((void)0)

#include "gestures.inc"

static void touch(int event, int x, int y) {
    cursor=(lv_point_t){x,y};
    on_volume_swipe(&event);
}
static bool clicked(void) {
    int e=0;
    blocked=false;
    skip_volume_click(&e);
    return !blocked;
}
int main(void) {
    for(int h=448;h<=466;h+=18) {
        s_h=h;
        tile=368; scroll_x=tile;
        state.action=J_RECORD;
        assert(!volume_swipe_allowed());
        state.action=J_PLAY;
        scrolling=true; assert(!volume_swipe_allowed()); scrolling=false;
        scroll_x--; assert(!volume_swipe_allowed()); scroll_x++;
        asleep=true; assert(!volume_swipe_allowed()); asleep=false;
        assert(volume_swipe_allowed());
        volume=codec=50; writes=0;
        touch(LV_EVENT_PRESSED,150,200);
        touch(LV_EVENT_PRESSING,153,80);
        assert(codec>50 && hint==codec && volume==50 && s_volume_swiping);
        touch(LV_EVENT_RELEASED,153,80);
        assert(!clicked() && writes==1 && volume==codec && !s_volume_swiping);
        touch(LV_EVENT_PRESSED,150,200);
        touch(LV_EVENT_RELEASED,150,200);
        assert(clicked() && writes==1);
        touch(LV_EVENT_PRESSED,150,90);
        touch(LV_EVENT_PRESSING,110,91);
        touch(LV_EVENT_PRESSING,109,230);
        touch(LV_EVENT_PRESS_LOST,109,230);
        assert(writes==1 && !s_volume_swipe.claimed);
        touch(LV_EVENT_PRESSED,150,50);
        touch(LV_EVENT_PRESSING,150,h-20);
        assert(!speaker && !codec);
        state.action=0;
        touch(LV_EVENT_PRESSING,150,h-15);
        touch(LV_EVENT_RELEASED,150,h-15);
        assert(!clicked() && writes==2 && !volume && !s_volume_swiping);
        state.action=J_PLAY;
        touch(LV_EVENT_PRESSED,150,250);
        touch(LV_EVENT_PRESSING,150,100);
        touch(LV_EVENT_RELEASED,150,100);
        assert(!clicked() && speaker && volume>0 && writes==3);
    }
}
