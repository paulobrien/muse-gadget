/* Build the firmware's layout functions with LVGL's Montserrat M widths
 * and line heights. Check every native size against each board's inset. */
#include <assert.h>
#include <math.h>
#include <stdbool.h>
#include <stddef.h>
#include "muse_glass.h"
#define MUSE_GLASS 1
#define AMOLED_FACE 1
#define LV_FONT_MONTSERRAT_32 1
#define CAPTION_LINE_SPACE 2
#define MUSE_CAPTION_MAX 400
#define ESP_LOGI(...) ((void)0)
enum { MUSE_TEXT_XSMALL, MUSE_TEXT_SMALL, MUSE_TEXT_MEDIUM, MUSE_TEXT_LARGE,
       MUSE_TEXT_XLARGE, MUSE_TEXT_SIZES, ANSWER_READ = 0 };
static struct { bool round, rim_controls; } board, *muse_board = &board;
typedef struct { int width, height; } lv_font_t;
static const lv_font_t lv_font_montserrat_14 = {13,16}, lv_font_montserrat_16 = {15,18},
    lv_font_montserrat_20 = {19,22}, lv_font_montserrat_28 = {27,30}, lv_font_montserrat_32 = {31,35};
#define lv_font_get_glyph_width(font,c,next) ((font)->width)
#define lv_font_get_line_height(font) ((font)->height)
#define caption_font() NULL
static const lv_font_t *reply_font(const lv_font_t *font, lv_font_t *copy)
{
    (void)copy;
    return font;
}
typedef struct {
    int cols, lines, top, w, h, scale;
    bool own_font;
    const lv_font_t *font;
} answer_layout_t;
static answer_layout_t s_answers[1];
static int s_w, s_h, s_read_size, s_read_top, s_ring_in;
#include "reply.inc"

int main(void)
{
    const int heights[] = {16,18,22,30,35};
    for (int round = 0; round <= 1; ++round) {
        board.round = round;
        s_w = round ? 466 : 368;
        s_h = round ? 466 : 448;
        s_ring_in = s_w/2 - GLASS_INSET - GLASS_ROUND_DEPTH;
        for (s_read_top = -90; s_read_top <= 10; s_read_top += 10) {
            for (int i = 0; i < MUSE_TEXT_SIZES; i++) {
                layout_read(i);
                const answer_layout_t *a = s_answers;
                assert(a->own_font && a->scale == 1 && a->font->height == heights[i]);
                assert(a->lines > 0 && a->top >= s_read_top);
                assert(a->top + a->h <= reply_bottom(a->w, s_ring_in));
                assert(fits_across(a->w, a->top, s_ring_in));
                if (!round) { assert(a->w <= 296); assert(a->top + a->h <= 224-GLASS_RECT_FOOT); }
            }
        }
    }
    return 0;
}
