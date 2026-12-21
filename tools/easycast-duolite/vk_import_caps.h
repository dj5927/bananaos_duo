/* SPDX-License-Identifier: MIT */
#ifndef EASYCAST_DUO_VK_IMPORT_CAPS_H
#define EASYCAST_DUO_VK_IMPORT_CAPS_H
#include <drm_fourcc.h>
#include <vulkan/vulkan.h>

#define DUO_SCANOUT_VK_FORMAT VK_FORMAT_R8G8B8A8_UNORM
#define DUO_SCANOUT_IMPORT_USAGE (VK_IMAGE_USAGE_TRANSFER_DST_BIT | VK_IMAGE_USAGE_COLOR_ATTACHMENT_BIT)

/* Query only. Vulkan does not take dimensions here; compare reported limits.
 * Capability is necessary, but does not prove an actual GBM BO will bind. */
static inline int duo_query_scanout_import(VkPhysicalDevice p, uint64_t modifier,
                                           uint32_t width, uint32_t height)
{
    if (!p || !width || !height || modifier == DRM_FORMAT_MOD_INVALID)
        return 0;
    VkPhysicalDeviceImageDrmFormatModifierInfoEXT mod = {
        .sType = VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_IMAGE_DRM_FORMAT_MODIFIER_INFO_EXT,
        .drmFormatModifier = modifier, .sharingMode = VK_SHARING_MODE_EXCLUSIVE
    };
    VkPhysicalDeviceExternalImageFormatInfo external = {
        .sType = VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_EXTERNAL_IMAGE_FORMAT_INFO, .pNext = &mod,
        .handleType = VK_EXTERNAL_MEMORY_HANDLE_TYPE_DMA_BUF_BIT_EXT
    };
    VkPhysicalDeviceImageFormatInfo2 image = {
        .sType = VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_IMAGE_FORMAT_INFO_2, .pNext = &external,
        /* ABGR8888 uses R,G,B,A byte order in the little-endian DRM UAPI. */
        .format = DUO_SCANOUT_VK_FORMAT, .type = VK_IMAGE_TYPE_2D,
        .tiling = VK_IMAGE_TILING_DRM_FORMAT_MODIFIER_EXT,
        .usage = DUO_SCANOUT_IMPORT_USAGE
    };
    VkExternalImageFormatProperties external_properties = {
        .sType = VK_STRUCTURE_TYPE_EXTERNAL_IMAGE_FORMAT_PROPERTIES
    };
    VkImageFormatProperties2 properties = {
        .sType = VK_STRUCTURE_TYPE_IMAGE_FORMAT_PROPERTIES_2, .pNext = &external_properties
    };
    if (vkGetPhysicalDeviceImageFormatProperties2(p, &image, &properties) != VK_SUCCESS)
        return 0;
    VkExternalMemoryProperties memory = external_properties.externalMemoryProperties;
    return (memory.compatibleHandleTypes & external.handleType) &&
           (memory.externalMemoryFeatures & VK_EXTERNAL_MEMORY_FEATURE_IMPORTABLE_BIT) &&
           properties.imageFormatProperties.maxExtent.width >= width &&
           properties.imageFormatProperties.maxExtent.height >= height &&
           properties.imageFormatProperties.maxExtent.depth >= 1 &&
           properties.imageFormatProperties.maxMipLevels >= 1 &&
           properties.imageFormatProperties.maxArrayLayers >= 1 &&
           (properties.imageFormatProperties.sampleCounts & VK_SAMPLE_COUNT_1_BIT);
}

#endif
