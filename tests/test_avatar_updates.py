"""Exercise the firmware's worker and UI with a fake owner and flash store."""
from pathlib import Path
import subprocess
import tempfile
import unittest


class AvatarUpdates(unittest.TestCase):
    def test_clip_memory_pressure(self):
        source = (Path(__file__).resolve().parents[1] / "sdk/esp32/main/avatar_cloud.c").read_text()
        code = r"""
#include <assert.h>
#include <stdbool.h>
#include <stdlib.h>
#define PARTS 2
#define MALLOC_CAP_SPIRAM 1
typedef int avatar_response_t;
static int held, available, released;
static bool cancel, timeout;
static int heap_caps_get_free_size(int flags) { (void)flags; return available; }
static bool muse_avatar_motion_yield(bool hold) {
    if (hold) { assert(!held++); available+=128*1024; return !timeout; }
    assert(held--==1); return true;
}
static bool stop(int ignored) { (void)ignored;return cancel; }
static void avatar_request_release(int *part) { if(part)released++; }
#define heap_caps_free free
"""
        code += source[source.index("typedef struct {\n    avatar_response_t *part"):source.index("static unsigned available(")]
        code += r"""
int main(void) {
    for (int i=0;i<6;i++) {
        clip_t *clip=calloc(1,sizeof(*clip));
        clip->part[0]=&held;
        clip->preserve_idle=i==5;
        available=(i==0?800:i==4?500:700)*1024;
        cancel=i==2;timeout=i==3;
        assert(clip_room(clip)==(i<=1));
        assert(held==(i!=0 && i!=5));
        if(i) { available=0;assert(!clip_room(clip)); }
        release_clip(clip);
        assert(!held && released==i+1);
    }
}
"""
        with tempfile.TemporaryDirectory() as temp:
            test = Path(temp) / "clip.c"
            test.write_text(code)
            exe = Path(temp) / "clip"
            subprocess.run(["cc", "-std=c11", "-Wall", "-Wextra", "-Werror", test, "-o", exe], check=True)
            subprocess.run([exe], check=True, timeout=10)

    def test_install_releases_hold(self):
        source = (Path(__file__).resolve().parents[1] / "sdk/esp32/main/avatar_cloud.c").read_text()
        code = r"""
#include <assert.h>
#include <stdbool.h>
#include <string.h>
static int held, installs;
static bool cancel, timeout, writing, success;
static const char *state;
static bool muse_avatar_motion_yield(bool hold) {
    if (hold) { assert(!held++);return !timeout; }
    assert(held--==1);return true;
}
static bool stop(int ignored) { (void)ignored;return cancel; }
static bool install(int c,int len,int mask) {
    assert(held==1 && writing && c==1 && len==17 && mask==31);
    installs++;
    return success;
}
static int response(bool clip,int status) {
    int c=1,len=17,expected=31,result=0;
"""
        code += source[source.index("    if(!clip && status==200)"):source.index("\ndone:\n    esp_http_client_cleanup")]
        code += r"""
    assert(!held && !writing);
    return result;
}
int main(void) {
    timeout=true; assert(!response(false,200));
    timeout=false;cancel=true; assert(!response(false,200));
    cancel=false; assert(!response(true,200) && !response(false,404));
    assert(!installs && !response(false,200) && installs==1);
    success=true; assert(response(false,200)==200 && installs==2 && !strcmp(state,"install"));
}
"""
        with tempfile.TemporaryDirectory() as temp:
            test = Path(temp) / "install.c"
            test.write_text(code)
            exe = Path(temp) / "install"
            subprocess.run(["cc", "-std=c11", "-Wall", "-Wextra", "-Werror", test, "-o", exe], check=True)
            subprocess.run([exe], check=True, timeout=10)

    def test_service_switch(self):
        source = (Path(__file__).resolve().parents[1] / "sdk/esp32/main/avatar_cloud.c").read_text()
        code = source[source.index("#define STORE"):source.index("static void hex(")]
        code += r"""
#define muse_state_nudge() ((void)0)
#define muse_state_poke() ((void)0)
#define muse_avatar_refresh() ((void)0)
enum { MUSE_AVATAR_BUILTIN, MUSE_AVATAR_PERSONAL, MUSE_AVATAR_STILL };
static int avatar_mode=MUSE_AVATAR_STILL;
#define muse_avatar_mode() avatar_mode
#define muse_avatar_select(x) (avatar_mode=(x))
typedef int muse_mode_t;
enum { MUSE_MODE_LISTENING=1, MUSE_MODE_SPEAKING, MUSE_MODE_THINKING };
#define muse_state_mode(x) 0
#define noise_ctrl_is_connected() true
#define muse_voice_in_call() false
static char record[CONFIG_BYTES], vm='a';
static bool fail;
static bool service_owner(char *out) { memset(out,vm,64); out[64]=0; return true; }
static bool config_get_str(const char *k,char *out,size_t n) {
    assert(!strcmp(k,STORE) && n==sizeof(record)); strcpy(out,record); return record[0]!=0;
}
static bool config_set_str(const char *k,const char *value) {
    assert(!strcmp(k,STORE));
    if(fail)return false;
    strcpy(record,value); return true;
}
static bool config_erase_key(const char *k) { assert(!strcmp(k,STORE)); record[0]=0; return true; }
static bool avatar_sync_motion_keys(uint8_t *a,uint8_t *b) {
    memcpy(a,source,32); memcpy(b,owner,32); return true;
}
"""
        code += source[source.index("static bool valid("):source.index("static void *alloc(")]
        code += r"""
int main(void) {
    avatar_cloud_settings(true);
    assert(!strcmp(muse_avatar_auto_updates(),"USB setup"));
    muse_avatar_toggle_updates(); assert(updates==UNSET);
    char cmd[256], original[CONFIG_BYTES];
    snprintf(cmd,sizeof(cmd),"avatar.cloud.set=muse-avatar-sync.example.workers.dev %064d",0);
    avatar_cloud_console(cmd);
    strcpy(original,record);
    generation=changes;
    assert(!stop(0) && !strcmp(muse_avatar_auto_updates(),"On"));
    assert(avatar_mode==MUSE_AVATAR_PERSONAL);
    avatar_mode=MUSE_AVATAR_STILL;
    assert(stop(0) && !strcmp(original,record));
    avatar_mode=MUSE_AVATAR_BUILTIN;
    assert(stop(0) && !strcmp(original,record));
    avatar_mode=MUSE_AVATAR_PERSONAL;
    assert(!stop(0));
    muse_avatar_toggle_updates(); assert(stop(0) && !strcmp(original,record));
    avatar_cloud_settings(false); assert(updates==PAUSED && record[64]==':');
    updates=UNKNOWN; avatar_cloud_settings(true);
    assert(!strcmp(muse_avatar_auto_updates(),"Off") && stop(0));
    muse_avatar_toggle_updates(); avatar_cloud_settings(false);
    assert(!stop(0) && !strcmp(record,original));
    fail=true; muse_avatar_toggle_updates(); avatar_cloud_settings(false);
    assert(updates==SAVE_FAILED && stop(0) && !strcmp(record,original));
    fail=false; muse_avatar_toggle_updates(); avatar_cloud_settings(false);
    assert(updates==ENABLED);
    vm='b'; avatar_cloud_settings(true); assert(updates==UNSET && stop(0));
    vm='a'; avatar_cloud_settings(true); assert(updates==ENABLED);
    muse_avatar_toggle_updates(); avatar_cloud_console("avatar.cloud.off");
    avatar_cloud_settings(false); assert(!record[0] && updates==UNSET);
}
"""
        with tempfile.TemporaryDirectory() as temp:
            test = Path(temp) / "updates.c"
            test.write_text("".join(f"#include <{h}.h>\n" for h in
                                    ("assert", "stdbool", "stdint", "stdatomic", "stdio", "string")) + code)
            exe = Path(temp) / "updates"
            subprocess.run(["cc", "-std=c11", "-Wall", "-Wextra", "-Werror", "-O2",
                            test, "-o", exe], check=True)
            subprocess.run([exe], check=True, timeout=10)
