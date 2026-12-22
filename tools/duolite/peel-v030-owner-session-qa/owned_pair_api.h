/* SPDX-License-Identifier: MIT */
#ifndef PEEL_OWNED_PAIR_API_H
#define PEEL_OWNED_PAIR_API_H
#include <stdint.h>
#include <stddef.h>
#ifdef __cplusplus
extern "C" {
#endif
enum { PEEL_TOP_COUNT=400*240, PEEL_BOTTOM_COUNT=320*240 };
struct duo_ring;
struct duo_pair_frame { uint32_t *top, *bottom; void *handle; };
size_t duo_pair_bytes(void);
struct duo_ring *duo_pair_new(void *shared,size_t length);
int duo_pair_begin(struct duo_ring *,struct duo_pair_frame *);
void duo_pair_publish(struct duo_pair_frame *,uint64_t generation);
/* Takes only caller-owned XRGB surfaces with exact length. Copy completes
 * before freeing the ring slot; no lifetime dependency on KMS/DMA follows. */
int duo_pair_copy(struct duo_ring *, uint64_t *last_copied, int stopping,
                  uint32_t *top, size_t top_count,
                  uint32_t *bottom, size_t bottom_count);
#ifdef __cplusplus
}
#endif
#endif
