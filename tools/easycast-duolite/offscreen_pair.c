/* SPDX-License-Identifier: MIT */
#include "offscreen_pair.h"
#include <inttypes.h>
#include <stdio.h>

int duo_probe_offscreen_pair(int render_fd, VkPhysicalDevice physical, uint64_t modifier,
                             const char *const *extensions, uint32_t count)
{
    if (render_fd < 3 || !physical || !extensions || !count)
        return 0;
    VkQueueFamilyProperties families[32];
    uint32_t n = 0, index = UINT32_MAX;
    vkGetPhysicalDeviceQueueFamilyProperties(physical, &n, NULL);
    if (!n || n > 32)
        return 0;
    const uint32_t capacity = n;
    vkGetPhysicalDeviceQueueFamilyProperties(physical, &n, families);
    if (n > capacity)
        return 0;
    for (uint32_t i = 0; i < n; ++i)
        if (families[i].queueCount && (families[i].queueFlags & VK_QUEUE_GRAPHICS_BIT)) {
            index = i;
            break;
        }
    if (index == UINT32_MAX)
        return 0;
    const float priority = 1.0f;
    const VkDeviceQueueCreateInfo queue = {
        .sType = VK_STRUCTURE_TYPE_DEVICE_QUEUE_CREATE_INFO, .queueFamilyIndex = index,
        .queueCount = 1, .pQueuePriorities = &priority
    };
    const VkDeviceCreateInfo create = {
        .sType = VK_STRUCTURE_TYPE_DEVICE_CREATE_INFO, .queueCreateInfoCount = 1,
        .pQueueCreateInfos = &queue, .enabledExtensionCount = count,
        .ppEnabledExtensionNames = extensions
    };
    VkDevice device = VK_NULL_HANDLE;
    if (vkCreateDevice(physical, &create, NULL, &device) != VK_SUCCESS || !device)
        return 0;
    struct gbm_device *gbm = gbm_create_device(render_fd);
    if (!gbm) {
        vkDestroyDevice(device, NULL);
        return 0;
    }
    struct duo_imported_buffer top = {0}, bottom = {0};
    const enum duo_import_status t =
        duo_try_offscreen_import(gbm, physical, device, 1080, 1920, modifier, &top);
    enum duo_import_status b = DUO_IMPORT_ARGUMENT;
    if (t == DUO_IMPORT_OK)
        b = duo_try_offscreen_import(gbm, physical, device, 1280, 960, modifier, &bottom);
    const int ok = t == DUO_IMPORT_OK && b == DUO_IMPORT_OK;
    if (ok)
        printf("off-screen import bound both panels: modifier=0x%016" PRIx64
               " top=1080x1920 pitch=%u bottom=1280x960 pitch=%u\n",
               modifier, top.stride, bottom.stride);
    else if (t != DUO_IMPORT_OK)
        fprintf(stderr, "off-screen import: top failed (stage %d); bottom not attempted\n", (int)t);
    else
        fprintf(stderr, "off-screen import: bottom failed (stage %d)\n", (int)b);
    duo_release_unused_import(device, &bottom);
    duo_release_unused_import(device, &top);
    gbm_device_destroy(gbm);
    vkDestroyDevice(device, NULL);
    return ok;
}
