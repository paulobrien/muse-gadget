// SPDX-License-Identifier: Apache-2.0
/* Exercise the LCD worker with deterministic time, two finite buffers
 * and a fake panel. No SDK, USB, account or recordings required. */
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdatomic.h>
#include <assert.h>
#include <stdlib.h>
#include "muse_glass_edge.h"
#define MALLOC_CAP_SPIRAM 1
#define MALLOC_CAP_8BIT 2
#define heap_caps_calloc(n,size,flags) calloc(n,size)
#define heap_caps_free free
#define portMAX_DELAY UINT32_MAX
#define pdMS_TO_TICKS(ms) (ms)
#define ESP_OK 0
typedef uint32_t TickType_t;
typedef struct { bool usb; } power_t;
static unsigned now,channel,pixels,failures,s_writes;
static bool sleeping,powered,fail;
static int ax;
static uint16_t dma[2][466*4],base[466*466];
static uint16_t *s_chunk[2]={dma[0],dma[1]};
static int s_panel,s_chunk_free;
static size_t s_chunk_bytes;
static int64_t esp_timer_get_time(void){return now;}
static bool muse_state_asleep(void){return sleeping;}
static power_t muse_state_power(void){return (power_t){powered};}
static void muse_motion_xy(int *x,int *y){*x=ax;*y=0;}
static void muse_display_fault(void){failures++;}
static void xSemaphoreGive(int a){(void)a;assert(channel);channel--;}
static bool take_chunk(const char *label,int n){(void)label;(void)n;assert(channel<2);channel++;return true;}
static bool wire_idle(int held){assert(channel>=(unsigned)held);channel=held;return true;}
static int esp_lcd_panel_draw_bitmap(int panel,int x,int y,int end,int stop,void *buf){
    (void)panel;
    assert(channel==1 && !((x|y|end|stop)&1));
    assert(buf==dma[0] || buf==dma[1]);
    unsigned count=(end-x)*(stop-y);
    assert(count && count*2<=s_chunk_bytes);
    pixels+=count;
    now+=150;
    return fail;
}
static void slide_status(void) {}
#include "panel.inc"
int main(int argc,char **argv){
    (void)argv;
    int w=argc==2?466:368,h=w==466?466:448,k=0;
    s_chunk_bytes=w*8;
    now=UINT32_MAX-4500;
    muse_edge_init(w,h,w==466?233:56);
    assert(s_edge && edge_wait(&k)==portMAX_DELAY);
    assert(muse_edge_mode(GLASS_HOME,0,0,0));
    unsigned epoch=atomic_load(&edge_epoch);
    glass_edge_capture(s_edge,epoch,base,0,0,w,h-8);
    assert(edge_wait(&k)==portMAX_DELAY && !s_writes);
    glass_edge_capture(s_edge,epoch,base,0,h-8,w,8);
    powered=true;
    assert(edge_wait(&k)==1 && !channel && pixels==(unsigned)s_edge->size);
    assert(edge_wait(&k)>1 && atomic_load(&edge_updates)==1);
    now+=33000;
    assert(edge_wait(&k)==1 && atomic_load(&edge_updates)==2);
    sleeping=true;
    now+=100000;
    assert(edge_wait(&k)==portMAX_DELAY);
    sleeping=false;
    assert(muse_edge_mode(GLASS_LISTEN,128,0,0));
    assert(edge_wait(&k)==1 && !channel);
    assert(!muse_edge_mode(GLASS_NOTE,128,0,0));
    assert(edge_wait(&k)==portMAX_DELAY);
    assert(muse_edge_mode(GLASS_REPLY,120,0,0));
    assert(edge_wait(&k)==portMAX_DELAY);
    glass_edge_capture(s_edge,atomic_load(&edge_epoch),base,0,0,w,h);
    fail=true;
    edge_wait(&k);
    assert(!channel && failures==1 && !s_edge->epoch);
    assert(edge_wait(&k)==portMAX_DELAY);
    assert(!atomic_load(&edge_missing));
    free(s_edge);
    return 0;
}
