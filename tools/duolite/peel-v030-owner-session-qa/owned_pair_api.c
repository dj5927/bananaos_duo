/* SPDX-License-Identifier: MIT */
#include "owned_pair_api.h"
#include "owned_pair.h"
#include <string.h>
_Static_assert((int)PEEL_TOP_COUNT==(int)TOP_PIXELS,"top frame dimensions");
_Static_assert((int)PEEL_BOTTOM_COUNT==(int)BOTTOM_PIXELS,"bottom frame dimensions");
size_t duo_pair_bytes(void) { return sizeof(struct duo_ring); }
struct duo_ring *duo_pair_new(void *shared,size_t length) {
    if(!shared || length!=duo_pair_bytes() || (uintptr_t)shared%_Alignof(struct duo_ring)) return NULL;
    struct duo_ring *r=shared;
    duo_init(r);
    return r;
}
int duo_pair_begin(struct duo_ring *r,struct duo_pair_frame *view) {
    if (!r || !view) return 0;
    *view=(struct duo_pair_frame){0};
    struct duo_frame *s=duo_begin(r);
    if (!s) return 0;
    *view=(struct duo_pair_frame){s->top,s->bottom,s};
    return 1;
}
void duo_pair_publish(struct duo_pair_frame *f,uint64_t generation) {
    if (!f || !f->handle) return;
    if(generation) duo_publish(f->handle,generation);
    else duo_release(f->handle);
    *f=(struct duo_pair_frame){0};
}
static int overlap(const void *a,size_t an,const void *b,size_t bn) {
    const uintptr_t x=(uintptr_t)a, y=(uintptr_t)b;
    return x<y ? y-x<an : x-y<bn;
}
int duo_pair_copy(struct duo_ring *r,uint64_t *last,int stopping,uint32_t *top,size_t nt,uint32_t *bottom,size_t nb) {
    if(!r || !last || !top || !bottom || nt!=TOP_PIXELS || nb!=BOTTOM_PIXELS) return 0;
    if(overlap(top,nt*sizeof(*top),bottom,nb*sizeof(*bottom)) ||
       overlap(top,nt*sizeof(*top),r,sizeof *r) || overlap(bottom,nb*sizeof(*bottom),r,sizeof *r)) return 0;
    struct duo_owner o={*last,stopping};
    struct duo_frame *s=duo_latest(r,&o);
    if(!s) return 0;
    memcpy(top,s->top,sizeof s->top);
    memcpy(bottom,s->bottom,sizeof s->bottom);
    duo_copied(&o,s);
    *last=o.last_copied;
    return 1;
}
