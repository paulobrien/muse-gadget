// SPDX-License-Identifier: Apache-2.0
#include "muse_glass_edge.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>
static glass_edge_t e;
static muse_glass_t reference;
static uint16_t data[466*466], part[466*8];
static void test(int w,int h,int r) {
    assert(glass_edge_init(&e,w,h,r));
    assert(muse_glass_init(&reference,w,h,r));
    assert(sizeof(e)+sizeof(reference)<264000);
    printf("%d windows, %d pixels, %zu bytes\n",e.count,e.size,sizeof(e));
    memset(data,0,sizeof data);
    for(int i=0;i<e.count;i++) {
        glass_window_t a=e.win[i];
        assert(!((a.x|a.y|a.w|a.h)&1));
        if(w==466) {
            assert(e.size<=42000 && a.w*a.h<=4*w);
            assert(e.lens.rows[232].end==GLASS_INSET+21);
        }
        for(int y=a.y;y<a.y+a.h;y++) for(int x=a.x;x<a.x+a.w;x++)
            assert(!data[y*w+x]++);
    }
    for(int j=0;j<h;j++) {
        glass_row_t row=e.lens.rows[j<h/2?j:h-1-j];
        for(int x=row.start;x<row.end;x++) assert(data[j*w+x] && data[j*w+w-1-x]);
    }
    for(unsigned epoch=1;epoch<=2;epoch++) {
        for(int y=0;y<h;y+=4) {
            memset(part,0,sizeof part);
            for(int i=0;i<w*4;i++) if((i+y*w)%13==0) part[i]=0x1f;
            glass_edge_capture(&e,epoch,part,0,y,w,h-y<4?h-y:4);
            if(!y) assert(e.missing>0);
        }
        assert(!e.missing);
        muse_glass_frame(&e.lens,GLASS_HOME,epoch*33,0,0,0,0,0,0);
        for(int i=0;i<e.count;i++) {
            glass_window_t a=e.win[i];
            /* Combine holes and opaque icons in an unaligned piece spanning
             * bitmap bytes. The full DMA path must match individual pixels. */
            for(int start=0;start<a.w*a.h;start+=251) {
                int n=a.w*a.h-start;
                if(n>251) n=251;
                glass_edge_fill(&e,part,a.at+start,n);
                for(int j=0;j<n;j++) {
                    int pos=a.at+start+j;
                    uint16_t one;
                    glass_edge_fill(&e,&one,pos,1);
                    assert(one==part[j]);
                }
            }
            for(int j=0;j<a.w*a.h;j++) {
                int p=(a.y+j/a.w)*w+a.x+j%a.w;
                unsigned at=a.at+j;
                assert(!!(e.ink[at>>3]&(1u<<(at&7)))==(p%13==0));
                uint16_t v;
                glass_edge_fill(&e,&v,at,1);
                if(p%13==0) assert(v==0x1f);
                else {
                    unsigned code=glass_edge_sample(&e.lens,p%w,p/w);
                    assert(e.pixel[at]==code && v==glass_edge_colour(&e.lens,code));
                }
            }
        }
        /* Remove all foreground, including high-bit colours. Pixels left by
         * the previous frame must be restored using this frame's optics.
         * Check the physical panel's byte order against the LVGL path. */
        memset(data,0xff,sizeof data);
        glass_edge_capture(&e,epoch,data,0,0,w,h);
        memset(data,0,sizeof data);
        glass_edge_capture(&e,epoch,data,0,0,w,h);
        muse_glass_frame(&reference,GLASS_HOME,epoch*33,0,0,0,0,0,0);
        memset(data,0,sizeof data);
        muse_glass_paint(&reference,data,w*2,0,0,w,h,true);
        int lit=0;
        for(int i=0;i<e.count;i++) {
            glass_window_t a=e.win[i];
            for(int j=0;j<a.h;j++) {
                glass_edge_fill(&e,part,a.at+j*a.w,a.w);
                for(int x=0;x<a.w;x++) {
                    unsigned pos=(a.y+j)*w+a.x+x;
                    if(e.pixel[a.at+j*a.w+x]) assert(part[x]==data[pos]);
                    lit+=part[x]!=0;
                }
            }
        }
        assert(lit>10000);
        memset(part,0,sizeof part);
        glass_edge_capture(&e,epoch,part,10,18,38,4);
        assert(!e.missing);
    }
}
int main(void) {
#if CONFIG_MUSE_BOARD_WAVESHARE_S3_175C || !CONFIG_MUSE_AMOLED_BT_VOICE
    test(466,466,233);
#endif
#if CONFIG_MUSE_BOARD_WAVESHARE_S3_175C
    assert(sizeof(e)<=158452);
#else
    test(368,448,56);
#if CONFIG_MUSE_AMOLED_BT_VOICE
    assert(e.count==8 && e.size==43936);
    assert(sizeof(e)+sizeof(reference)<=214552);
#endif
#endif
    return 0;
}
