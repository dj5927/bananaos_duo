/* SPDX-License-Identifier: MIT */
#define _POSIX_C_SOURCE 200809L
#include "queue_sync.h"
#include <fcntl.h>
#include <unistd.h>

enum duo_queue_result duo_queue_start_frame(VkDevice device, VkQueue queue,
                                            const VkCommandBuffer *commands,
                                            uint32_t count, VkFence owner_reset_fence,
                                            struct duo_queue_ticket *ticket)
{
    if (!device || !queue || !ticket || ticket->done || ticket->signal ||
        ticket->owns_fd || ticket->quarantined || count > 2 || (!!commands != !!count) ||
        (count && !commands[0]) ||
        (count == 2 && (!commands[1] || commands[0] == commands[1])))
        return DUO_QUEUE_BAD_ARGUMENT;

    PFN_vkGetSemaphoreFdKHR get_sync =
        (PFN_vkGetSemaphoreFdKHR)vkGetDeviceProcAddr(device, "vkGetSemaphoreFdKHR");
    if (!get_sync)
        return DUO_QUEUE_SETUP_FAILED;
    const VkExportSemaphoreCreateInfo export = {
        .sType = VK_STRUCTURE_TYPE_EXPORT_SEMAPHORE_CREATE_INFO,
        .handleTypes = VK_EXTERNAL_SEMAPHORE_HANDLE_TYPE_SYNC_FD_BIT
    };
    const VkSemaphoreCreateInfo sem_info = {
        .sType = VK_STRUCTURE_TYPE_SEMAPHORE_CREATE_INFO, .pNext = &export
    };
    const VkFenceCreateInfo fence_info = {.sType = VK_STRUCTURE_TYPE_FENCE_CREATE_INFO};
    VkSemaphore signal = VK_NULL_HANDLE;
    VkFence done = owner_reset_fence;
    if (vkCreateSemaphore(device, &sem_info, NULL, &signal) != VK_SUCCESS || !signal)
        return DUO_QUEUE_SETUP_FAILED;
    if (!done && (vkCreateFence(device, &fence_info, NULL, &done) != VK_SUCCESS || !done)) {
        vkDestroySemaphore(device, signal, NULL);
        return DUO_QUEUE_SETUP_FAILED;
    }

    *ticket = (struct duo_queue_ticket){.done=done, .signal=signal,
                                       .sync_fd=-1, .owns_done=!owner_reset_fence};
    const VkSubmitInfo submit = {
        .sType = VK_STRUCTURE_TYPE_SUBMIT_INFO,
        .commandBufferCount = count,
        .pCommandBuffers = commands,
        .signalSemaphoreCount = 1,
        .pSignalSemaphores = &signal
    };
    /* Pending signal must have been submitted before SYNC_FD export. */
    if (vkQueueSubmit(queue, 1, &submit, done) != VK_SUCCESS) {
        ticket->quarantined = 1;
        return DUO_QUEUE_QUARANTINED;
    }
    const VkSemaphoreGetFdInfoKHR request = {
        .sType = VK_STRUCTURE_TYPE_SEMAPHORE_GET_FD_INFO_KHR,
        .semaphore = signal, .handleType = VK_EXTERNAL_SEMAPHORE_HANDLE_TYPE_SYNC_FD_BIT
    };
    int exported = -1;
    if (get_sync(device,&request,&exported) != VK_SUCCESS)
        return DUO_QUEUE_EXPORT_FAILED;
    if (exported == -1)
        return DUO_QUEUE_ALREADY_SIGNALED;
    if (exported < 0)
        return DUO_QUEUE_EXPORT_FAILED;
    const int flags = fcntl(exported, F_GETFD);
    if (flags < 0 || !(flags & FD_CLOEXEC)) {
        close(exported);
        return DUO_QUEUE_EXPORT_FAILED;
    }
    ticket->sync_fd = exported;
    ticket->owns_fd = 1;
    return DUO_QUEUE_FD_READY;
}

enum duo_queue_result duo_queue_start(VkDevice device, VkQueue queue,
                                      VkCommandBuffer command,
                                      struct duo_queue_ticket *ticket)
{
    return duo_queue_start_frame(device,queue,command ? &command : NULL,
                                 command ? 1u : 0u,VK_NULL_HANDLE,ticket);
}

int duo_queue_take_fd(struct duo_queue_ticket *ticket)
{
    if (!ticket || !ticket->owns_fd || ticket->quarantined || ticket->sync_fd < 0)
        return -1;
    const int fd = ticket->sync_fd;
    ticket->sync_fd = -1;
    ticket->owns_fd = 0;
    return fd;
}

enum duo_queue_result duo_queue_try_drain(VkDevice device, struct duo_queue_ticket *ticket)
{
    if (!device || !ticket || !ticket->done || !ticket->signal)
        return DUO_QUEUE_BAD_ARGUMENT;
    if (ticket->quarantined)
        return DUO_QUEUE_QUARANTINED;
    const VkResult rc = vkGetFenceStatus(device,ticket->done);
    if (rc == VK_NOT_READY)
        return DUO_QUEUE_WAITING;
    if (rc != VK_SUCCESS) {
        ticket->quarantined = 1;
        return DUO_QUEUE_QUARANTINED;
    }
    if (ticket->owns_fd)
        close(ticket->sync_fd);
    vkDestroySemaphore(device,ticket->signal,NULL);
    if (ticket->owns_done)
        vkDestroyFence(device,ticket->done,NULL);
    *ticket = (struct duo_queue_ticket){.sync_fd=-1};
    return DUO_QUEUE_DONE;
}
