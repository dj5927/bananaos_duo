/* SPDX-License-Identifier: MIT */
#ifndef PEEL_DUO_READBACK_H
#define PEEL_DUO_READBACK_H
#include <stddef.h>
#include <stdint.h>
enum { PEEL_DUO_W=400, PEEL_DUO_H=480, PEEL_DUO_RGBA_BYTES=PEEL_DUO_W*PEEL_DUO_H*4 };
struct duo_ring;
struct peel_rect { int x,y,w,h; };
int peel_duo_rects_valid(const struct peel_rect p[2]);
/* GL_RGBA/UNSIGNED_BYTE, tightly packed, bottom row first. Geometry other
 * than 1x canonical is rejected before reserving a slot. */
int peel_duo_submit_readback(struct duo_ring *ring, const struct peel_rect p[2],
    const uint8_t *rgba, size_t bytes, uint64_t sequence);
int peel_duo_offscreen_qatest(const struct peel_rect p[2]);
#endif
