"""Check real mode selection, motion gating and NVS migration without a device."""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1] / "sdk/esp32"
MUSE = ROOT / "components/muse"


class AvatarModes(unittest.TestCase):
    def test_modes(self):
        sync = (ROOT / "main/avatar_sync.c").read_text()
        ui = (MUSE / "muse_settings_ui.c").read_text()
        code = r"""
#include <stdatomic.h>
#include <assert.h>
#include <string.h>
#include "muse_avatar_render.h"
#define CONFIG_MUSE_AVATAR_ANIMATIONS 1
#define CONFIG_MUSE_ENHANCED_UI 1
#define JOB_REFRESH 1
static atomic_uint s_source, s_jobs, s_generation;
static atomic_bool s_binding_blocked;
static _Atomic(const char *) s_status;
static unsigned kicks;
static void worker_kick(void) { ++kicks; }
typedef void lv_event_t;
#define lv_event_get_user_data(e) (e)
"""
        code += sync[sync.index("muse_avatar_source_t muse_avatar_mode(void)"):
                     sync.index("void muse_avatar_refresh(void)")].replace("#endif", "", 1)
        code += sync[sync.index("bool muse_avatar_personal_allowed(void)"):
                     sync.index("bool avatar_sync_motion_keys(")]
        code += ui[ui.index("static const char *avatar_label("):ui.index("static void on_avatar_updates(")]
        first = ui.index("static void on_avatar_source(")
        code += ui[first:ui.index("#else", first)]
        code += r"""
int main(void) {
    assert(!strcmp(avatar_label(),"Built-in") && !muse_avatar_personal_allowed());
    on_avatar_source((void*)2);
    assert(muse_avatar_source()==MUSE_AVATAR_PERSONAL && !muse_avatar_personal_allowed());
    assert(!strcmp(avatar_label(),"Personal") && kicks==1 && s_jobs==JOB_REFRESH);
    on_avatar_source((void*)2);
    assert(kicks==1);
    on_avatar_source((void*)1);
    assert(!strcmp(avatar_label(),"Enhanced") && muse_avatar_personal_allowed());
    s_binding_blocked=true;
    assert(!muse_avatar_personal_allowed());
    s_binding_blocked=false;
    muse_avatar_select((muse_avatar_source_t)255);
    assert(muse_avatar_mode()==1 && kicks==2);
    on_avatar_source(NULL);
    assert(!muse_avatar_personal_allowed() && muse_avatar_source()==MUSE_AVATAR_BUILTIN);
    assert(!strcmp(avatar_label(),"Built-in") && kicks==3);
}
"""
        with tempfile.TemporaryDirectory() as folder:
            exe = Path(folder) / "modes"
            subprocess.run(["cc", "-std=c11", "-Wall", "-Wextra", "-Werror", "-I", MUSE,
                            "-x", "c", "-", "-o", exe], input=code, text=True, check=True)
            subprocess.run([exe], check=True)

    def test_persisted_modes(self):
        sys.path.insert(0, str(ROOT / "tests"))
        try:
            from test_muse_ptt_ui import FAKE_HEADERS, LINK_GC
        finally:
            sys.path.pop(0)
        with tempfile.TemporaryDirectory() as folder:
            stage = Path(folder)
            for src in [*MUSE.glob("*.h"), MUSE / "muse_settings.c", MUSE / "muse_theme.c",
                        ROOT / "tests/muse_ptt_ui_fakes.h"]:
                shutil.copyfile(src, stage / src.name)
            for name in FAKE_HEADERS:
                path = stage / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text('#include "muse_ptt_ui_fakes.h"\n')
            (stage / "sdkconfig.h").write_text(
                "#define CONFIG_MUSE_UI_THEME 1\n#define CONFIG_MUSE_AVATAR_SYNC 1\n"
                "#define CONFIG_MUSE_ENHANCED_UI 1\n#define CONFIG_MUSE_AVATAR_ANIMATIONS 1\n"
                "#define CONFIG_MUSE_DEFAULT_VOLUME 20\n")
            code = (ROOT / "tests/avatar_theme_settings_harness.c").read_text()
            code = code.replace("source<2", "source<3").replace("    for(unsigned repeat=",
                "    assert(muse_settings_avatar_source()==MUSE_AVATAR_STILL);\n    for(unsigned repeat=")
            exe = stage / "settings"
            subprocess.run(["cc", "-std=gnu11", "-Wall", "-Wextra", "-Werror", "-Wno-unused-parameter",
                            "-Wno-unused-function", "-DESP_ERR_INVALID_ARG=0x102", "-ffunction-sections",
                            "-fdata-sections", *LINK_GC, "-include", ROOT / "tests/host_compat.h", "-I", stage,
                            "-x", "c", "-", "-o", exe], input=code, text=True, check=True)
            subprocess.run([exe], check=True)
