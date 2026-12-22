/* SPDX-License-Identifier: MIT
 * SPSC frames only: one trusted child renderer, one physical BananaUI owner.
 * Shared mapping must be initialized before handoff, disposed after child exit.
 */
#ifndef DUO_OWNED_PAIR_H
#define DUO_OWNED_PAIR_H
#include <limits.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stddef.h>
#if ATOMIC_INT_LOCK_FREE != 2 || UINT_MAX != UINT32_MAX
#error "owner frame protocol requires a lock-free 32-bit unsigned state"
#endif
enum { TOP_PIXELS=400*240, BOTTOM_PIXELS=320*240, SLOT_COUNT=3 };
enum { SLOT_FREE, SLOT_WRITE, SLOT_READY, SLOT_READ };
struct duo_frame {
    atomic_uint state;
    uint64_t sequence;                 /* protected by state ownership */
    uint32_t top[TOP_PIXELS], bottom[BOTTOM_PIXELS]; /* logical XRGB8888 */
};
struct duo_ring { struct duo_frame slots[SLOT_COUNT]; };
struct duo_owner {
    uint64_t last_copied;
    int stopping;
};
static inline void duo_init(struct duo_ring *r) {
    for (unsigned i=0;i<SLOT_COUNT;i++) atomic_init(&r->slots[i].state,SLOT_FREE);
}
static inline struct duo_frame *duo_begin(struct duo_ring *r) {
    for (unsigned i=0;i<SLOT_COUNT;i++) {
        struct duo_frame *s=&r->slots[i];
        unsigned expected=SLOT_FREE;
        if (atomic_compare_exchange_strong_explicit(&s->state,&expected,SLOT_WRITE,memory_order_acquire,memory_order_relaxed))
            return s;
    }
    return NULL; /* pressure is a dropped frame, never reuse live storage */
}
static inline void duo_publish(struct duo_frame *s, uint64_t seq) {
    s->sequence=seq;
    atomic_store_explicit(&s->state,SLOT_READY,memory_order_release);
}
static inline void duo_release(struct duo_frame *s) {
    atomic_store_explicit(&s->state,SLOT_FREE,memory_order_release);
}
static inline struct duo_frame *duo_latest(struct duo_ring *r,const struct duo_owner *o) {
    if(o->stopping) return NULL;
    struct duo_frame *best=NULL;
    for(unsigned i=0;i<SLOT_COUNT;i++) {
        struct duo_frame *s=&r->slots[i];
        unsigned expected=SLOT_READY;
        if(!atomic_compare_exchange_strong_explicit(&s->state,&expected,SLOT_READ,memory_order_acquire,memory_order_relaxed)) continue;
        if(s->sequence<=o->last_copied || (best && s->sequence<=best->sequence)) duo_release(s);
        else {
            if(best) duo_release(best);
            best=s;
        }
    }
    return best;
}
/* Only after both inputs have been copied into owner's own scanout buffers.
 * Do not free a mapped frame while DMA still reads it; no zero-copy assumption.
 */
static inline void duo_copied(struct duo_owner *o,struct duo_frame *f) {
    o->last_copied=f->sequence;
    duo_release(f);
}
struct duo_touch { uint16_t x,y; int down; };
/* Owner's coordinates are already normalized to physical DP-1 pixels.
 * Non-lower touches, stale topology, and button-up do not become pen input.
 * Always deliver a release (down=0) to the game if touch stops or is rejected.
 */
static inline struct duo_touch duo_owner_touch(const struct duo_owner *o,int lower,int down,int x,int y) {
    struct duo_touch t={0};
    if(o->stopping || !lower || !down || x<0 || x>=1280 || y<0 || y>=960) return t;
    t.x=(uint16_t)((unsigned)x*32767/1279);
    t.y=(uint16_t)((unsigned)y*32767/959);
    t.down=1;
    return t;
}
#endif
