/* SPDX-License-Identifier: MIT */
#include "offscreen_pair.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>

#define PHYSICAL ((VkPhysicalDevice)(uintptr_t)1)
#define DEVICE ((VkDevice)(uintptr_t)2)
#define GBM ((struct gbm_device *)(uintptr_t)3)
#define MODIFIER UINT64_C(17)
#define FD 34

static char sequence[20];
static unsigned pos;
static int fail;
static void log_event(char name)
{
    assert(pos+1 < sizeof(sequence));
    sequence[pos++] = name;
    sequence[pos] = '\0';
}

void vkGetPhysicalDeviceQueueFamilyProperties(VkPhysicalDevice p, uint32_t *n,
                                              VkQueueFamilyProperties *q)
{
    assert(p == PHYSICAL && n);
    if (!q) *n = fail == 1 ? 33 : 2;
    else {
        assert(*n == 2);
        q[0] = (VkQueueFamilyProperties){.queueCount=2,.queueFlags=VK_QUEUE_TRANSFER_BIT};
        q[1] = (VkQueueFamilyProperties){.queueCount=fail == 2 ? 0 : 1,.queueFlags=VK_QUEUE_GRAPHICS_BIT};
    }
}

VkResult vkCreateDevice(VkPhysicalDevice p, const VkDeviceCreateInfo *c,
                        const VkAllocationCallbacks *cb, VkDevice *d)
{
    assert(p == PHYSICAL && !cb && c->queueCreateInfoCount == 1 &&
           c->pQueueCreateInfos[0].queueFamilyIndex == 1 &&
           c->enabledExtensionCount == 1 && !strcmp(c->ppEnabledExtensionNames[0],"fixture"));
    log_event('D');
    if (fail == 3) return VK_ERROR_INITIALIZATION_FAILED;
    *d = DEVICE;
    return VK_SUCCESS;
}
void vkDestroyDevice(VkDevice d, const VkAllocationCallbacks *cb)
{ assert(d == DEVICE && !cb); log_event('d'); }

struct gbm_device *gbm_create_device(int fd)
{ assert(fd == FD); log_event('G'); return fail == 4 ? NULL : GBM; }
void gbm_device_destroy(struct gbm_device *g)
{ assert(g == GBM); log_event('g'); }

enum duo_import_status duo_try_offscreen_import(struct gbm_device *g,
    VkPhysicalDevice p, VkDevice d, unsigned w, unsigned h, uint64_t m,
    struct duo_imported_buffer *out)
{
    assert(g == GBM && p == PHYSICAL && d == DEVICE && m == MODIFIER &&
           !out->image && !out->bo);
    const int top = w == 1080 && h == 1920;
    assert(top || (w == 1280 && h == 960));
    log_event(top ? 'T' : 'B');
    if (fail == (top ? 5 : 6)) return DUO_IMPORT_BIND;
    out->stride = w * 4;
    out->image = (VkImage)(uintptr_t)(top ? 10 : 11);
    return DUO_IMPORT_OK;
}
void duo_release_unused_import(VkDevice d, struct duo_imported_buffer *buf)
{
    assert(d == DEVICE);
    if (buf->image) {
        log_event(buf->image == (VkImage)(uintptr_t)10 ? 't' : 'b');
        *buf = (struct duo_imported_buffer){0};
    }
}
static void expect(int mode, const char *order)
{
    static const char *const exts[] = {"fixture"};
    fail = mode;
    pos = 0;
    sequence[0] = '\0';
    assert(duo_probe_offscreen_pair(FD,PHYSICAL,MODIFIER,exts,1) == !mode);
    assert(!strcmp(sequence,order));
}
int main(void)
{
    expect(0,"DGTBbtgd");
    expect(1,"");
    expect(2,"");
    expect(3,"D");
    expect(4,"DGd");
    expect(5,"DGTgd");
    expect(6,"DGTBtgd");
    puts("off-screen pair fixture: 7 cases, both exact extents and reverse cleanup verified");
    return 0;
}
