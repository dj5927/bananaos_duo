/* SPDX-License-Identifier: MIT */
/* Only fake Vulkan/FD stubs are linked. No GPU is contacted. */
#include "queue_sync.h"
#include <assert.h>
#include <fcntl.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

#define DEVICE ((VkDevice)(uintptr_t)0x9110)
#define QUEUE ((VkQueue)(uintptr_t)0x9120)
#define SIGNAL ((VkSemaphore)(uintptr_t)0x9130)
#define FENCE ((VkFence)(uintptr_t)0x9140)
#define COMMAND ((VkCommandBuffer)(uintptr_t)0x9150)
#define COMMAND2 ((VkCommandBuffer)(uintptr_t)0x9160)
#define FD 53
static int pending, submitted, exported, sem_live, fence_live, first_destroy, closes;
static int bad_setup, bad_submit, bad_export, already_done, no_cloexec, lost, with_command;
static int created_fences, destroyed_fences;

int __wrap_fcntl(int fd,int option,...)
{
    assert(fd==FD && option==F_GETFD);
    return no_cloexec ? 0 : FD_CLOEXEC;
}
int __wrap_close(int fd)
{
    assert(fd==FD && !closes);
    ++closes;
    return 0;
}
static VkResult get_sync(VkDevice d,const VkSemaphoreGetFdInfoKHR *info,int *fd)
{
    assert(d==DEVICE && info->semaphore==SIGNAL && submitted==1 &&
           info->handleType==VK_EXTERNAL_SEMAPHORE_HANDLE_TYPE_SYNC_FD_BIT);
    ++exported;
    *fd = already_done ? -1 : FD;
    return bad_export ? VK_ERROR_OUT_OF_HOST_MEMORY : VK_SUCCESS;
}
PFN_vkVoidFunction vkGetDeviceProcAddr(VkDevice d,const char *n)
{
    assert(d==DEVICE && !strcmp(n,"vkGetSemaphoreFdKHR"));
    return (PFN_vkVoidFunction)get_sync;
}
VkResult vkCreateSemaphore(VkDevice d,const VkSemaphoreCreateInfo *info,
                           const VkAllocationCallbacks *a,VkSemaphore *s)
{
    const VkExportSemaphoreCreateInfo *export = info->pNext;
    assert(d==DEVICE && !a && !sem_live &&
           export->handleTypes==VK_EXTERNAL_SEMAPHORE_HANDLE_TYPE_SYNC_FD_BIT);
    *s=SIGNAL;
    sem_live=1;
    return VK_SUCCESS;
}
VkResult vkCreateFence(VkDevice d,const VkFenceCreateInfo *info,
                       const VkAllocationCallbacks *a,VkFence *f)
{
    assert(d==DEVICE && !a && info->flags==0 && !fence_live);
    ++created_fences;
    *f=FENCE; /* A failed output is ignored by adapter even if overwritten. */
    if (bad_setup) return VK_ERROR_OUT_OF_DEVICE_MEMORY;
    fence_live=1;
    return VK_SUCCESS;
}
VkResult vkQueueSubmit(VkQueue q,uint32_t n,const VkSubmitInfo *s,VkFence fence)
{
    assert(q==QUEUE && n==1 && fence==FENCE && s->signalSemaphoreCount==1 &&
           *s->pSignalSemaphores==SIGNAL && s->commandBufferCount==(unsigned)with_command);
    if (with_command) assert(*s->pCommandBuffers==COMMAND);
    if (with_command==2) assert(s->pCommandBuffers[1]==COMMAND2);
    if (bad_submit) return VK_ERROR_DEVICE_LOST;
    ++submitted;
    return VK_SUCCESS;
}
VkResult vkGetFenceStatus(VkDevice d,VkFence f)
{
    assert(d==DEVICE && f==FENCE && fence_live && sem_live);
    if (lost) return VK_ERROR_DEVICE_LOST;
    return pending ? VK_NOT_READY : VK_SUCCESS;
}
void vkDestroySemaphore(VkDevice d,VkSemaphore s,const VkAllocationCallbacks *a)
{
    assert(d==DEVICE && s==SIGNAL && !a && sem_live && !pending);
    first_destroy=1;
    sem_live=0;
}
void vkDestroyFence(VkDevice d,VkFence f,const VkAllocationCallbacks *a)
{
    assert(d==DEVICE && f==FENCE && !a && fence_live && first_destroy && !pending);
    fence_live=0;
    ++destroyed_fences;
}
static void reset(void)
{
    pending=submitted=exported=sem_live=fence_live=first_destroy=closes=0;
    bad_setup=bad_submit=bad_export=already_done=no_cloexec=lost=with_command=0;
    created_fences=destroyed_fences=0;
}
int main(void)
{
    struct duo_queue_ticket ticket={0};
    reset(); with_command=pending=1;
    assert(duo_queue_start(DEVICE,QUEUE,COMMAND,&ticket)==DUO_QUEUE_FD_READY);
    assert(duo_queue_try_drain(DEVICE,&ticket)==DUO_QUEUE_WAITING && !closes);
    assert(duo_queue_take_fd(&ticket)==FD && duo_queue_take_fd(&ticket)==-1);
    assert(duo_queue_start(DEVICE,QUEUE,COMMAND,&ticket)==DUO_QUEUE_BAD_ARGUMENT);
    pending=0;
    assert(duo_queue_try_drain(DEVICE,&ticket)==DUO_QUEUE_DONE && !closes);
    assert(!sem_live && !fence_live && exported==1 && created_fences==1 && destroyed_fences==1);

    /* In the real EndFrame the overlay is recorded before the main draw.
     * Keep that order and signal the engine's already-reset slot fence. */
    reset(); with_command=2; fence_live=pending=1;
    const VkCommandBuffer batch[]={COMMAND,COMMAND2}, duplicate[]={COMMAND,COMMAND};
    assert(duo_queue_start_frame(DEVICE,QUEUE,batch,3,FENCE,&ticket)==DUO_QUEUE_BAD_ARGUMENT);
    assert(duo_queue_start_frame(DEVICE,QUEUE,duplicate,2,FENCE,&ticket)==DUO_QUEUE_BAD_ARGUMENT);
    assert(!submitted && !created_fences && !destroyed_fences);
    assert(duo_queue_start_frame(DEVICE,QUEUE,batch,2,FENCE,&ticket)==DUO_QUEUE_FD_READY);
    assert(ticket.done==FENCE && !ticket.owns_done && !created_fences);
    assert(duo_queue_try_drain(DEVICE,&ticket)==DUO_QUEUE_WAITING);
    pending=0;
    assert(duo_queue_try_drain(DEVICE,&ticket)==DUO_QUEUE_DONE);
    assert(fence_live && !sem_live && !destroyed_fences && submitted==1);

    reset();
    assert(duo_queue_start(DEVICE,QUEUE,VK_NULL_HANDLE,&ticket)==DUO_QUEUE_FD_READY);
    assert(duo_queue_try_drain(DEVICE,&ticket)==DUO_QUEUE_DONE && closes==1);
    reset(); already_done=1;
    assert(duo_queue_start(DEVICE,QUEUE,VK_NULL_HANDLE,&ticket)==DUO_QUEUE_ALREADY_SIGNALED);
    assert(duo_queue_take_fd(&ticket)==-1);
    assert(duo_queue_try_drain(DEVICE,&ticket)==DUO_QUEUE_DONE && !closes);
    reset(); bad_export=1;
    assert(duo_queue_start(DEVICE,QUEUE,VK_NULL_HANDLE,&ticket)==DUO_QUEUE_EXPORT_FAILED);
    assert(duo_queue_try_drain(DEVICE,&ticket)==DUO_QUEUE_DONE && !closes);
    reset(); no_cloexec=1;
    assert(duo_queue_start(DEVICE,QUEUE,VK_NULL_HANDLE,&ticket)==DUO_QUEUE_EXPORT_FAILED);
    assert(closes==1 && duo_queue_try_drain(DEVICE,&ticket)==DUO_QUEUE_DONE && closes==1);
    reset(); bad_setup=1;
    assert(duo_queue_start(DEVICE,QUEUE,VK_NULL_HANDLE,&ticket)==DUO_QUEUE_SETUP_FAILED);
    assert(!submitted && !exported && !ticket.done && !ticket.signal && !fence_live && !sem_live);
    reset(); bad_submit=1;
    assert(duo_queue_start(DEVICE,QUEUE,VK_NULL_HANDLE,&ticket)==DUO_QUEUE_QUARANTINED);
    assert(duo_queue_try_drain(DEVICE,&ticket)==DUO_QUEUE_QUARANTINED && !exported);
    assert(ticket.quarantined && fence_live && sem_live && !closes);
    /* Separate fake process-lifetime example: reset handles only in the mock. */
    ticket=(struct duo_queue_ticket){0}; reset(); lost=1;
    assert(duo_queue_start(DEVICE,QUEUE,VK_NULL_HANDLE,&ticket)==DUO_QUEUE_FD_READY);
    assert(duo_queue_try_drain(DEVICE,&ticket)==DUO_QUEUE_QUARANTINED);
    assert(duo_queue_take_fd(&ticket)==-1 && ticket.owns_fd && !closes);
    puts("mock queue SYNC_FD: EndFrame order and borrowed fence lifetime, one-time transfer, -1 and quarantine verified");
    return 0;
}
