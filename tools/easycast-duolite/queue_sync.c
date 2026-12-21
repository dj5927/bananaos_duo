/* SPDX-License-Identifier: MIT */
#define _POSIX_C_SOURCE 200809L
#include "queue_sync.h"
#include <fcntl.h>
#include <unistd.h>

enum duo_queue_result duo_queue_start(VkDevice device, VkQueue queue,
                                      VkCommandBuffer command,
                                      struct duo_queue_ticket *ticket)
{
    if (!device || !queue || !ticket || ticket->done || ticket->signal ||
        ticket->owns_fd || ticket->quarantined)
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
    VkFence done = VK_NULL_HANDLE;
    if (vkCreateSemaphore(device, &sem_info, NULL, &signal) != VK_SUCCESS || !signal)
        return DUO_QUEUE_SETUP_FAILED;
    if (vkCreateFence(device, &fence_info, NULL, &done) != VK_SUCCESS || !done) {
        vkDestroySemaphore(device, signal, NULL);
        return DUO_QUEUE_SETUP_FAILED;
    }

    *ticket = (struct duo_queue_ticket){.done=done, .signal=signal, .sync_fd=-1};
    const VkSubmitInfo submit = {
        .sType = VK_STRUCTURE_TYPE_SUBMIT_INFO,
        .commandBufferCount = command ? 1u : 0u,
        .pCommandBuffers = command ? &command : NULL,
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
    vkDestroyFence(device,ticket->done,NULL);
    *ticket = (struct duo_queue_ticket){.sync_fd=-1};
    return DUO_QUEUE_DONE;
}
