"""Exercise the firmware's worker and UI with a fake owner and flash store."""
from pathlib import Path
import subprocess
import tempfile
import unittest


class AvatarUpdates(unittest.TestCase):
    def test_service_switch(self):
        source = (Path(__file__).resolve().parents[1] / "sdk/esp32/main/avatar_cloud.c").read_text()
        code = source[source.index("#define STORE"):source.index("static void hex(")]
        code += r"""
#define muse_state_nudge() ((void)0)
#define muse_state_poke() ((void)0)
#define muse_avatar_refresh() ((void)0)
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
