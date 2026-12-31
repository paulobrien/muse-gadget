// SPDX-License-Identifier: Apache-2.0
/* Test doubles for hardware, storage and the network. Production recorder,
 * player, scanner, send loop and Base64 code are included by test_journal.py. */
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#include <stddef.h>
#include <stdbool.h>
#include <stdatomic.h>
#include <string.h>
#include "muse_journal.h"
#include "muse_journal_wire.h"
#include "muse_journal_ogg.h"

#define MUSE_AUDIO_CHUNK 320
#define MUSE_AUDIO_RATE 16000
#define MUSE_HATCH_NOTE_TAIL "\"}]}"
#define ESP_OK 0
#define ESP_ERR_NVS_NOT_FOUND 1
#define MUSE_MODE_IDLE 1
#define MUSE_MODE_OFF 2
#define portMUX_INITIALIZER_UNLOCKED 0
#define portENTER_CRITICAL(p) ((void)(p))
#define portEXIT_CRITICAL(p) ((void)(p))
#define heap_caps_calloc(n,k,cap) calloc(n,k)
#define mbedtls_platform_zeroize(p,n) memset(p,0,n)
#define vTaskDelay(x) ((void)0)
typedef int portMUX_TYPE, esp_err_t, nvs_handle_t, psa_key_id_t;
typedef struct { unsigned size, address; } esp_partition_t;
static esp_partition_t flash = { J_SECTORS * 4096, 0xe30000 };
static uint8_t data[J_SECTORS*4096], meta[128], chat[16];
static size_t meta_n, chat_n, others_n[J_SLOTS];
static uint8_t others[J_SLOTS][128];
static unsigned reads, plays, posts, target;
static bool quiet_mode;
static unsigned quiet_at;
static bool muse_motion_quiet(void) { return quiet_mode; }
static bool connected, ack_ok, synthetic, cancel_body;
static unsigned finished;
#define esp_partition_find_first(t,s,n) (&flash)
static unsigned flash_reads;
static int esp_partition_read(const esp_partition_t *p, unsigned off, void *dest, size_t n)
{
    assert(p == &flash && off+n <= flash.size);
    ++flash_reads;
    memcpy(dest, data+off, n);
    return ESP_OK;
}
static int esp_partition_write(const esp_partition_t *p, unsigned off, void *buf, size_t n)
{
    assert(p == &flash && off+n <= flash.size);
    for (unsigned i=0; i<n; ++i) assert(data[off+i] == 255);
    memcpy(data+off, buf, n);
    return ESP_OK;
}
static int esp_partition_erase_range(const esp_partition_t *p, unsigned off, size_t n)
{
    assert(p == &flash && off+n <= flash.size);
    memset(data+off, 255, n);
    return ESP_OK;
}
static bool secure_random(void *out, size_t n) {
    static unsigned id=7;
    memset(out, n==4 ? id++ : 7, n); return true;
}
static int nvs_set_blob(int h, const char *key, void *p, size_t n)
{
    if (!strcmp(key,"clip")) { assert(n <= sizeof(meta)); meta_n=n; memcpy(meta,p,n); }
    else if (!strncmp(key,"clip",4)) { int k=key[4]-'0'; others_n[k]=n; memcpy(others[k],p,n); }
    else { assert(n == 16); chat_n=n; memcpy(chat,p,n); }
    return 0;
}
static int nvs_get_blob(int h, const char *key, void *p, size_t *n)
{
    if (!strcmp(key,"instructions")) return ESP_ERR_NVS_NOT_FOUND;
    bool clip = !strcmp(key,"clip");
    if (!clip && !strncmp(key,"clip",4)) {
        int slot=key[4]-'0';
        if (!others_n[slot]) return ESP_ERR_NVS_NOT_FOUND;
        *n=others_n[slot]; memcpy(p,others[slot],*n); return 0;
    }
    size_t k = clip ? meta_n : chat_n;
    if (!k) return ESP_ERR_NVS_NOT_FOUND;
    assert(*n >= k);
    *n = k;
    memcpy(p, clip ? meta : chat, k);
    return 0;
}
static int nvs_commit(int h) { return 0; }
static int nvs_erase_key(int h, const char *key) { if (!strcmp(key,"clip")) meta_n=0; else others_n[key[4]-'0']=0; return 0; }

/* STORE */
static store_t store;
const char *journal_store(journal_store_t *j, journal_op_t op, unsigned i)
{
    return operate(&store, j, op, i, 0);
}
void journal_store_close(void) { memset(&store,0,sizeof(store)); }
static int muse_state_mode(void *p) { return MUSE_MODE_IDLE; }
static void muse_state_nudge(void) {}
static bool muse_state_asleep(void) { return false; }
static bool muse_voice_in_call(void) { return false; }
static bool muse_passcode_locked(void) { return false; }
static bool muse_link_token_stored(void) { return true; }
static bool muse_settings_speaker_on(void) { return true; }
static bool muse_hatch_ready(void) { return connected; }
static const char *muse_chat_node_id(void) { return "gadget-test"; }
static void muse_mic_ring_set(bool on) {}
void muse_journal_feed(void) {}
static int muse_audio_read(int16_t *p, size_t n)
{
    for (unsigned i=0; i<n; ++i) p[i] = (int16_t)((i%40)*350-7000);
    if (reads >= 1640 && reads < 1650) memset(p,0,n*sizeof(*p));
    if (++reads == target) muse_journal_leave();
    return ESP_OK;
}
static int muse_audio_write(int16_t *p, size_t n)
{
    if (n == 320 && ++plays == quiet_at) quiet_mode = true;
    return ESP_OK;
}
static void muse_audio_write_end(void) {}
bool muse_journal_chunk(const char *d, size_t n, const char *start, bool last)
{
    assert(connected && n <= 8192);
    if (start) {
        ++posts;
        assert(!strcmp(start, "07070707-0707-4707-8707-070707070707"));
    }
    if (cancel_body && !start && !last) muse_journal_leave();
    if (last) ++finished;
    if (synthetic) fwrite(d,1,n,stdout);
    if (synthetic && last) putchar('\n');
    return true;
}
bool muse_journal_ack(void) { return ack_ok; }
void muse_journal_abort(void) {}
#ifdef REAL_OPUS
#include "mg_opus.h"
#else
typedef int mg_opus_enc_t, mg_opus_dec_t;
static bool mg_opus_enc_init(int *p) { return true; }
static bool mg_opus_dec_init(int *p) { return true; }
static size_t mg_opus_encode_note(int *e, int16_t *in, uint8_t *out)
{ memset(out, 9, 25); out[0]=0xb8; return 25; }
static int mg_opus_decode(int *d, uint8_t *p, size_t n, int16_t *out, unsigned cap)
{ assert(n == 25 && p[0] == 0xb8); memset(out, 0, 640); return 320; }
#endif
/* RECORDER */
static journal_view_t action(journal_action_t a)
{
    assert(muse_journal_request(a));
    muse_journal_run();
    journal_view_t v;
    muse_journal_view(&v);
    assert(!v.action);
    return v;
}
int main(void)
{
    assert(J_PACKET*8*J_HZ == 10000 && J_MAX == 74240);
    char head[2048];
    assert(!journal_head(head,sizeof(head),"a","","12345678",1,1,true));
    assert(!journal_head(head,sizeof(head),"a\"","07070707-0707-4707-8707-070707070707","12345678",1,1,false));
    for (unsigned n=1;n<=J_MAX;n++) {
        unsigned k=journal_parts(n);
        assert(journal_boundary(n,k)==n);
        /* Exercise both extremes of the 40 s ceiling for every length. */
        static uint8_t quiet[(J_MAX+7)/8];
        if (n==1) memset(quiet,0xff,sizeof(quiet));
        journal_store_t sample = { .frames=n };
        journal_choose_cuts(&sample,quiet);
        assert(journal_valid_cuts(&sample) && journal_cut(&sample,k)==n);
        assert(journal_boundary(n,k)-journal_boundary(n,k-1)<=J_PART);
    }
    memset(data,255,sizeof(data));
    data[12345]=0;
    assert(!action(J_CHECK).ready && !action(J_RECORD).ready);
    assert(!action(J_DELETE).ready && data[12345]==0 && !reads);
    data[12345]=255;
    assert(action(J_CHECK).ready);
    target=6501; /* 130.02 s, ending in a partial sector */
    journal_view_t v=action(J_RECORD);
    assert(v.frames==target && v.parts==1 && !posts);
    assert(meta_n==sizeof(meta_t));
    meta_t saved;
    memcpy(&saved,meta,sizeof(saved));
    assert(saved.cuts[0]==20);
    assert(!saved.cuts[1] && !saved.cuts[2]);
    assert(action(J_CHECK).frames==target);
    quiet_at=15;
    v=action(J_PLAY);
    assert(plays==15 && quiet_mode && v.frames==target && !posts);
    action(J_PLAY);  /* still quiet */
    assert(plays==15);
    quiet_mode=false;
    action(J_CHECK);
    assert(plays==15);
    plays=quiet_at=0;
    action(J_PLAY);
    assert(plays==target);
    action(J_SEND);
    assert(!posts);
    connected=true;
    v=action(J_SEND);
    assert(posts==1 && v.uncertain && !v.sent && finished==1);
    meta_t pending;
    memcpy(&pending,meta,sizeof(pending));
    assert(pending.pending==J_WHOLE);
    v=action(J_CHECK);
    assert(v.uncertain && posts==1);
    ack_ok=true; synthetic=true;
    v=action(J_SEND);
    assert(v.sent==1 && v.parts==1 && posts==2 && !v.uncertain);
    synthetic=false;
    action(J_SEND);
    assert(posts==2);
    /* A 1.1.6 pending first WAV must resume as WAV instead of duplicating audio. */
    saved.pending=1;
    memcpy(meta,&saved,sizeof(saved));
    assert(action(J_CHECK).uncertain);
    synthetic=true;
    v=action(J_SEND);
    assert(v.sent==1 && v.parts==1 && posts==6 && !v.uncertain);
    synthetic=false;
    action(J_SEND);
    assert(posts==6);
    saved.sent=2; saved.pending=0;
    memcpy(meta,&saved,sizeof(saved));
    v=action(J_CHECK);
    assert(v.parts==4 && v.sent==2);
    v=action(J_SEND);
    assert(posts==8 && v.sent==1);
    action(J_DELETE);
    assert(!meta_n && chat_n && !action(J_CHECK).frames);
    /* Simulate power loss before seal, followed by a torn final sector. */
    reads=0; target=407;
    action(J_RECORD);
    meta_t m;
    memcpy(&m,meta,sizeof(m)); m.frames=0; memcpy(meta,&m,sizeof(m));
    data[2*4096+16]=0;
    v=action(J_CHECK);
    assert(v.frames==320 && v.recovered);
    action(J_DELETE);
    assert(!meta_n && posts==8);
    reads=0; target=300;
    assert(action(J_RECORD).frames==300);
    cancel_body=true;
    v=action(J_SEND);
    assert(posts==9 && finished==8 && !v.sent && !v.uncertain);
    cancel_body=false;
    assert(action(J_CHECK).frames==300);
    action(J_DELETE);
    reads=0;
#ifdef REAL_OPUS
    target=getenv("MUSE_TEST_FULL_NOTE") ? J_MAX : 51;
#else
    target=J_MAX;
#endif
    v=action(J_RECORD);
    assert(v.frames==target && v.parts==1);
    synthetic=true;
    v=action(J_SEND);
    assert(posts==10 && finished==9 && v.sent==1);
    synthetic=false;
    action(J_DELETE);
    /* Fill the queue offline, wrap selection and reuse a hole smaller
     * than the next clip. Neighbouring ciphertext must survive unchanged. */
    connected=false;
    for (unsigned i=0; i<J_SLOTS; ++i) {
        reads=0; target=161+i;
        v=action(J_RECORD);
        assert(v.frames==target && v.count==i+1 && v.ordinal==i+1);
    }
    assert(!v.capacity && !action(J_RECORD).ready);
    assert(action(J_CHECK).count==J_SLOTS);
#if CONFIG_MUSE_SQUARE_BT_VOICE
    /* Eight notes with two pages each. A browse hit still has to read and
     * verify both selected pages, even after a full directory scan. */
    flash_reads=0;
    assert(action(J_CHECK).frames==168 && flash_reads==2);
    journal_directory_forget();
    flash_reads=0;
    assert(action(J_CHECK).frames==168 && flash_reads==J_SECTORS+2);
    flash_reads=0;
#endif
    assert(!muse_journal_select(J_SLOTS));
    assert(muse_journal_select(4));
    assert(!muse_journal_select(3));
    muse_journal_run();
    muse_journal_view(&v);
#if CONFIG_MUSE_SQUARE_BT_VOICE
    assert(flash_reads==2);
#endif
    assert(v.frames==165 && v.ordinal==5 && v.choices[4].seconds==4 && posts==10);
    assert(muse_journal_select(7));
    muse_journal_run();
    assert(action(J_NEXT).frames==161);
    assert(action(J_NEXT).frames==162);
    flash_reads=0;
    v=action(J_DELETE);
    assert(flash_reads>=J_SECTORS);
    assert(v.frames==163 && v.choices[1].slot==2 && v.count==7);
    assert(muse_journal_select(6));
    muse_journal_run();
    assert(action(J_CHECK).frames==168);
    assert(muse_journal_select(1));
    muse_journal_run();
    assert(action(J_CHECK).frames==163);
    reads=0; target=600;
    assert(action(J_RECORD).frames==600);
    assert(action(J_NEXT).frames==163);
    for (unsigned i=2;i<J_SLOTS;++i) {
        assert(action(J_CHECK).frames==161+i);
        action(J_DELETE);
    }
    assert(action(J_CHECK).frames==161);
    assert(action(J_DELETE).frames==600);
    assert(action(J_DELETE).count==0 && posts==10);
    muse_journal_forget();
    assert(!action(J_RECORD).ready && !meta_n);
    return 0;
}
