// SPDX-License-Identifier: Apache-2.0
/* Check CO5300 framing and coordinates, including a short final piece. */
#include <assert.h>
#include <stdint.h>
#include <stddef.h>
#include <stdbool.h>
#define PANEL_EDGE 1

#define ESP_OK 0
typedef int esp_err_t;
typedef struct { int x1, y1, x2, y2; } band_t;
static int s_io, s_gap_x, s_gap_y, count, fail_at;
static int left, right;
static uint16_t buf[466*4];
static size_t written;
static esp_err_t esp_lcd_panel_io_tx_param(int io, int cmd, const uint8_t *p, size_t n)
{
    assert(io==s_io && n==4);
    int lo=p[0]*256+p[1],hi=p[2]*256+p[3];
    if(++count==fail_at) return -1;
    if(count==1) assert(cmd==0x02002A00 && lo==s_gap_x+left && hi==s_gap_x+right);
    else assert(count==2 && cmd==0x02002B00 && lo==72 && hi==393);
    return ESP_OK;
}
static esp_err_t esp_lcd_panel_io_tx_color(int io, int cmd, const void *src, size_t n)
{
    assert(io==s_io && src==buf && n>0 && n<=sizeof(buf));
    assert(cmd==(count==2?0x32002C00:0x32003C00));
    if(++count==fail_at) return -1;
    written+=n;
    return ESP_OK;
}
#include "stream.inc"
int main(void)
{
#if CONFIG_MUSE_BOARD_WAVESHARE_S3_18
    assert(!co5300_stream_enabled());
    s_gap_x=16;
#else
    s_gap_x=6;
#endif
    assert(co5300_stream_enabled());
    int w=CONFIG_MUSE_BOARD_WAVESHARE_S3_18 ? 368 : 108;
    int chunk=CONFIG_MUSE_BOARD_WAVESHARE_S3_18 ? 4 : 16;
    left=CONFIG_MUSE_BOARD_WAVESHARE_S3_18 ? 0 : 284;
    right=left+w-1;
    band_t b={left,72,right+1,394};
    for(fail_at=0;fail_at<=4;fail_at++) {
        count=0;
        written=0;
        int rc=0;
        for(int y=b.y1;y<b.y2;y+=chunk) {
            int rows=b.y2-y<chunk?b.y2-y:chunk;
            rc=co5300_band_write(&b,y,buf,(size_t)rows*w*2);
            if(rc!=ESP_OK) break;
        }
        if(fail_at) assert(rc==-1 && count==fail_at);
        else assert(rc==ESP_OK && count==2+(322+chunk-1)/chunk && written==(size_t)w*322*2);
    }
}
