// SPDX-License-Identifier: 0BSD
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include "pattern.h"

static uint32_t frame[STRIDE * HEIGHT];

int main(void)
{
    struct witness w = { .lx = 128, .ly = 128 };
    memset(frame, 0x4d, sizeof(frame));
    paint(frame, &w);
    assert(frame[4 * STRIDE + 4] == PIXEL(244, 24, 32));
    assert(frame[4 * STRIDE + 448] == PIXEL(24, 224, 40));
    assert(frame[220 * STRIDE + 4] == PIXEL(32, 80, 248));
    assert(frame[248 * STRIDE + 404] == PIXEL(255, 226, 24));
    assert(frame[42 * STRIDE + 84] == PIXEL(240, 240, 245));
    assert(frame[62 * STRIDE + 156] == PIXEL(48, 65, 82));
    assert(frame[101 * STRIDE + 309] == PIXEL(48, 65, 82));

    advance(&w, CROSS | RIGHT, 255, 255);
    assert(w.presses == 1 && w.frames == 1);
    paint(frame, &w);
    assert(frame[101 * STRIDE + 129] == PIXEL(14, 249, 231));
    assert(frame[101 * STRIDE + 309] == PIXEL(14, 249, 231));
    assert(frame[62 * STRIDE + 156] == PIXEL(245, 245, 245));
    assert(frame[218 * STRIDE + 184] == PIXEL(251, 149, 20));
    assert(frame[205 * STRIDE + 303] == PIXEL(250, 80, 156));
    advance(&w, CROSS, 128, 128);
    assert(w.presses == 1);
    advance(&w, 0, 0, 0);
    paint(frame, &w);
    assert(frame[101 * STRIDE + 309] == PIXEL(48, 65, 82));
    assert(frame[132 * STRIDE + 176] == PIXEL(250, 80, 156));
    advance(&w, CROSS | CIRCLE, 128, 128);
    assert(w.presses == 2);
    while (w.frames < 8) advance(&w, 0, 128, 128);
    paint(frame, &w);
    assert(frame[42 * STRIDE + 92] == PIXEL(240, 240, 245));
    assert(frame[42 * STRIDE + 84] == PIXEL(16, 24, 32));
    assert(frame[218 * STRIDE + 184] == PIXEL(48, 65, 82));
    assert(frame[218 * STRIDE + 198] == PIXEL(251, 149, 20));
    while (w.frames < FRAME_LIMIT) advance(&w, 0, 128, 128);
    paint(frame, &w);
    assert(w.frames == 2700);
    for (unsigned y = 0; y < HEIGHT; ++y)
        for (unsigned x = WIDTH; x < STRIDE; ++x)
            assert(frame[y * STRIDE + x] == UINT32_C(0x4d4d4d4d));
    puts("PASS: 4 corners, frame tick/bead, input held/release, CROSS edges, analog bounds and stride");
}
