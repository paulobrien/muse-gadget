// SPDX-License-Identifier: Apache-2.0
#include "muse_glass.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include <stdlib.h>

static muse_glass_t g;
static uint16_t pixels[466 * 466], scratch[19][39];
static void draw(int mode, unsigned ms, unsigned level, int tilt)
{
    muse_glass_frame(&g, mode, ms, level, tilt, -430, 0x639aff, 0xff86bd, g.h/2+60);
    memset(pixels, 0, sizeof pixels);
    muse_glass_paint(&g, pixels, g.w*2, 0, 0, g.w, g.h, false);
}
static void run(int w, int h, int radius)
{
    assert(muse_glass_init(&g, w, h, radius));
    g.mode = GLASS_HOME;
    assert(muse_glass_period(&g, UINT32_MAX-42, 980, 0, false) == 31);
    assert(muse_glass_period(&g, 1, 970, 0, false) == 31);
    assert(muse_glass_period(&g, 1400, 970, 0, false) == 120);
    assert(muse_glass_period(&g, 1400, 970, 0, true) == 31);
    assert(muse_glass_period(&g, 1400, 914, 0, false) == 31);
    printf("%dx%d, %zu bytes\n", w, h, sizeof(g));
    for (int mode = GLASS_OFF; mode <= GLASS_SAVED; mode++) {
        draw(mode, 6000, 248, 280);
        int lit = 0;
        for (int i = 0; i < w*h; i++) lit += pixels[i] != 0;
        assert(mode == GLASS_OFF ? lit == 0 : lit > 10000);
        assert(!pixels[0] && !pixels[w*h/2+w/2]);
        assert(!!pixels[(h/2+60)*w+w/2] == muse_glass_wave(mode));
        for (int y = 0; y < h; y += 19) for (int x = 0; x < w; x += 37) {
            int cols = w-x < 37 ? w-x : 37, rows = h-y < 19 ? h-y : 19;
            memset(scratch, 0xa5, sizeof scratch);
            for (int r = 0; r < rows; r++) memset(scratch[r]+1, 0, cols*2);
            muse_glass_paint(&g, &scratch[0][1], sizeof scratch[0], x, y, cols, rows, true);
            for (int r = 0; r < 19; r++) for (int c = 0; c < 39; c++)
                assert(scratch[r][c] == (c && c <= cols && r < rows ?
                       __builtin_bswap16(pixels[(y+r)*w+x+c-1]) : 0xa5a5));
        }
    }
    /* Stress the bounds of a moving highlight at both ends of the
     * aperture, with rapid changes of energy, tilt and timer rollover. */
    for (unsigned f = 0; f < 900; f++) {
        muse_glass_frame(&g, f%3 ? GLASS_HOME : GLASS_REPLY,
                         UINT32_MAX-14000u+f*31u, f%128 < 64 ? 0 : 255,
                         (int)(f%50)*44-1100, (int)(f%80)*28-1120, 0x639aff, 0xff86bd, h/2+60);
        for (int i = 0; i < GLASS_ANGLES; i++) {
            unsigned ray = g.rays[i][1];
            assert(ray+(GLASS_DEPTH*8-1)/5 < sizeof g.film/sizeof g.film[0]);
            assert(g.rays[i][0]+3u < sizeof g.film/sizeof g.film[0]);
        }
    }
    g.ribbon_only = true;
    draw(GLASS_LISTEN, 7000, 240, -900);
    int ribbon_pixels=0;
    for(int y=0;y<h;y++) for(int x=0;x<w;x++) {
        if(!pixels[y*w+x]) continue;
        assert(abs(y-g.wave_y)<=GLASS_HALF && abs(x-w/2)<=GLASS_WAVE/2);
        ribbon_pixels++;
    }
    assert(ribbon_pixels>100);
    g.ribbon_only=false;
    draw(GLASS_HOME, 0, 0, 0);
    uint16_t before[466*466];
    memcpy(before, pixels, sizeof pixels);
    draw(GLASS_HOME, 32, 0, 950);
    assert(memcmp(before, pixels, sizeof pixels));
    /* A crescent needs both a dark side and a substantial bright area. */
    int highlights = 0, shadow = 0;
    for (int i = 0; i < w*h; i++) {
        if ((pixels[i]&0x07e0) >= (45<<5)) highlights++;
        if (!pixels[i]) shadow++;
    }
    assert(highlights > 1200 && shadow > w*h/2);
    for (int i = 0; i < w*h; i++) pixels[i] = 0xf800;
    muse_glass_paint(&g, pixels, w*2, 0, 0, w, h, false);
    for (int i = 0; i < w*h; i++) assert(pixels[i] == 0xf800);
}
int main(int argc, char **argv)
{
    if (argc == 4) {
        int round = argv[1][0] == 'r';
        assert(muse_glass_init(&g, round ? 466 : 368, round ? 466 : 448, round ? 233 : 56));
        for (int i = 0; i < (argv[3][0]=='a' ? 72 : 1); i++) {
            draw(argv[2][0]-'0', 4200+i*50, (i%18)*14+50, (i%30)*60-900);
            fwrite(pixels, 2, g.w*g.h, stdout);
        }
        return 0;
    }
    assert(sizeof(g) < 112*1024);
    assert(!muse_glass_init(NULL, 368, 448, 56));
    assert(!muse_glass_init(&g, 467, 467, 233));
    run(466, 466, 233);
    run(368, 448, 56);
    return 0;
}
