/* SPDX-License-Identifier: MIT */
#include "readback.h"
#include "owned_pair_api.h"

int peel_duo_rects_valid(const struct peel_rect p[2]) {
    return p && p[0].x == 0 && p[0].y == 0 && p[0].w == 400 && p[0].h == 240 &&
        p[1].x == 40 && p[1].y == 240 && p[1].w == 320 && p[1].h == 240;
}
static void unpack(uint32_t *dst,const struct peel_rect *p,const uint8_t *rgba) {
    for (int y=0; y<p->h; ++y) {
        const uint8_t *src=rgba+4*((PEEL_DUO_H-1-(p->y+y))*PEEL_DUO_W+p->x);
        for (int x=0; x<p->w; ++x,src+=4)
            *dst++=((uint32_t)src[0]<<16)|((uint32_t)src[1]<<8)|src[2];
    }
}
int peel_duo_submit_readback(struct duo_ring *ring, const struct peel_rect p[2],
    const uint8_t *rgba, size_t bytes, uint64_t sequence) {
    struct duo_pair_frame pair;
    if (!rgba || bytes!=PEEL_DUO_RGBA_BYTES || !sequence || !peel_duo_rects_valid(p) ||
        !duo_pair_begin(ring,&pair)) return 0;
    unpack(pair.top,&p[0],rgba);
    unpack(pair.bottom,&p[1],rgba);
    duo_pair_publish(&pair,sequence);
    return 1;
}
