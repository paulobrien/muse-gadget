// SPDX-License-Identifier: Apache-2.0
/* Exercise the production event handlers with a fake clock, widgets and outbox. */
#include "muse_journal.h"
#include "muse_journal_store.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>

typedef struct { char text[180]; int width; bool hidden; } lv_obj_t;
typedef lv_obj_t lv_event_t;
static journal_view_t state;
static journal_action_t request;
static bool s_notes_visible, busy;
static unsigned leaves, count;
static uint32_t now;
void muse_journal_view(journal_view_t *v) { *v = state; }
bool muse_journal_valid(void) { return true; }
void muse_journal_leave(void) { ++leaves; }
bool muse_journal_request(journal_action_t a)
{
    if (busy) return false;
    request = a;
    ++count;
    return true;
}
static void set_text(lv_obj_t *obj, const char *text)
{
    assert(strlen(text) < sizeof(obj->text));
    strcpy(obj->text, text);
}
#define lv_tick_get() now
#define lv_tick_elaps(t) (now - (t))
#define lv_display_trigger_activity(...) ((void)0)
#define muse_state_poke() ((void)0)
#define lv_obj_set_width(o,v) ((o)->width = (v))
#define muse_theme_set_style_bg_color(...) ((void)0)
#define lv_obj_set_flag(o,f,v) ((o)->hidden = (v))
#define lv_event_get_current_target(e) (e)

/* NOTES_UI */

int main(void)
{
    lv_obj_t widgets[11] = {0};
    s_quick = (notes_ui_t) {
        .status=widgets, .main=widgets+1, .label=widgets+2, .play=widgets+3,
        .delete_btn=widgets+4, .delete_text=widgets+5, .timer=widgets+6,
        .hint=widgets+7, .fill=widgets+8
    };
    on_journal(s_quick.main);
    assert(!count);
    muse_notes_tile_visible(true);
    muse_notes_tile_visible(true);
#if CONFIG_MUSE_BOARD_WAVESHARE_S3_175C || CONFIG_MUSE_BOARD_WAVESHARE_S3_18
    assert(!count);
    muse_notes_tile_tick();
#endif
    assert(count == 1 && request == J_CHECK);
    state.ready = true;
    muse_notes_tile_tick();
    assert(!strcmp(s_quick.label->text,"Record") && s_quick.play->hidden && s_quick.delete_btn->hidden);
    on_journal(s_quick.main);
    assert(count == 2 && request == J_RECORD);
    state.action = J_RECORD;
    state.position = 65 * J_HZ;
    muse_notes_tile_tick();
    assert(!strcmp(s_quick.timer->text,"01:05") && !strcmp(s_quick.label->text,"Stop"));
    assert(s_quick.fill->width > 0 && s_quick.fill->width < 252);
    on_journal(s_quick.main);
    assert(count == 3 && request == J_STOP);
    state.action = 0;
    state.frames = state.position;
    state.parts = 1;
    state.uncertain = true;
    muse_notes_tile_tick();
    assert(!strcmp(s_quick.label->text,"Retry send"));
    state.uncertain = false;
    muse_notes_tile_tick();
    assert(!strcmp(s_quick.hint->text,"One voice note"));
    state.parts = 2;
    muse_notes_tile_tick();
    assert(!s_quick.play->hidden && !s_quick.delete_btn->hidden);
    on_journal(s_quick.play);
    assert(count == 4 && request == J_PLAY);
    on_journal(s_quick.main);
    assert(count == 4 && !strcmp(s_quick.label->text,"Confirm send"));
    muse_notes_tile_visible(false);
    assert(leaves == 1);
    on_journal(s_quick.main);
    assert(count == 4);
    muse_notes_tile_visible(true);
#if CONFIG_MUSE_BOARD_WAVESHARE_S3_175C || CONFIG_MUSE_BOARD_WAVESHARE_S3_18
    assert(count == 4 && !s_quick.confirm);
    muse_notes_tile_tick();
    assert(count == 4);
    muse_notes_tile_visible(false);
    state.ready = false;
    muse_notes_tile_visible(true);
    muse_notes_tile_visible(false);
    muse_notes_tile_tick();
    assert(count == 4);
    muse_notes_tile_visible(true);
    muse_notes_tile_tick();
    state.ready = true;
#endif
    assert(count == 5 && !s_quick.confirm);
    now = UINT32_MAX - 2000;
    on_journal(s_quick.delete_btn);
    assert(count == 5 && !strcmp(s_quick.delete_text->text,"Delete now?"));
    now += 6000;
    on_journal(s_quick.delete_btn);
    assert(count == 5 && s_quick.confirm == J_DELETE);
    on_journal(s_quick.main);
    assert(count == 5 && s_quick.confirm == J_SEND);
    on_journal(s_quick.main);
    assert(count == 6 && request == J_SEND);
    state.sent = 1;
    state.uncertain = true;
    on_journal(s_quick.main);
    assert(count == 6 && !strcmp(s_quick.label->text,"Retry anyway"));
    now += 5999;
    on_journal(s_quick.main);
    assert(count == 7 && request == J_SEND);
    state.sent = 2;
    state.uncertain = false;
    muse_notes_tile_tick();
    assert(s_quick.main->hidden && !s_quick.play->hidden);
    on_journal(s_quick.delete_btn);
    assert(count == 7);
    on_journal(s_quick.delete_btn);
    assert(count == 8 && request == J_DELETE);
    busy = true;
    on_journal(s_quick.play);
    assert(count == 8 && !strcmp(s_quick.status->text,"Busy. Try again"));
    busy=false;
    s_quick.more=widgets+9;
    s_quick.next=widgets+10;
    state.count=2; state.ordinal=1; state.capacity=J_MAX/2;
    muse_notes_tile_tick();
    assert(!s_quick.more->hidden && !s_quick.next->hidden);
    on_journal(s_quick.delete_btn);
    on_journal(s_quick.next);
    assert(!s_quick.confirm && request==J_NEXT);
    on_journal(s_quick.more);
    assert(request==J_RECORD);
    state.capacity=0;
    muse_notes_tile_tick();
    assert(s_quick.more->hidden && !s_quick.next->hidden);
    return 0;
}
