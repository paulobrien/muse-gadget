// SPDX-License-Identifier: Apache-2.0
/* Run the actual orientation code on a face tile offset by a swipe to Settings. */
#include <assert.h>
#include <stddef.h>
#include <stdlib.h>
#include <string.h>
#include "muse_face_controls.h"
#include "muse_rotation.h"

#define CONFIG_MUSE_ENHANCED_UI 1
#if CONFIG_MUSE_BOARD_WAVESHARE_S3_18
#include "muse_glass.h"
#define MUSE_GLASS 1
#define KEY_POS(v) (v)
#define EDGE_INSET 14
#elif CONFIG_MUSE_BOARD_WAVESHARE_S3_175C
#include "muse_glass.h"
#define MUSE_GLASS 1
#define KEY_POS(v) ((v)*10/11)
#define EDGE_INSET (GLASS_INSET+GLASS_ROUND_DEPTH)
#else
#define KEY_POS(v) (v)
#define EDGE_INSET 14
#endif
#define CONFIG_MUSE_GADGET_BLE_AUDIO 1
#define CONFIG_MUSE_GADGET_BLE_LIVE_CALL 1
#define MUSE_PHONE_PORTAL 1
enum { LV_ALIGN_CENTER, LV_ALIGN_LEFT_MID, LV_ALIGN_RIGHT_MID };
enum { ANSWER_READ, ANSWER_HEARD };
typedef struct { int x1, y1, x2, y2; } lv_area_t;
typedef struct { int align, x, y; } muse_button_hint_t;
typedef struct { int x, y, w, h; } lv_obj_t;
typedef struct { int w, h, top; lv_obj_t *hides[4]; } answer_layout_t;
static struct { bool round; muse_button_hint_t talk_hint, aux_hint; } board, *muse_board = &board;
static answer_layout_t s_answers[2];
static lv_obj_t tile, mic, aux, speaker, badge, charge, caption, card;
static lv_obj_t *s_mic_icon = &mic, *s_aux_icon = &aux, *s_speaker = &speaker;
static lv_obj_t *s_charge_icon = &charge, *s_caption_lbl = &caption, *s_pair = &card;
static int s_w, s_h, s_ring_in, s_read_art, s_read_top, s_spk_x, s_spk_y, s_name_space;
static int s_read_size, s_page_for, s_answer = -1, edge;
static unsigned turn;
static bool s_dark, s_small, s_home, s_indev, s_volume_swiping, s_touch_talk_down;
static bool asleep, voice, busy, confirm, keypad, update, live, portal, hidden = true;
#define muse_state_asleep() asleep
#define muse_voice_in_call() voice
#define muse_state_mode(arg) busy
#define MUSE_MODE_IDLE 0
#define lv_indev_get_state(arg) s_indev
#define LV_INDEV_STATE_PRESSED 1
#define muse_link_state() confirm
#define MUSE_LINK_CONFIRM 1
#define lv_obj_has_flag(obj,flag) hidden
#define muse_passcode_ui_covering() keypad
#define muse_local_press_prompting() update
#define muse_call_active() live
#define muse_portal_active() portal
#define muse_motion_edge() edge
#define muse_settings_upright() MUSE_DEFAULT_UPRIGHT
#define muse_settings_rotation() MUSE_ROTATE_AUTO
#define muse_display_turn() turn
#define muse_display_set_turn(q) (turn = (q))
#define lv_obj_update_layout(o) ((void)0)
#define lv_obj_invalidate(o) ((void)0)
#define lv_obj_set_width(o,width) ((o)->w = (width))
#define layout_read(size) assert((size) == 0)
static lv_obj_t *lv_obj_get_parent(lv_obj_t *o) { return o == &charge ? &badge : &tile; }
static void lv_area_move(lv_area_t *a, int x, int y)
{
    a->x1 += x; a->x2 += x; a->y1 += y; a->y2 += y;
}
static void lv_obj_get_coords(lv_obj_t *o, lv_area_t *a)
{
    *a = (lv_area_t){o->x, o->y, o->x+o->w-1, o->y+o->h-1};
    if (o != &tile) lv_area_move(a, tile.x+s_w/2-o->w/2, tile.y+s_h/2-o->h/2);
}
static void lv_obj_align(lv_obj_t *o, int align, int x, int y)
{
    o->x = x + (align == LV_ALIGN_CENTER ? 0 :
                (s_w-o->w)/2 * (align == LV_ALIGN_LEFT_MID ? -1 : 1));
    o->y = y;
}
#if CONFIG_MUSE_BOARD_WAVESHARE_S3_175C
#define COMPACT_BADGES 0
#else
#define COMPACT_BADGES 1
#endif
#include "turned_face.h"

static void check_face(bool round, bool swapped)
{
    board.round = round;
    s_w = round ? 466 : 368;
    s_h = round ? 466 : 448;
    const int diameter = round ? 8 : 6;
    const int dots_top = dot_centre(diameter) - diameter / 2;
#if CONFIG_MUSE_BOARD_WAVESHARE_S3_18
    assert(s_h - dots_top - diameter >= GLASS_RECT_SAFE);
    assert(dots_top - (s_h - GLASS_RECT_FOOT) >= 6);
#elif MUSE_GLASS
    assert(s_h - dots_top - diameter >= GLASS_INSET + GLASS_ROUND_DEPTH + 8);
#else
    assert(dots_top == -diameter / 2);  /* legacy code keeps the supplied centre */
#endif
    board.talk_hint = round ? (muse_button_hint_t){LV_ALIGN_CENTER,153,swapped ? 129 : -129}
                            : (muse_button_hint_t){LV_ALIGN_RIGHT_MID,-14,-122};
    board.aux_hint = round ? (muse_button_hint_t){LV_ALIGN_CENTER,153,swapped ? -129 : 129}
                           : (muse_button_hint_t){LV_ALIGN_RIGHT_MID,-14,122};
    mic.w = mic.h = 26;
    aux.w = 28; aux.h = 32;
    tile.x = -s_w;
    caption.y = 161; caption.h = 36;
#if MUSE_GLASS
    caption.h = 34;
    caption.y = (round ? 159 : s_h/2 - GLASS_RECT_FOOT) - caption.h/2;
#endif
    s_answers[ANSWER_HEARD] = (answer_layout_t){308,60,110,{0}};
    s_read_art = -90;
    s_ring_in = s_w/2-(round ? EDGE_INSET : 21);
    int r = (SPEAKER_PX + SPEAKER_GROW_PX) / 2;
    int reach = SPEAKER_PX / 2 + SPEAKER_TOUCH_PX + RIM_CLEAR;
    muse_control_pos_t pos = face_speaker_position(s_ring_in,r);
    s_spk_x = pos.x; s_spk_y = pos.y;
    turn = MUSE_PANEL_UPRIGHT;
    orient_controls();
    if (round && MUSE_PANEL_UPRIGHT && !swapped) {
        assert(mic.x == KEY_POS(-129) && mic.y == KEY_POS(-153));
        assert(aux.x == KEY_POS(129) && aux.y == KEY_POS(-153));
    }
    const int step = round ? 1 : 2;
    for (int i = step; i <= 4; i += step) {
        edge = (i + MUSE_DEFAULT_UPRIGHT + MUSE_PANEL_UPRIGHT) % 4;
        s_page_for = ANSWER_READ;
        int before = s_read_top;
        orient_screen();
        assert(muse_case_turn(turn) == (unsigned)i % 4);
        assert(muse_target_turn(-1,MUSE_DEFAULT_UPRIGHT,i%4,round) == (int)turn);
        assert(badge.x == -speaker.x && badge.y == speaker.y && speaker.x < -48);
        if (round) {
            assert(hypot(speaker.x,speaker.y) + r <= s_ring_in);
            assert(s_h/2 + speaker.y - r >= 66);
        } else {
            int cx = s_w/2 + speaker.x, cy = s_h/2 + speaker.y;
#if CONFIG_MUSE_BOARD_WAVESHARE_S3_18
            assert(cx-r >= GLASS_RECT_SAFE && cy-r >= GLASS_RECT_SAFE);
            assert(cx >= 56 && cy >= 56 && s_name_space >= 158);
#else
            assert(hypot(cx-56,cy-56) + r <= 56 - 8);
            assert(s_name_space >= 172);
#endif
        }
        assert(s_read_top >= speaker.y + r + 8 && s_read_top >= s_read_art + 8);
        if (before != s_read_top) assert(s_page_for == -1);
        lv_obj_t *hints[] = { &mic, &aux };
        for (int j = 0; j < 2; j++) {
            lv_obj_t *hint = hints[j];
            muse_xy_t native = muse_inverse_vector(hint->x, hint->y, (4-turn)%4);
#if CONFIG_MUSE_BOARD_WAVESHARE_S3_18
            assert(native.x == s_w/2-GLASS_RECT_SAFE-hint->w/2);
            assert(native.y == (j ? GLASS_RECT_KEY_Y : -GLASS_RECT_KEY_Y));
            assert(s_h/2-abs(native.y)-hint->h/2 >= GLASS_RECT_SAFE);
#else
            assert(native.x == (round ? KEY_POS(153) : s_w/2-14-hint->w/2));
            int native_y = j ? board.aux_hint.y : board.talk_hint.y;
            assert(native.y == (round ? KEY_POS(native_y) : native_y));
#endif
            if (round && EDGE_INSET > 14)
                assert(hypot(abs(hint->x)+hint->w/2,abs(hint->y)+hint->h/2) <= s_ring_in-3);
            int dx = abs(hint->x) - abs(speaker.x), dy = hint->y - speaker.y;
            assert(abs(dx) >= reach+hint->w/2 || abs(dy) >= reach+hint->h/2);
            lv_obj_t **hides = s_answers[ANSWER_HEARD].hides;
            bool overlap = hint->y + (hint->h+1)/2 > 110 && abs(hint->x)-hint->w/2 < 154;
            assert((hides[0] == hint || hides[1] == hint) == overlap);
        }
        if (round && EDGE_INSET > 14) {
            assert(hypot(caption.w/2,caption.y+caption.h/2) < s_ring_in-2);
            assert(caption.w >= 192 && caption.w <= CAPTION_W);
            for (int j = 0; j < 2; j++) {
                lv_area_t rect = tile_coords(&caption), icon = tile_coords(hints[j]);
                if (icon.y1 <= rect.y2 && icon.y2 >= rect.y1)
                    assert(!areas_near(&rect,&icon,RIM_CLEAR));
            }
        } else if (round && turn == 3) assert(caption.w <= 224 && caption.w > 0);
        else assert(caption.w == CAPTION_W);
    }
}

int main(void)
{
    if (!MUSE_PANEL_UPRIGHT) check_face(false,false);
    else {
        assert(MUSE_PANEL_UPRIGHT == 1 && MUSE_DEFAULT_UPRIGHT == 1);
        assert(muse_case_turn(2) == 1); /* one quarter turn from upright */
        assert(muse_target_turn(2,1,4,true) == 1);
        assert(muse_target_turn(1,1,4,true) == 0);
        assert(muse_target_turn(0,1,4,true) == 3);
        assert(muse_target_turn(3,1,4,true) == 2);
    }
#if !CONFIG_MUSE_BOARD_WAVESHARE_S3_18
    check_face(true,false);
    check_face(true,true);
#endif
    if (MUSE_PANEL_UPRIGHT) return 0;
    bool *holds[] = { &s_dark,&asleep,&voice,&busy,&s_indev,&s_volume_swiping,&s_touch_talk_down,
                      &confirm,&keypad,&update,&live,&portal };
    edge = 2;
    for (size_t i = 0; i < sizeof(holds)/sizeof(*holds); ++i) {
        *holds[i] = true; orient_screen(); assert(turn == 0); *holds[i] = false;
    }
    hidden = false; orient_screen(); assert(turn == 0); hidden = true;
    s_answer = ANSWER_READ; orient_screen(); assert(turn == 0); s_answer = -1;
    orient_screen(); assert(turn == 2);
}
