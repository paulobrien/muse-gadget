"""Run the question card's release and click handlers with dummy choices."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

MUSE = Path(__file__).resolve().parents[1] / "sdk/esp32/components/muse"


@unittest.skipUnless(shutil.which("gcc"), "requires GCC")
class QuestionBack(unittest.TestCase):
    def test_dismiss_without_answering(self):
        ui = (MUSE / "muse_ui.c").read_text(encoding="utf8")
        picker = (MUSE / "muse_options_ui.c").read_text(encoding="utf8")
        handlers = picker[picker.index("uint32_t muse_options_ui_generation("):
                          picker.index("static void style_button(")]
        lift = ui[ui.index("static void swipe_lift(void)\n{"):]
        with tempfile.TemporaryDirectory() as tmp:
            exe = Path(tmp) / "back"
            test = STUBS + handlers + lift[:lift.index("\n}\n") + 3] + CASES
            subprocess.run(["gcc", "-std=c11", "-I", str(MUSE), "-x", "c", "-", "-o", str(exe)],
                           input=test, text=True, check=True)
            subprocess.run([str(exe)], check=True)


STUBS = r"""
#include <assert.h>
#include "muse_swipe.h"
typedef struct {int x, y;} lv_point_t;
typedef int lv_event_t, lv_event_code_t, lv_indev_t;
enum {LV_EVENT_PRESSED, LV_EVENT_PRESSING, LV_EVENT_CLICKED, MUSE_LINK_CONFIRM};
static int sent, scrolling, s_overlay, pointer;
static bool s_shown = true, s_expanded, s_dragged;
static uint32_t s_seen_generation = 5, s_swipe_question;
static lv_point_t s_press_point, point;
static struct {uint32_t generation;} view = {5}, *s_view = &view;
static muse_swipe_t s_swipe;
static lv_indev_t *s_swipe_indev = &pointer;
#define lv_indev_get_point(i,p) (*(p) = point)
#define lv_indev_get_scroll_obj(i) scrolling
#define lv_event_get_target(e) (&s_overlay)
#define lv_event_get_code(e) (*(e))
#define lv_event_get_indev(e) s_swipe_indev
#define lv_event_get_user_data(e) 0
#define muse_options_request(g,i) (++sent)
#define muse_state_poke() ((void)0)
#define muse_state_nudge() ((void)0)
#define muse_state_set_caption(s) ((void)0)
#define muse_link_state() 0
#define muse_link_confirm_dismiss_touch(a,b) false
#define muse_ui_touch_swiped() s_swipe.swiped
#define visible_question() muse_options_ui_generation()
"""

CASES = r"""
static void drag(int x, int y, uint32_t started, bool closed) {
    s_expanded = true;
    s_dragged = false;
    s_swipe = (muse_swipe_t){0};
    s_swipe_question = started;
    muse_swipe_sample(&s_swipe, true, 0, 0);
    muse_swipe_sample(&s_swipe, true, x, y);
    point = (lv_point_t){x, y};
    swipe_lift();
    assert(s_expanded != closed);
    if (closed) select_option(&(int){LV_EVENT_CLICKED});
    assert(!sent);
}
int main(void) {
    drag(90, -10, 5, true);
    drag(47, 0, 5, false);
    drag(-90, 0, 5, false);
    drag(60, 90, 5, false);
    drag(90, 0, 4, false);
    drag(90, 0, 0, false);
    scrolling = true;
    drag(90, 0, 5, false);
    back_clicked(0);
    assert(!s_expanded && !sent);
    s_expanded = true;
    select_option(&(int){LV_EVENT_PRESSED});
    select_option(&(int){LV_EVENT_CLICKED});
    assert(sent == 1);
}
"""
