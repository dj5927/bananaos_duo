/* SPDX-License-Identifier: MIT */
#ifndef EASYCAST_DUO_OFFSCREEN_IMPORT_H
#define EASYCAST_DUO_OFFSCREEN_IMPORT_H

#include <gbm.h>
#include <vulkan/vulkan.h>

#ifdef __cplusplus
extern "C" {
#endif

enum duo_import_status {
    DUO_IMPORT_OK,
    DUO_IMPORT_ARGUMENT,
    DUO_IMPORT_SAME_RENDER_DEVICE,
    DUO_IMPORT_GBM_ALLOCATION,
    DUO_IMPORT_LAYOUT,
    DUO_IMPORT_DMA_FD,
    DUO_IMPORT_VK_IMAGE,
    DUO_IMPORT_MEMORY,
    DUO_IMPORT_BIND,
    DUO_IMPORT_UNSUPPORTED_VK_TUPLE
};

struct duo_imported_buffer {
    struct gbm_bo *bo;
    VkImage image;
    VkDeviceMemory memory;
    uint64_t modifier;
    uint32_t stride, offset;
};

/* Off-screen experiment only, no command submission and no display change.
 * Caller must use an empty result, a VK device created on the supplied
 * physical device with external memory/modifier extensions enabled, and
 * a prior validated one-plane ABGR8888 modifier for the intended MSM plane.
 * The actual GBM render identity and exact Vulkan import capability are checked
 * before allocation. No alternate device or modifier is tried.
 */
enum duo_import_status duo_try_offscreen_import(
    struct gbm_device *render_gbm, VkPhysicalDevice physical,
    VkDevice device, unsigned width, unsigned height, uint64_t modifier,
    struct duo_imported_buffer *result);

/* Only for an unused buffer, or after completion and display retirement
 * have both been independently proven by the transport owner. */
void duo_release_unused_import(VkDevice device, struct duo_imported_buffer *buffer);
int duo_import_layout_valid(unsigned width, unsigned height, unsigned pitch,
                            unsigned offset, uint64_t bytes, uint64_t required);
int duo_import_memory_index(uint32_t image_mask, uint32_t fd_mask,
                            const VkPhysicalDeviceMemoryProperties *properties);

#ifdef __cplusplus
}
#endif

#endif
