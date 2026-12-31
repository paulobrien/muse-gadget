"""Use synthetic PCM to check the flasher and firmware agree on profile bytes."""
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
MUSE = ROOT / "sdk/esp32/components/muse"

class Personal(unittest.TestCase):
    def test_wake_profile_and_custom_message(self):
        data = subprocess.check_output(["node","--input-type=module","-e", """
import { makePhrase } from './flasher/personal.js'
const take = Float32Array.from({length:16000}, (_,i) => .3*Math.sin(.07*i+.000001*i*i))
process.stdout.write(makePhrase([take,take,take,take]))
"""], cwd=ROOT)
        with tempfile.TemporaryDirectory() as temp:
            exe = Path(temp)/"test"
            subprocess.run(["cc","-Wall","-Werror","-I",MUSE,"-xc","-","-lm","-o",exe],check=True,input=r"""
#include "muse_phrase.h"
#include "muse_journal_wire.h"
#include <assert.h>
int main(void) {
    uint8_t data[PH_BYTES];
    ph_matcher m;
    size_t n=fread(data,1,sizeof(data),stdin);
    assert(ph_import(&m,data,n));
    assert(!ph_import(&m,data,n-1));
    int16_t pcm[320];
    float best=1000;
    for (int i=0;i<16000;i+=320) {
        for (int j=0;j<320;++j) {
            double t=i+j;
            pcm[j]=lrint(32767*.3*sin(.07*t+.000001*t*t));
        }
        float score=ph_step(&m,ph_extract(&m,pcm),-1);
        if (score<best) best=score;
    }
    assert(best<m.cutoff);
    data[1]=255;
    assert(!ph_import(&m,data,n));
    char buf[2304];
    assert(!journal_text_valid((uint8_t *)"\xc0\x81",2));
    assert(!journal_text_valid((uint8_t *)"\xed\xa0\x80",3));
    assert(!journal_text_valid((uint8_t *)"a\0b",3));
    assert(journal_head_with_text(buf,sizeof(buf),"demo","07070707-0707-4707-8707-070707070707",
            "07070707",1,1,true,"Résumé \"decisions\"\n\\end"));
    printf("%s\"}]}",buf);
}
""".encode())
            out = json.loads(subprocess.check_output([exe],input=data))
            self.assertEqual(out["message"],out["items"][0]["text"])
            self.assertTrue(out["message"].endswith('Résumé "decisions"\n\\end'))

    def test_charge_range_and_usb_transaction(self):
        source = (MUSE / "muse_personal.c").read_text()
        code = r"""
#include <assert.h>
#include <stdlib.h>
#include <stdio.h>
#include <string.h>
#include "muse_gauge.h"
#include "muse_phrase.h"
#include "muse_journal_wire.h"
#define MUSE_PERSONAL_WAKE 1
#define ESP_OK 0
#define ESP_ERR_NVS_NOT_FOUND 1
#define NVS_READONLY 1
#define NVS_READWRITE 2
#define heap_caps_malloc(n,flags) malloc(n)
#define mbedtls_platform_zeroize(ptr,n) memset(ptr,0,n)
typedef int nvs_handle_t,esp_err_t;
static bool locked, listening, busy;
static int64_t fake_time;
static uint8_t prefs[PH_BYTES];
static size_t size;
static int nvs_open(const char *name,int mode,int *h) { *h=1; return 0; }
static int nvs_get_blob(int h,const char *key,void *dest,size_t *n) {
    if (!size) return ESP_ERR_NVS_NOT_FOUND;
    assert(*n>=size); memcpy(dest,prefs,size); *n=size; return 0;
}
static int nvs_set_blob(int h,const char *key,const void *src,size_t n) {
    assert(n<=sizeof(prefs)); memcpy(prefs,src,n); size=n; return 0;
}
static int nvs_erase_key(int h,const char *key) { size=0; return 0; }
static void nvs_close(int h) {}
static int nvs_commit(int h) { return 0; }
#define esp_timer_get_time() fake_time
#define muse_link_token_stored() true
#define muse_passcode_locked() locked
#define muse_journal_valid() true
#define muse_voice_in_call() false
#define muse_journal_pending() busy
#define muse_wakeword_mode() listening
#define muse_link_setup_gate_take(ms) true
#define muse_link_setup_gate_give() ((void)0)
""" + source[source.index("#define SPACE"):] + r"""
int main(void) {
    int prev=-1;
    for (int raw=-1;raw<=100;++raw) {
        assert(muse_gauge_display(raw,false,true)==raw);
        assert(muse_gauge_display(raw,true,false)==raw);
        int scaled=muse_gauge_display(raw,true,true);
        assert(scaled>=prev && scaled<=100);
        if (raw<=20) assert(scaled==raw);
        assert((scaled==100)==(raw>=95));
        prev=scaled;
    }
    assert(!muse_personal_console("molly.film"));
    locked=true; assert(!strcmp(personal("notes=61"),"busy"));
    locked=false; busy=true; assert(!strcmp(personal("notes=61"),"busy"));
    busy=false; assert(!strcmp(personal("notes=61"),"saved") && size==1);
    assert(!strcmp(personal("notes=ff"),"invalid") && size==1);
    assert(!strcmp(personal("notes="),"saved") && !size);
    listening=true; assert(!strcmp(personal("begin"),"listening"));
    listening=false; assert(!strcmp(personal("begin"),"ready"));
    assert(!strcmp(personal("part=1,00"),"invalid"));
    assert(!strcmp(personal("commit=00000000"),"restart"));
    uint8_t profile[4+3*16*12]={1,16,16,16};
    for (int j=4;j<sizeof(profile);j+=12) profile[j]=100;
    for (int pass=0;pass<2;++pass) {
        assert(!strcmp(personal("begin"),"ready"));
        uint32_t hash=2166136261u;
        char cmd[240];
        for (int i=0;i<sizeof(profile);i+=96) {
            int n=sprintf(cmd,"part=%d,",i);
            for (int j=i;j<i+96 && j<sizeof(profile);j++) {
                n+=sprintf(cmd+n,"%02x",profile[j]);
                hash=(hash^profile[j])*16777619u;
            }
            assert(!strcmp(personal(cmd),"received"));
        }
        sprintf(cmd,"commit=%08x",hash+pass);
        assert(!strcmp(personal(cmd),pass?"invalid":"saved"));
        uint8_t out[PH_BYTES]; size_t len=sizeof(out);
        assert(muse_personal_read(out,&len) && len==sizeof(profile) && !memcmp(profile,out,len));
    }
    assert(!strcmp(personal("begin"),"ready"));
    fake_time=40000000;
    assert(!strcmp(personal("part=0,01"),"restart"));
    assert(size==sizeof(profile));
    assert(!strcmp(personal("default"),"saved") && !size);
}
"""
        with tempfile.TemporaryDirectory() as temp:
            exe = Path(temp)/"test"
            subprocess.run(["cc","-Wall","-Werror","-I",MUSE,"-xc","-","-lm","-o",exe],check=True,input=code.encode())
            subprocess.run([exe],check=True)
