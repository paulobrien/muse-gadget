# SPDX-License-Identifier: Apache-2.0
"""Exercise the actual square allocation paths without an ESP32 or a live call."""
from pathlib import Path
import shutil
import subprocess
import unittest
from tempfile import TemporaryDirectory

MUSE = Path(__file__).resolve().parents[1] / "sdk/esp32/components/muse"


def section(name, start, end="\n}"):
    code = (MUSE / name).read_text(encoding="utf-8")
    first = code.index(start)
    last = code.index(end, first)
    return code[first:last + (2 if end == "\n}" else 0)]


@unittest.skipUnless(shutil.which("g++") and shutil.which("gcc"), "requires GCC")
class SquareMemory(unittest.TestCase):
    def exercise(self, source, cpp=False):
        with TemporaryDirectory() as tmp:
            exe = Path(tmp) / "probe"
            args = ["g++", "-std=c++17", "-x", "c++"] if cpp else ["gcc", "-std=c11", "-x", "c"]
            subprocess.run([*args, "-O2", "-Wall", "-Werror", "-DCONFIG_MUSE_SQUARE_BT_VOICE=1",
                            "-o", exe, "-"], input=source, text=True, check=True)
            subprocess.run([exe], check=True, timeout=10)

    def test_reply_slots(self):
        self.exercise("""
#include <atomic>
#include <cassert>
#include <cstdlib>
#include <cstring>
#define CONFIG_MUSE_LATEST_REPLY 1
enum { MAX_MSGS=8, TEXT_MAX=32768 };
struct msg_t { size_t len; char tail[16]; };
static struct { msg_t msgs[MAX_MSGS]; } s_turn;
static bool fail, unavailable;
#define heap_caps_malloc(n, caps) (fail ? nullptr : malloc(n))
static void muse_review_unavailable() { unavailable=true; }
""" + section("muse_chat_session.cpp", "static size_t whole_chars(", "static constexpr char widget_open") + """
int main() {
    for(int i=0;i<MAX_MSGS;i++) assert(!message_text(i));
    auto &m=s_turn.msgs[5];
    append_visible(m,"hello",5);
    char *p=message_text(5);
    assert(p && !strcmp(p,"hello") && !message_text(0));
    fail=true;
    append_visible(s_turn.msgs[2],"failed",6);
    assert(unavailable && !message_text(2) && !strcmp(s_turn.msgs[2].tail,"failed"));
    m={};
    append_visible(m,"next",4);
    assert(message_text(5)==p && !strcmp(p,"next"));
    char text[TEXT_MAX]; memset(text,'x',sizeof text);
    append_visible(m,text,sizeof text);
    assert(strlen(p)==TEXT_MAX-1);
    free(p);
}
""", cpp=True)

    def test_reply_ring_partial_allocation_and_reuse(self):
        name = "muse_voice_call.cpp"
        functions = [section(name, "struct ring_t {", "/* A press during")]
        for fn in ("void ring_clear", "void defer_clear", "void release_reply_rings", "bool reserve_reply_rings"):
            functions.append(section(name, "static " + fn + "("))
        self.exercise("""
#include <cstdlib>
#include <cstdint>
#include <cassert>
enum { DEFER_SAMPLES=80000 };
static int calls, fail, allocated;
static void *big_alloc(size_t n) {
    assert(n==160000);
    if (++calls==fail) return nullptr;
    ++allocated;
    return malloc(n);
}
static void dispose(void *p) { if(p) --allocated; free(p); }
#define free(p) dispose(p)
""" + "\n".join(functions) + """
int main() {
    for (fail=1;fail<=2;fail++) {
        calls=0;
        assert(!reserve_reply_rings() && !allocated);
        assert(!s_wait.buf && !s_defer.buf);
    }
    fail=calls=0;
    assert(reserve_reply_rings() && allocated==2);
    s_wait.len=10;
    assert(reserve_reply_rings() && calls==2 && s_wait.len==10);
    release_reply_rings();
    release_reply_rings();
    assert(!allocated && !s_wait.len && !s_wait.buf && !s_defer.buf);
}
""", cpp=True)

    def test_wake_snapshot(self):
        name = "muse_voice.c"
        self.exercise("""
#include <assert.h>
#include <stdint.h>
#include <stddef.h>
#include <string.h>
enum { SEED_FRAMES=16000, MUSE_AUDIO_CHUNK=320 };
static int16_t buffer[SEED_FRAMES], *s_seed=buffer;
static size_t s_seed_frames;
""" + section(name, "int16_t *muse_voice_seed_storage(") + "\n" +
            section(name, "void muse_voice_seed_preroll(") + """
int main(void) {
    assert(!muse_voice_seed_storage(SEED_FRAMES+1));
    int16_t *dst=muse_voice_seed_storage(SEED_FRAMES);
    assert(dst==buffer);
    dst[15999]=13;
    muse_voice_seed_preroll(dst,16000);
    assert(s_seed_frames==16000 && s_seed[15999]==13);
    int16_t samples[321]={42};
    muse_voice_seed_preroll(samples,321);
    assert(s_seed_frames==320 && s_seed[0]==42);
    muse_voice_seed_preroll(NULL,0);
    assert(!s_seed_frames);
}
""")

    def test_frame_reader_lifetime(self):
        name = "muse_avatar_motion.c"
        self.exercise("""
#include <stdint.h>
#include <stdbool.h>
#include <stdlib.h>
#include <assert.h>
#define portENTER_CRITICAL(g)
#define portEXIT_CRITICAL(g)
#define heap_caps_calloc(n,s,c) calloc(n,s)
#define heap_caps_malloc(n,c) malloc(n)
#define heap_caps_free free
typedef struct image {
    struct { const uint16_t *pixels; int width,height; } data;
    unsigned revision;
    void (*release)(const struct image *);
} muse_avatar_image_t;
typedef struct { uint8_t *y,*u,*v; int w,h,y_stride,c_stride; } muse_pic_t;
typedef struct { muse_avatar_image_t view; unsigned refs; int clip; unsigned epoch; } frame_t;
static frame_t *s_spare;
static unsigned s_epoch=1,s_revision;
static bool s_recycle;
static uint16_t rgb(int y,int u,int v) { return y; }
""" + section(name, "static void release_frame(") + "\n" + section(name, "static frame_t *make_frame(") + """
int main(void) {
    uint8_t y[16]={1},c[4]={0};
    muse_pic_t pic={y,c,c,4,4,4,2};
    frame_t *a=make_frame(&pic,4,4,0,1,NULL);
    ++a->refs;
    release_frame(&a->view);
    assert(!s_spare);
    y[0]=2;
    frame_t *b=make_frame(&pic,4,4,0,1,NULL);
    assert(b!=a && a->view.data.pixels[0]==1);
    release_frame(&a->view);
    assert(s_spare==a);
    y[0]=3;
    frame_t *next=make_frame(&pic,4,4,0,1,NULL);
    assert(next==a && next->view.data.pixels[0]==3 && next->view.revision==3);
    ++s_epoch;
    release_frame(&b->view);
    assert(!s_spare);
    s_recycle=false;
    release_frame(&next->view);
}
""")
