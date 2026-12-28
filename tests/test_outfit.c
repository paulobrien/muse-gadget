/* SPDX-License-Identifier: Apache-2.0 */
#include "muse_avatar.h"
#include "muse_avatar_theme.h"
#include "muse_settings.h"
#include "muse_theme.h"
#include <assert.h>
#include <string.h>

static uint32_t epoch = 1;
static muse_avatar_source_t source = MUSE_AVATAR_PERSONAL;
static muse_theme_mode_t saved;
static bool loaded = true;
static int refs;
static uint16_t pixels[24*24];
static uint8_t alpha[24*24];
static muse_avatar_image_t still = {.data={pixels,24,24}, .revision=1};

muse_theme_mode_t muse_settings_theme(void) { return saved; }
esp_err_t muse_settings_set_theme(muse_theme_mode_t mode) { saved = mode; return ESP_OK; }
uint32_t muse_avatar_content_epoch(void) { return epoch; }
muse_avatar_source_t muse_avatar_source(void) { return source; }
const muse_avatar_image_t *muse_avatar_acquire(void) {
    if (!loaded) return NULL;
    refs++;
    return &still;
}
void muse_avatar_release(const muse_avatar_image_t *image) { if (image) refs--; }
const uint8_t *muse_avatar_image_alpha(const muse_avatar_image_t *image) {
    assert(image == &still);
    return alpha;
}

static uint32_t display(uint32_t c) {
    uint16_t v = muse_theme_rgb565(c);
    return ((v>>11)*255/31<<16) | (((v>>5)&63)*255/63<<8) | ((v&31)*255/31);
}
static void check_contrast(muse_outfit_t pair) {
    uint32_t fg[] = {0xa77dff,0xe07bff,0xf2efff,0xd8d2ff,0x8b84a8};
    uint32_t bg[] = {0,0x1d1733,0x1a1530,0x2e2552};
    for (int i=0;i<5;++i) for (int j=0;j<4;++j)
        assert(muse_theme_contrast(display(muse_outfit_map(pair,fg[i])),
                                  display(muse_outfit_map(pair,bg[j]))) >= 4.5f);
    assert(muse_theme_contrast(display(muse_outfit_map(pair,0xf2efff)),
                              display(muse_outfit_map(pair,0x51329a))) >= 4.5f);
    uint32_t fixed[] = {0,0xffffff,0xff5c5c,0xffb45c,0x6ff0bf,0x8e2426};
    for (int i=0;i<6;++i) assert(muse_outfit_map(pair,fixed[i]) == fixed[i]);
}

int main(void) {
    muse_theme_start();
    assert(muse_theme_mode()==MUSE_THEME_AUTO);
    for (int i=0;i<576;++i) pixels[i]=0x001f;
    muse_avatar_theme_tick();
    assert(!muse_theme_outfit().main); /* fully transparent blue */
    memset(alpha,255,sizeof alpha);
    for(int y=12;y<=21;++y) for(int x=4;x<=19;++x) pixels[24*y+x]=0xf800;
    still.revision++;
    muse_avatar_theme_tick();
    muse_outfit_t pair=muse_theme_outfit();
    assert(pair.main==0xff8282 && pair.second==0x9e9eff);
    uint32_t active = muse_theme_epoch();
    for (int i=0;i<576;++i) pixels[i]=0x07e0;
    for (int i=0;i<500;++i) muse_avatar_theme_tick();
    assert(muse_theme_epoch()==active && muse_theme_outfit().main==pair.main);
    loaded=false;
    muse_avatar_theme_tick();
    assert(muse_theme_outfit().main==pair.main);
    epoch++;
    muse_avatar_theme_tick();
    assert(!muse_theme_outfit().main);
    loaded=true;
    muse_avatar_theme_tick();
    assert(muse_theme_outfit().main==0x82ff82);
    source=MUSE_AVATAR_BUILTIN;
    muse_avatar_theme_tick();
    assert(!muse_theme_outfit().main && !refs && !muse_theme_hint());
    muse_theme_request_mode(MUSE_THEME_DARK);
    muse_theme_start();
    assert(muse_theme_mode()==MUSE_THEME_DARK);
    muse_theme_request_mode(MUSE_THEME_AUTO);
    assert(saved==MUSE_THEME_AUTO);
    muse_avatar_pixels_t single={pixels,1,1};
    muse_outfit_t tested[25];
    int count=0;
    for(int n=0;n<65536;++n){
        pixels[0]=n;
        pair=muse_outfit_sample(&single,NULL);
        if(n==0 || n==65535) assert(pair.main==0);
        int k=0;
        while (k<count && tested[k].main!=pair.main) k++;
        if (k==count) {
            assert(count<25);
            tested[count++]=pair;
        }
    }
    assert(count==25);
    for(int i=0;i<count;i++) for(int j=0;j<count;j++){
        check_contrast((muse_outfit_t){tested[i].main,tested[j].second});
    }
    return 0;
}
