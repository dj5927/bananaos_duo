// SPDX-License-Identifier: 0BSD
#ifndef BANANA_PSP_WITNESS_PATTERN_H
#define BANANA_PSP_WITNESS_PATTERN_H
#include <stddef.h>
#include <stdint.h>

enum { WIDTH = 480, HEIGHT = 272, STRIDE = 512, FRAME_LIMIT = 2700 };
enum { UP = 1, RIGHT = 2, DOWN = 4, LEFT = 8, CROSS = 16, CIRCLE = 32 };
#define PIXEL(r,g,b) (UINT32_C(0xff000000) | ((uint32_t)(b) << 16) | ((uint32_t)(g) << 8) | (uint32_t)(r))

struct witness { unsigned frames, presses, held; uint8_t lx, ly; };
static inline void advance(struct witness *s, unsigned buttons, uint8_t lx, uint8_t ly)
{
    if ((buttons & CROSS) && !(s->held & CROSS)) ++s->presses;
    s->held = buttons;
    s->lx = lx;
    s->ly = ly;
    ++s->frames;
}

static inline void box(uint32_t *pixels, unsigned x, unsigned y, unsigned w,
                       unsigned h, uint32_t color)
{
    for (unsigned dy = 0; dy < h; ++dy)
        for (unsigned dx = 0; dx < w; ++dx)
            pixels[(size_t)(y + dy) * STRIDE + x + dx] = color;
}

static inline void paint(uint32_t *pixels, const struct witness *s)
{
    /* Fill visible pixels only; stride padding is neither rendered nor touched. */
    box(pixels, 0, 0, WIDTH, HEIGHT, PIXEL(16, 24, 32));
    box(pixels, 4, 4, 56, 24, PIXEL(244, 24, 32));             /* upper left */
    box(pixels, 448, 4, 24, 56, PIXEL(24, 224, 40));           /* upper right */
    box(pixels, 4, 220, 40, 48, PIXEL(32, 80, 248));           /* lower left */
    box(pixels, 404, 248, 68, 20, PIXEL(255, 226, 24));        /* lower right */

    /* Slow bead advances every 8 vblanks; binary counters retain during menu pause. */
    box(pixels, 84 + ((s->frames / 8) % 38) * 8, 42, 6, 8, PIXEL(240, 240, 245));
    for (unsigned i = 0; i < 12; ++i)
        box(pixels, 156 + 14 * i, 62, 10, 10,
            s->frames & (1u << i) ? PIXEL(245, 245, 245) : PIXEL(48, 65, 82));
    for (unsigned i = 0; i < 8; ++i)
        box(pixels, 184 + 14 * i, 218, 10, 10,
            s->presses & (1u << i) ? PIXEL(251, 149, 20) : PIXEL(48, 65, 82));

    for (unsigned i = 0; i < 6; ++i)
        box(pixels, 69 + 60 * i, 101, 36, 20,
            s->held & (1u << i) ? PIXEL(14, 249, 231) : PIXEL(48, 65, 82));
    box(pixels, 171, 128, 138, 82, PIXEL(32, 47, 62));
    box(pixels, 176 + s->lx / 2u, 132 + (s->ly * 73u) / 255u,
        5, 5, PIXEL(250, 80, 156));
}
#endif
