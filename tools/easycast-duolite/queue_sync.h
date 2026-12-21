/* SPDX-License-Identifier: MIT */
#ifndef EASYCAST_DUO_QUEUE_SYNC_H
#define EASYCAST_DUO_QUEUE_SYNC_H

#include <vulkan/vulkan.h>

#ifdef __cplusplus
extern "C" {
#endif

enum duo_queue_result {
    DUO_QUEUE_FD_READY,
    DUO_QUEUE_ALREADY_SIGNALED, /* Valid Vulkan -1 export, not a physical FD proof. */
    DUO_QUEUE_WAITING,
    DUO_QUEUE_DONE,
    DUO_QUEUE_BAD_ARGUMENT,
    DUO_QUEUE_SETUP_FAILED,
    DUO_QUEUE_EXPORT_FAILED,
    DUO_QUEUE_QUARANTINED
};

struct duo_queue_ticket {
    VkFence done;
    VkSemaphore signal;
    int sync_fd;
    int owns_fd;
    int owns_done;
    int quarantined;
};

/* Private future render-node-only GPU experiment, not a launcher. Supplied
 * queue must belong to a qualified native device with SYNC_FD export support;
 * caller serializes access and must retain any command buffer and its
 * resources until successfully drained. NULL command tests signal only. */
enum duo_queue_result duo_queue_start(VkDevice device, VkQueue queue,
                                      VkCommandBuffer command,
                                      struct duo_queue_ticket *ticket);

/* Exact EndFrame-shaped submission: at most overlay + main, in supplied
 * order. A caller-owned fence must represent that slot's new generation:
 * the caller has waited for old use to finish and reset it exactly once.
 * It remains caller-owned; this function never resets or destroys it.
 * VK_NULL_HANDLE requests a private fence as in duo_queue_start. */
enum duo_queue_result duo_queue_start_frame(VkDevice device, VkQueue queue,
                                            const VkCommandBuffer *commands,
                                            uint32_t count, VkFence owner_reset_fence,
                                            struct duo_queue_ticket *ticket);

/* Transfer a real usable exported fd once. Never translates -1 into a
 * fabricated fence. Return -1 if not available; caller owns success. */
int duo_queue_take_fd(struct duo_queue_ticket *ticket);

/* Strictly nonblocking cleanup: retain all objects until Vulkan reports
 * work has completed. On device error, the owner must recover/tear down
 * the device, not reuse resources or submit this ticket again. */
enum duo_queue_result duo_queue_try_drain(VkDevice device, struct duo_queue_ticket *ticket);

#ifdef __cplusplus
}
#endif

#endif
