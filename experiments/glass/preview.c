// SPDX-License-Identifier: Apache-2.0
/* Exercise the exact RGB565 firmware code with a repeatable virtual IMU.
 * Output is either a raw stream (to ffmpeg) or only timing statistics. */
#include "muse_glass.h"
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#ifdef _WIN32
#include <fcntl.h>
#include <io.h>
#endif

static uint16_t canvas[466 * 466];
#if __has_include("muse_glass_edge.h")
#define EDGE_PREVIEW 1
#include "muse_glass_edge.h"
static glass_edge_t edge;
static muse_glass_t listening;
#define g (edge.lens)
static void draw_edge(void)
{
    for (int i=0; i<edge.count; i++) {
        glass_window_t w=edge.win[i];
        for (int y=0; y<w.h; y++) {
            uint16_t *dst=canvas+(w.y+y)*g.w+w.x;
            glass_edge_fill(&edge,dst,w.at+y*w.w,w.w);
            for (int x=0; x<w.w; x++) dst[x]=__builtin_bswap16(dst[x]);
        }
    }
}
#else
static muse_glass_t g;
#endif


int main(int argc, char **argv)
{
    if (argc < 2 || argc > 4) return 2;
    int round = !strcmp(argv[1], "round");
    int emit = argc > 2 && !strcmp(argv[2], "raw");
    int legacy = argc > 3 && !strcmp(argv[3], "legacy");
    if (!round && strcmp(argv[1], "rectangle")) return 2;
#ifdef _WIN32
    if (emit) _setmode(_fileno(stdout), _O_BINARY);
#endif
#ifdef EDGE_PREVIEW
    if (!glass_edge_init(&edge,round ? 466 : 368,round ? 466 : 448,round ? 233 : 56)) return 3;
    glass_edge_capture(&edge,1,canvas,0,0,g.w,g.h);
    if (edge.missing || !muse_glass_init(&listening,g.w,g.h,round?233:56)) return 5;
    listening.ribbon_only=true;
#else
    if (!muse_glass_init(&g, round ? 466 : 368, round ? 466 : 448, round ? 233 : 56)) return 3;
#endif
    size_t pixels = (size_t)g.w*g.h;
    double make = 0, fill = 0;
    int rendered = 0;
    unsigned long long changed = 0;
    static uint16_t last[466 * 466];
    for (int i = 0; i < 360; i++) {
        double t = i / 30., a = t * 1.5707963268;
        int x = (int)(570*sin(a) + 110*sin(2*a));
        int y = (int)(500*cos(a));
        int energy = (int)(122 + 80*cos(t*14) + 47*sin(t*18));
        glass_mode_t state = i < 120 ? GLASS_HOME : i < 210 ? GLASS_LISTEN :
                             i < 270 ? GLASS_BUSY : GLASS_REPLY;
        if (!legacy || !(i % (state == GLASS_HOME ? 5 : 2))) {
            memset(canvas, 0, pixels * sizeof(*canvas));
            clock_t start = clock();
            muse_glass_frame(&g, state, 1000 + i*1000/30, state == GLASS_HOME ? 0 : energy,
                             x, y, 0x439fff, 0xff769d, g.h/2 + 102);
            clock_t built = clock();
#ifdef EDGE_PREVIEW
            draw_edge();
            if (state == GLASS_LISTEN) {
                muse_glass_frame(&listening,state,1000+i*1000/30,energy,x,y,0x439fff,0xff769d,g.h/2+102);
                muse_glass_paint(&listening,canvas,g.w*2,0,0,g.w,g.h,false);
            }
#else
            muse_glass_paint(&g,canvas,g.w*2,0,0,g.w,g.h,false);
#endif
            clock_t end = clock();
            if (i) {
                make += (double)(built-start);
                fill += (double)(end-built);
                rendered++;
                for (size_t j = 0; j < pixels; j++) changed += canvas[j]!=last[j];
            }
            memcpy(last, canvas, pixels * sizeof(*canvas));
        }
        if (emit && fwrite(canvas, sizeof(*canvas), pixels, stdout) != pixels) return 4;
    }
    fprintf(stderr, "%dx%d, %zu bytes, host CPU us per update: prepare %.1f, paint %.1f, changed %.0f pixels\n",
            g.w, g.h, sizeof(g), make*1e6/CLOCKS_PER_SEC/rendered,
            fill*1e6/CLOCKS_PER_SEC/rendered, (double)changed/rendered);
    return 0;
}
