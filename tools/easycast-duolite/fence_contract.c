/* SPDX-License-Identifier: MIT */
#include "fence_contract.h"

void duo_fence_init(struct duo_fence_pair *pair)
{
    if (pair)
        *pair = (struct duo_fence_pair){ .ready = {-1, -1}, .retire = {-1, -1} };
}

int duo_take_ready(struct duo_fence_pair *pair, int top, int bottom)
{
    if (!pair || pair->quarantined || top < 0 || bottom < 0 || top == bottom ||
        pair->ready[0] >= 0 || pair->ready[1] >= 0 ||
        pair->retire[0] >= 0 || pair->retire[1] >= 0)
        return 0;
    pair->ready[0] = top;
    pair->ready[1] = bottom;
    return 1;
}

static int is_borrowed(const struct duo_fence_pair *pair, int fd)
{
    return fd < 0 || fd == pair->ready[0] || fd == pair->ready[1];
}

enum duo_sync_result duo_present_ready(struct duo_fence_pair *pair,
                                       const struct duo_fence_ops *ops)
{
    if (!pair || !ops || !ops->present || !ops->close_fd)
        return DUO_SYNC_INVALID;
    if (pair->quarantined)
        return DUO_SYNC_QUARANTINED;
    if (pair->ready[0] < 0 || pair->ready[1] < 0 ||
        pair->retire[0] >= 0 || pair->retire[1] >= 0)
        return DUO_SYNC_INVALID;

    int output[2] = {-1, -1};
    const int rc = ops->present(ops->userdata, pair->ready, output);
    if (rc != 0) {
        /* Kernel did not accept the buffers. Retain both producer fences:
         * a caller can retry without freeing a buffer the GPU may still use. */
        if (!is_borrowed(pair, output[0]))
            ops->close_fd(ops->userdata, output[0]);
        if (!is_borrowed(pair, output[1]) && output[1] != output[0])
            ops->close_fd(ops->userdata, output[1]);
        return DUO_SYNC_RETRY;
    }

    /* An accepted ioctl may have changed two live buffer lifetimes. A
     * contract violation cannot be treated as a no-op or safely retried. */
    const int usable0 = !is_borrowed(pair, output[0]);
    const int usable1 = !is_borrowed(pair, output[1]) && output[1] != output[0];
    pair->retire[0] = usable0 ? output[0] : -1;
    pair->retire[1] = usable1 ? output[1] : -1;
    ops->close_fd(ops->userdata, pair->ready[0]);
    ops->close_fd(ops->userdata, pair->ready[1]);
    pair->ready[0] = pair->ready[1] = -1;
    if (!usable0 || !usable1) {
        /* Preserve any valid output and quarantine the route until the
         * owner explicitly recovers it; no future buffers may be queued. */
        pair->quarantined = 1;
        return DUO_SYNC_QUARANTINED;
    }
    return DUO_SYNC_ACCEPTED;
}

int duo_import_old(struct duo_fence_pair *pair, const struct duo_fence_ops *ops,
                   unsigned panel)
{
    if (!pair || !ops || !ops->import_retirement || pair->quarantined ||
        panel >= 2 || pair->retire[panel] < 0)
        return 0;

    /* Vulkan owns the fd only after import succeeds. The waiting semaphore
     * is then attached to the queued reuse of the old framebuffer. */
    if (!ops->import_retirement(ops->userdata, panel, pair->retire[panel]))
        return 0;
    pair->retire[panel] = -1;
    return 1;
}
