/* SPDX-License-Identifier: MIT
 * Cross-arch CPU-only verification, not an EGL implementation. */
#include "readback.h"
#include "owned_pair_api.h"
#include <stdlib.h>
#include <stdio.h>
#include <string.h>
static int FW=PEEL_DUO_W,FH=PEEL_DUO_H;
#include "official-screen-rect.inc"
#define ASSERT(x) do { if (!(x)) { fprintf(stderr,"line %d\n",__LINE__); return 79; } } while (0)
static unsigned r(unsigned x,unsigned y) {return (x+3*y)&255;}
static unsigned g(unsigned x,unsigned y) {return (5*x+y)&255;}
static unsigned b(unsigned x,unsigned y) {return (7*x+11*y)&255;}
int main(int argc,char **argv) {
    if (argc!=2 || strcmp(argv[1],"--rom-free-readback-fixture")) return 78;
    struct peel_rect p[2], bad[2];
    for (int s=0;s<2;++s) screen_rect(s,&p[s].x,&p[s].y,&p[s].w,&p[s].h);
    ASSERT(peel_duo_rects_valid(p));
    void *memory=malloc(duo_pair_bytes());
    uint8_t *rgba=malloc(PEEL_DUO_RGBA_BYTES);
    uint32_t *top=malloc(PEEL_TOP_COUNT*sizeof *top),*bottom=malloc(PEEL_BOTTOM_COUNT*sizeof *bottom);
    ASSERT(memory && rgba && top && bottom);
    struct duo_ring *q=duo_pair_new(memory,duo_pair_bytes());
    ASSERT(q);
    for (unsigned gy=0;gy<PEEL_DUO_H;++gy) for (unsigned x=0;x<PEEL_DUO_W;++x) {
        unsigned y=PEEL_DUO_H-1-gy;
        uint8_t *dest=rgba+4*(gy*PEEL_DUO_W+x);
        dest[0]=r(x,y);dest[1]=g(x,y);dest[2]=b(x,y);dest[3]=0xff;
    }
    uint64_t seq=0;
    for (int s=0;s<2;++s) {
        memcpy(bad,p,sizeof bad);bad[s].y++;
        ASSERT(!peel_duo_submit_readback(q,bad,rgba,PEEL_DUO_RGBA_BYTES,1));
    }
    ASSERT(!peel_duo_submit_readback(q,p,NULL,PEEL_DUO_RGBA_BYTES,1));
    ASSERT(!peel_duo_submit_readback(q,p,rgba,PEEL_DUO_RGBA_BYTES-1,1));
    ASSERT(!peel_duo_submit_readback(q,p,rgba,PEEL_DUO_RGBA_BYTES,0));
    ASSERT(!duo_pair_copy(q,&seq,0,top,PEEL_TOP_COUNT,bottom,PEEL_BOTTOM_COUNT));
    for (unsigned i=1;i<=3;++i) ASSERT(peel_duo_submit_readback(q,p,rgba,PEEL_DUO_RGBA_BYTES,i));
    ASSERT(!peel_duo_submit_readback(q,p,rgba,PEEL_DUO_RGBA_BYTES,4));
    ASSERT(duo_pair_copy(q,&seq,0,top,PEEL_TOP_COUNT,bottom,PEEL_BOTTOM_COUNT));
    ASSERT(seq==3 && !duo_pair_copy(q,&seq,0,top,PEEL_TOP_COUNT,bottom,PEEL_BOTTOM_COUNT));
    for (int s=0;s<2;++s) for (int row=0;row<p[s].h;++row) for (int col=0;col<p[s].w;++col) {
        unsigned x=p[s].x+col,y=p[s].y+row;
        ASSERT((s?bottom:top)[row*p[s].w+col]==((r(x,y)<<16)|(g(x,y)<<8)|b(x,y)));
    }
    ASSERT(peel_duo_submit_readback(q,p,rgba,PEEL_DUO_RGBA_BYTES,4));
    ASSERT(duo_pair_copy(q,&seq,0,top,PEEL_TOP_COUNT,bottom,PEEL_BOTTOM_COUNT) && seq==4);
    free(memory);free(rgba);free(top);free(bottom);
    puts("PEEL030_READBACK_FIXTURE_OK exact_rects=2 pixels=172800 geometry=reject alpha=stripped saturation=drop reuse=ok egl=no");
    return 0;
}
