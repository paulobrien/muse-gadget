"Verify the SDK routing policy with a host compiler and no physical radio."
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import tempfile
import unittest

from ble_monitor import event

ROOT = Path(__file__).resolve().parents[1]
MG = ROOT / "sdk/esp32/components/muse_gadget_ble"
CC = shlex.split(os.environ.get("CC", "cc"))


class BluetoothRoute(unittest.TestCase):
    @unittest.skipUnless(shutil.which(CC[0]), "requires a host C compiler")
    def test_amoled_voice_switch_and_transport(self):
        def function(file, declaration):
            source = (MG / file).read_text()
            start = source.index(declaration + "\n{")
            return source[start:source.index("\n}", start) + 2]

        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "switch.c"
            path.write_text(r'''
#include <stdbool.h>
#include <assert.h>
#include <string.h>
#include <stdatomic.h>
enum { FACE_NONE, FACE_THINKING, FACE_RESPONDING, ESP_OK };
static int s_face, s_nvs, result = ESP_OK;
static bool ready, proof, call, direct, capture, playing, live;
static atomic_bool s_bt_voice;
static int nvs_set_u8(int ns, const char *key, bool val) {
    assert(!strcmp(key, "bt_voice")); return ESP_OK;
}
static int nvs_commit(int ns) { return result; }
static bool mg_ble_ptt_ready(void) { return ready; }
static bool mg_ble_output_ok(void) { return proof; }
static bool muse_voice_in_call(void) { return call; }
static bool wifi_turn_ready(void) { return direct; }
static bool mg_voice_capturing(void) { return capture; }
static bool mg_voice_playing(void) { return playing; }
static bool call_on(void) { return live; }
static bool muse_settings_bt_voice(void) { return atomic_load(&s_bt_voice); }
''' + function('../muse/muse_settings.c', 'bool muse_settings_set_bt_voice(bool on)') + '\n'
                + function('../muse/muse_voice.c', 'bool muse_voice_phone_busy(void)') + '\n'
                + function('../muse/muse_voice.c', 'const char *muse_voice_transport(void)') + r'''
int main(void) {
    ready = proof = true;
    assert(!*muse_voice_transport());
    assert(muse_settings_set_bt_voice(true));
    assert(!strcmp(muse_voice_transport(), "BT"));
    direct = true;
    assert(!strcmp(muse_voice_transport(), "Wi-Fi"));
    for(int i=0;i<5;i++) {
        capture=i==0; playing=i==1; live=i==2;
        s_face=i==3 ? FACE_THINKING : i==4 ? FACE_RESPONDING : FACE_NONE;
        assert(!strcmp(muse_voice_transport(), "BT"));
    }
    s_face=FACE_NONE; direct=false; call=true;
    assert(!strcmp(muse_voice_transport(), "Wi-Fi"));
    call=false; proof=false;
    assert(!*muse_voice_transport());
    proof=true; ready=false;
    assert(!*muse_voice_transport());
    ready=true; result=-1;
    assert(!muse_settings_set_bt_voice(false) && muse_settings_bt_voice());
    result=ESP_OK;
    assert(muse_settings_set_bt_voice(false) && !*muse_voice_transport());
    direct=true;
    assert(!strcmp(muse_voice_transport(), "Wi-Fi"));
}
''')
            exe = path.with_suffix('.exe' if os.name == 'nt' else '')
            subprocess.run([*CC, "-std=c11", "-Wall", "-Werror", str(path), "-o", str(exe)], check=True)
            subprocess.run([str(exe)], check=True)

    @unittest.skipUnless(shutil.which(CC[0]), "requires a host C compiler")
    def test_routes(self):
        with tempfile.TemporaryDirectory() as tmp:
            exe = Path(tmp) / ("route.exe" if os.name == "nt" else "route")
            subprocess.run([*CC, "-std=c11", "-Wall", "-Werror", "-I", str(MG / "include"),
                            str(ROOT / "tests/ble-route.c"), str(MG / "mg_route.c"), "-o", str(exe)],
                           check=True)
            subprocess.run([str(exe)], check=True)

    @unittest.skipUnless(shutil.which(CC[0]), "requires a host C compiler")
    def test_link_fallback_when_network_is_connected_but_muse_is_not(self):
        # Exercise the firmware's own readiness predicate against a ready phone.
        source = (MG.parent / 'muse/muse_chat_link.c').read_text()
        start = source.index('bool muse_hatch_ready(void)\n{')
        ready = source[start:source.index('\n}', start) + 2]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'readiness.c'
            path.write_text('''
#include <assert.h>
#include "mg_route.h"
static bool s_events, linked, online, request;
static bool muse_link_hatch_linked(void) {return linked;}
static bool muse_wifi_connected(void) {return online;}
static bool muse_link_req_ready(void) {return request;}
''' + ready + '''
int main(void) {
    mg_route_inputs_t p={.client_ready=true, .client_connected=true, .ptt_enabled=true};
    for (int flags=0; flags<16; ++flags) {
        s_events=flags&1; linked=flags&2; online=flags&4; request=flags&8;
        p.wifi_ready=muse_hatch_ready();
        assert(mg_route_decide(MG_POLICY_WIFI_FIRST,&p)==(flags==15 ? MG_ROUTE_WIFI : MG_ROUTE_BLE));
    }
}
''')
            exe = path.with_suffix('.exe' if os.name == 'nt' else '')
            subprocess.run([*CC, "-std=c11", "-Wall", "-Werror", "-I", str(MG / "include"),
                            str(path), str(MG / 'mg_route.c'), '-o', str(exe)], check=True)
            subprocess.run([str(exe)], check=True)

    @unittest.skipUnless(shutil.which(CC[0]), "requires a host C compiler")
    def test_legacy_hybrid_requires_connected_voice_session(self):
        # The hybrid builds use the voice session, not the text-only Link implementation.
        session = (MG.parent / 'muse/muse_chat_session.cpp').read_text()
        start = session.index('bool muse_hatch_ready(void)\n{')
        ready = session[start:session.index('\n}', start) + 2]
        voice = (MG.parent / 'muse/muse_voice.c').read_text()
        self.assertIn('mg_voice_route(wifi_turn_ready())', voice)
        start = voice.index('static bool wifi_turn_ready(void)')
        route_ready = voice[start:voice.index('\n}', start) + 2]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'session.c'
            path.write_text('''
#include <assert.h>
#include "mg_route.h"
#define CONFIG_MUSE_GADGET_BLE_ROUTE_WIFI_FIRST 1
#define CONFIG_MUSE_HATCH 1
#define CONFIG_MUSE_REALTIME_VOICE 1
#define MUSE_HATCH_REACHABLE 1
typedef struct { int state; } muse_hatch_status_t;
static bool calls;
static bool muse_voice_call_ready(void) {return calls;}
static bool s_cmds, configured, online, reachable;
static bool muse_hatch_configured(void) {return configured;}
static bool muse_wifi_connected(void) {return online;}
static void muse_hatch_status(muse_hatch_status_t *s) {s->state=reachable;}
''' + ready + '\n' + route_ready + '''
int main(void) {
    mg_route_inputs_t p={.client_ready=true, .client_connected=true, .ptt_enabled=true};
    for (int flags=0; flags<32; ++flags) {
        s_cmds=flags&1; configured=flags&2; online=flags&4; reachable=flags&8; calls=flags&16;
        p.wifi_ready=wifi_turn_ready();
        assert(mg_route_decide(MG_POLICY_WIFI_FIRST,&p)==(flags==31 ? MG_ROUTE_WIFI : MG_ROUTE_BLE));
    }
}
''')
            exe = path.with_suffix('.exe' if os.name == 'nt' else '')
            subprocess.run([*CC, "-std=c11", "-Wall", "-Werror", "-I", str(MG / "include"),
                            str(path), str(MG / 'mg_route.c'), '-o', str(exe)], check=True)
            subprocess.run([str(exe)], check=True)

    @unittest.skipUnless(shutil.which(CC[0]), "requires a host C compiler")
    def test_amoled_wifi_first_after_idle_and_during_failure_recovery(self):
        def function(file, name):
            source = (MG.parent / "muse" / file).read_text(encoding="utf8")
            start = source.index(name + "\n{")
            return source[start:source.index("\n}", start) + 2] + "\n"

        session = "muse_chat_session.cpp"
        code = r'''
#include <assert.h>
#include <stdint.h>
#include <string.h>
#include "mg_route.h"
#define CONFIG_MUSE_GADGET_BLE_ROUTE_WIFI_FIRST 1
#define CONFIG_MUSE_AMOLED_BT_VOICE 1
#define CONFIG_MUSE_HATCH 1
#define CONFIG_MUSE_REALTIME_VOICE 1
#define portENTER_CRITICAL(x)
#define portEXIT_CRITICAL(x)
#define strlcpy(dst,src,n) ((void)0)
#define ESP_LOGW(...)
typedef enum { MUSE_HATCH_UNTESTED, MUSE_HATCH_TESTING, MUSE_HATCH_REACHABLE,
               MUSE_HATCH_UNREACHABLE } muse_hatch_state_t;
static muse_hatch_state_t s_result;
static bool s_direct_failed, s_connected, online=true, s_cmds=true, configured=true;
static bool phone=true, fail;
static bool muse_wifi_connected(void) { return online; }
static bool muse_hatch_configured(void) { return configured; }
static bool muse_voice_call_ready(void) { return true; }
static bool muse_voice_in_call(void) { return false; }
static bool muse_voice_phone_busy(void) { return false; }
static bool mg_ble_ptt_ready(void) { return phone; }
static bool mg_ble_output_ok(void) { return phone; }
static bool muse_settings_bt_voice(void) { return true; }
enum { FACE_RESPONDING=1, kNoNet=0, s_vm_direct=0, P_IDLE=0 };
static int s_face;
static struct { int phase; } s_turn;
static struct { char vm_id[2]; } s_vm;
static int64_t s_auto_next_us, s_auto_backoff_us=5000000;
static int64_t now_us(void) { return 600000001; }
static bool connection_answers(void) { return true; }
static void disconnect(const char *why) { s_connected=false; }
static void turn_fail(const char *why) { assert(0); }
typedef enum { NOISE_DEVICE_KEY_AUTH_OK, NOISE_DEVICE_KEY_AUTH_CLOSED,
               NOISE_DEVICE_KEY_AUTH_REJECTED } noise_device_key_auth_result_t;
static noise_device_key_auth_result_t s_device_close;
static const char *device_auth_error(int code) { return "failed"; }
static void forget_vm(void) {}
static void muse_hatch_report_vm(const char *vm) {}
static bool resolve_vm(char *err, size_t n) { return true; }
static bool connect_once(char *err, size_t n, int *status) {
    *status=fail ? 503 : 101;
    return s_connected=!fail;
}
'''
        code += function("muse_chat.c", "bool muse_hatch_direct_failed(void)")
        code += function("muse_chat.c", "void muse_hatch_report(muse_hatch_state_t state, const char *detail)")
        code += function(session, "bool muse_hatch_ready(void)")
        code += function(session, "static bool ensure_connected(void)")
        code += function(session, "static void drop_connection(const char *why)")
        code += function("muse_voice.c", "static bool wifi_turn_ready(void)")
        code += function("muse_voice.c", "const char *muse_voice_transport(void)")
        code += r'''
static void check(bool wifi) {
    mg_route_inputs_t p={.client_ready=true,.client_connected=true,.ptt_enabled=true,
                        .wifi_ready=wifi_turn_ready()};
    assert(mg_route_decide(MG_POLICY_WIFI_FIRST,&p)==(wifi ? MG_ROUTE_WIFI : MG_ROUTE_BLE));
    assert(!strcmp(muse_voice_transport(),wifi ? "Wi-Fi" : "BT"));
}
int main(void) {
    check(true);
    muse_hatch_report(MUSE_HATCH_TESTING,"");
    check(true);
    assert(ensure_connected());
    check(true);
    disconnect("idle");
    muse_hatch_report(MUSE_HATCH_UNTESTED,"");
    s_auto_next_us=INT64_MAX;
    check(true);
    assert(!s_connected && s_auto_next_us==INT64_MAX);
    phone=false;
    assert(!strcmp(muse_voice_transport(),"Wi-Fi"));
    phone=true;
    fail=true;
    assert(!ensure_connected());
    assert(s_auto_next_us==now_us()+s_auto_backoff_us);
    check(false);
    muse_hatch_report(MUSE_HATCH_TESTING,"");
    check(false);
    fail=false;
    assert(ensure_connected());
    check(true);
    drop_connection("receive failed");
    check(false);
    assert(ensure_connected());
    check(true);
    online=false;
    drop_connection("Wi-Fi down");
    check(false);
    online=true;
    check(true);
    configured=false;
    check(false);
}
'''
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "amoled.c"
            path.write_text(code)
            exe = path.with_suffix(".exe" if os.name == "nt" else "")
            subprocess.run([*CC, "-std=c11", "-Wall", "-Werror", "-I", str(MG / "include"),
                            str(path), str(MG / "mg_route.c"), "-o", str(exe)], check=True)
            subprocess.run([str(exe)], check=True)

    def test_hybrid_defaults_do_not_claim_saved_notes(self):
        overlay = (ROOT / "sdkconfig.hybrid").read_text().splitlines()
        self.assertIn("CONFIG_MUSE_GADGET_BLE_AUDIO=y", overlay)
        self.assertIn("CONFIG_MUSE_REALTIME_VOICE=y", overlay)
        self.assertIn("CONFIG_MUSE_GADGET_BLE_ROUTE_WIFI_FIRST=y", overlay)
        self.assertIn("# CONFIG_MUSE_GADGET_BLE_QUEUE is not set", overlay)
        self.assertIn("CONFIG_MUSE_GADGET_KEEP_WIFI_OWNER=y", overlay)
        for flag in ("GADGET_BLE_QUEUE", "GADGET_BLE_STANDALONE", "GADGET_AUTOMATION",
                     "LONG_NOTES", "COMMUNITY_OTA"):
            self.assertNotIn("CONFIG_MUSE_" + flag + "=y", overlay)

    def test_passive_monitor(self):
        self.assertEqual(event(b"mg.voice: direct Wi-Fi hold, no phone gesture"),
                         "Direct Wi-Fi hold, no phone gesture")
        self.assertEqual(event(b"mg.voice: direct end=stop ms=2110 frames=0 dropped=0"),
                         "Wi-Fi end stop, 2110 ms, 0 frames, 0 dropped")
        self.assertIsNone(event(b"mg.voice: direct end=private ms=12 frames=1 dropped=0"))
        self.assertEqual(event(b"mg.voice: wifi reply: peak=16989 muted_chunks=0 write_errors=2"),
                         "Wi-Fi reply peak 16989, 0 muted chunks, 2 write errors")
        self.assertIsNone(event(b"mg.voice: wifi reply: peak=private muted_chunks=0 write_errors=2"))
        self.assertEqual(event(b"\x1b[0;32mI (200) mg.voice: press goes to ble\x1b[0m\r\n"), "Talk route ble")
        self.assertEqual(event(b"I (56) mg.call: asked -> connecting"), "Live call connecting")
        self.assertEqual(event(b"mg.play: av play end: t=4023 span=33 underruns=2 new=0"),
                         "Playback ended at 4023 ms, 2 underruns")
        self.assertEqual(event(b"I (52) mg.play: buffer reply held=120 wait=80 gaps=10 early=1"),
                         "Bluetooth reply, held 120 ms, waited 80 ms, gaps 10 ms, 1 early underruns")
        self.assertIsNone(event(b"mg.play: buffer private held=120 wait=80 gaps=10 early=1"))
        self.assertEqual(event(b"mg.voice: capture over: 2.0 s, 8000 bytes, 0 still held for the link"),
                         "Captured 2.0 s, 8000 bytes, 0 pending")
        self.assertIn("discarded", event(b"mg.voice: held live turn: not proven and ready in time and no clip queue: discarded"))
        self.assertIsNone(event(b"mg.voice: press goes to ble_extra"))
        self.assertIsNone(event(b"unknown: mg.call: none -> live"))
        self.assertIsNone(event(b"mg.ble: status: private data"))
        self.assertEqual(event(b"mg.voice: press goes to wifi private data"), "Talk route wifi")
