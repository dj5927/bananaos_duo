/* SPDX-License-Identifier: MIT */
#ifndef EASYCAST_DUO_FENCE_CONTRACT_H
#define EASYCAST_DUO_FENCE_CONTRACT_H

/* One paired presentation transaction, serialized by its owner. This module
 * doesn't call Vulkan/DRM or close any descriptor except via injected ops. */
#ifdef __cplusplus
extern "C" {
#endif

enum duo_sync_result {
    DUO_SYNC_ACCEPTED = 0,
    DUO_SYNC_RETRY = 1,
    DUO_SYNC_INVALID = 2,
    DUO_SYNC_QUARANTINED = 3
};
struct duo_fence_pair {
    int ready[2];
    int retire[2];
    int quarantined;
};
struct duo_fence_ops {
    void *userdata;
    /* Atomic commit borrows (does not close) both producer sync_fds.
     * Successful commit associates each returned out fence with the OLD
     * displayed buffer, never the just-submitted buffer. */
    int (*present)(void *userdata, const int producer[2], int displayed_old[2]);
    /* Return true only if Vulkan actually consumed this sync_fd. */
    int (*import_retirement)(void *userdata, unsigned panel, int fd);
    void (*close_fd)(void *userdata, int fd);
};

void duo_fence_init(struct duo_fence_pair *pair);
/* On success the pair owns the two producer descriptors; on failure caller
 * still owns them. -1 (including already signaled sync_file export) is not a
 * usable qualification fence; there is no implicit-sync workaround here. */
int duo_take_ready(struct duo_fence_pair *pair, int top, int bottom);
enum duo_sync_result duo_present_ready(struct duo_fence_pair *pair,
                                       const struct duo_fence_ops *ops);
int duo_import_old(struct duo_fence_pair *pair, const struct duo_fence_ops *ops,
                   unsigned panel);

#ifdef __cplusplus
}
#endif

#endif
