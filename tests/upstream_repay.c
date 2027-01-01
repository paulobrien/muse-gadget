/* Compare a candidate live catch-up rule with upstream mg_trim_follow.
 * Compile against the upstream checkout as described in docs/upstream.md.
 * 220 packets of synthetic 16 kHz mono PCM, in 40 ms chunks. */
#include "mg_play.h"
#include "mgcommands.h"
#include <assert.h>
#include <stdint.h>
#include <stdio.h>

#ifdef NDEBUG
#error "Run the playback probe with assertions enabled"
#endif

enum { PACKETS = 220 };
static int delay[PACKETS];
static mg_play_stats_t phone_live(bool protect, int *end)
{
    mg_play_t p;
    mg_trim_t trim;
    mg_trim_reset(&trim);
    mg_play_init(&p, 16384);
    p.out_us = 30000;
    mg_play_params_t pcm = { .codec = mg_data_type_audio_pcm, .rate = 16000, .live_depth_ms = 100 };
    assert(mg_play_start(&p, &pcm));
    uint8_t batch[1280] = {0}, out[320];
    int16_t samples[162] = {0};
    int sent = 0, t = 0;
    size_t fifo = 0;
    uint32_t gaps = 0;
    for (int i = 0; i < 1400 && p.state != MG_PLAY_DONE; i++) {
        if (sent < PACKETS && t >= 4 * sent + delay[sent] && mg_play_credit(&p, 0) >= sizeof(batch)) {
            assert(mg_play_write(&p, batch, sizeof(batch)));
            if (++sent == PACKETS) mg_play_stop(&p, true);
        }
        size_t n = mg_play_pop(&p, out, sizeof(out), 10000);
        if (p.st.gap_us != gaps) {
            mg_trim_owe(&trim, p.st.gap_us - gaps);
            gaps = p.st.gap_us;
        }
        uint32_t held = p.pending_us + p.buffered_us;
        mg_trim_follow(&trim, p.live_us, p.live_allow_us, p.out_us, held);
        if (protect && p.live_us && held < 70000 && trim.debt <= 640) trim.repay_room = false;
        mg_trim_update(&trim, (int64_t)t * 10000, held, p.state == MG_PLAY_PLAYING && !p.starving);
        if (n) {
            fifo += mg_trim_run(&trim, samples, n / 2, 162);
        } else if (mg_play_concealing(&p)) fifo += 160;
        if (fifo >= 160) {
            t += fifo / 160;
            fifo %= 160;
            mg_play_set_pending(&p, fifo * 1000000u / 16000);
        } else if (!n) t++;
    }
    assert(sent == PACKETS && p.done_keep && p.st.frames_popped == PACKETS * 4 && !p.st.writes_dropped);
    mg_play_stop(&p, false);
    mg_play_release(&p);
    *end = t;
    return p.st;
}

/* Same ordered packet schedule for both players. Delays are in 10 ms ticks. */
static void schedule(int kind, int seed)
{
    uint32_t state = seed + 1;
    for (int i = 0; i < PACKETS; ++i) {
        state = state * 1664525u + 1013904223u;
        delay[i] = 0;
        if (kind == 1) {
            int offset = (seed / 9) * 4 - 100;
            if (i == 6) delay[i] = 2;
            if (i == 18) delay[i] = 4;
            if (i == 156 + offset || i == 173 + offset) delay[i] = seed % 9;
        } else if (kind == 2 && i > 0 && state % 20 == 0) {
            delay[i] = 1 + ((state >> 16) % 8);
        } else if (kind == 3 && i > 0 && state % 10 == 0) {
            delay[i] = 1 + ((state >> 16) % 16);
        }
    }
}

int main(void)
{
    const int runs[] = {1, 279, 1000, 1000};
    for (int kind = 0; kind < 4; ++kind) {
        int less = 0, more = 0, before_ms = 0, after_ms = 0, before_count = 0, after_count = 0;
        int later = 0, max_late_ms = 0;
        for (int seed = 0; seed < runs[kind]; ++seed) {
            int t, u;
            schedule(kind, seed);
            mg_play_stats_t before = phone_live(false, &t), after = phone_live(true, &u);
            less += before.gap_us > after.gap_us;
            more += before.gap_us < after.gap_us;
            before_ms += before.gap_us / 1000;
            after_ms += after.gap_us / 1000;
            before_count += before.underruns;
            after_count += after.underruns;
            later += u > t;
            if ((u - t) * 10 > max_late_ms) max_late_ms = (u - t) * 10;
        }
        printf("set %d: less %d equal %d more %d, ms %d -> %d, gaps %d -> %d, later %d max %d ms\n",
               kind, less, runs[kind] - less - more, more, before_ms, after_ms,
               before_count, after_count, later, max_late_ms);
    }
}
