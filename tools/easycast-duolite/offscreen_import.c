/* SPDX-License-Identifier: MIT */
#define _POSIX_C_SOURCE 200809L
#define _FILE_OFFSET_BITS 64
#include "offscreen_import.h"
#include "shared_format.h"
#include "vk_import_caps.h"

#include <fcntl.h>
#include <stdint.h>
#include <string.h>
#include <sys/stat.h>
#include <sys/sysmacros.h>
#include <unistd.h>
#include <xf86drm.h>

#define MAX_TEST_ALLOCATION (UINT64_C(128)*1024*1024)

static int native_extent(unsigned width, unsigned height)
{
    return (width == 1080 && height == 1920) || (width == 1280 && height == 960);
}

int duo_import_layout_valid(unsigned width, unsigned height, unsigned pitch,
                            unsigned offset, uint64_t bytes, uint64_t required)
{
    if (!native_extent(width, height) || pitch < width*4 ||
        bytes > MAX_TEST_ALLOCATION || !required || bytes < required ||
        offset >= bytes)
        return 0;
    return (uint64_t)pitch*height <= bytes-offset;
}

int duo_import_memory_index(uint32_t image_mask, uint32_t fd_mask,
                            const VkPhysicalDeviceMemoryProperties *properties)
{
    if (!properties || properties->memoryTypeCount > VK_MAX_MEMORY_TYPES)
        return -1;
    const uint32_t intersection = image_mask & fd_mask;
    int fallback = -1;
    for (uint32_t i = 0; i < properties->memoryTypeCount; ++i)
        if (intersection & (UINT32_C(1)<<i)) {
            const VkMemoryPropertyFlags flags = properties->memoryTypes[i].propertyFlags;
            if (flags & (VK_MEMORY_PROPERTY_LAZILY_ALLOCATED_BIT |
                         VK_MEMORY_PROPERTY_PROTECTED_BIT))
                continue;
            if (flags & VK_MEMORY_PROPERTY_DEVICE_LOCAL_BIT)
                return (int)i;
            if (fallback < 0)
                fallback = (int)i;
        }
    return fallback;
}

static int verify_render(struct gbm_device *gbm, VkPhysicalDevice physical)
{
    const int fd = gbm_device_get_fd(gbm);
    struct stat st;
    if (fd < 0 || fstat(fd, &st) || !S_ISCHR(st.st_mode) ||
        drmGetNodeTypeFromFd(fd) != DRM_NODE_RENDER)
        return 0;
    drmVersionPtr version = drmGetVersion(fd);
    if (!version)
        return 0;
    const int msm = version->name && !strcmp(version->name, "msm");
    drmFreeVersion(version);
    if (!msm)
        return 0;
    VkPhysicalDeviceDrmPropertiesEXT drm = {
        .sType = VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_DRM_PROPERTIES_EXT
    };
    VkPhysicalDeviceProperties2 props = {
        .sType = VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_PROPERTIES_2, .pNext = &drm
    };
    vkGetPhysicalDeviceProperties2(physical, &props);
    return props.properties.apiVersion >= VK_API_VERSION_1_1 && drm.hasRender &&
        drm.renderMajor == major(st.st_rdev) && drm.renderMinor == minor(st.st_rdev);
}

void duo_release_unused_import(VkDevice device, struct duo_imported_buffer *buffer)
{
    if (!device || !buffer)
        return;
    if (buffer->image)
        vkDestroyImage(device, buffer->image, NULL);
    if (buffer->memory)
        vkFreeMemory(device, buffer->memory, NULL);
    if (buffer->bo)
        gbm_bo_destroy(buffer->bo);
    *buffer = (struct duo_imported_buffer){0};
}

enum duo_import_status duo_try_offscreen_import(
    struct gbm_device *render_gbm, VkPhysicalDevice physical,
    VkDevice device, unsigned width, unsigned height, uint64_t modifier,
    struct duo_imported_buffer *result)
{
    if (!render_gbm || !physical || !device || !result || result->bo ||
        result->image || result->memory || !native_extent(width,height) ||
        modifier == DRM_FORMAT_MOD_INVALID)
        return DUO_IMPORT_ARGUMENT;
    if (!verify_render(render_gbm, physical))
        return DUO_IMPORT_SAME_RENDER_DEVICE;
    if (!duo_query_scanout_import(physical, modifier, width, height))
        return DUO_IMPORT_UNSUPPORTED_VK_TUPLE;

    enum duo_import_status status = DUO_IMPORT_GBM_ALLOCATION;
    struct duo_imported_buffer buf = {0};
    int dma = -1;
    buf.bo = gbm_bo_create_with_modifiers2(render_gbm, width, height, DUO_FOURCC,
                                           &modifier, 1,
                                           GBM_BO_USE_RENDERING | GBM_BO_USE_SCANOUT);
    if (!buf.bo)
        goto done;
    status = DUO_IMPORT_LAYOUT;
    if (gbm_bo_get_format(buf.bo) != DUO_FOURCC ||
        gbm_bo_get_modifier(buf.bo) != modifier ||
        gbm_bo_get_width(buf.bo) != width || gbm_bo_get_height(buf.bo) != height ||
        gbm_bo_get_plane_count(buf.bo) != 1)
        goto done;

    buf.modifier = modifier;
    buf.stride = gbm_bo_get_stride_for_plane(buf.bo, 0);
    buf.offset = gbm_bo_get_offset(buf.bo, 0);
    status = DUO_IMPORT_DMA_FD;
    dma = gbm_bo_get_fd_for_plane(buf.bo, 0);
    if (dma < 0)
        goto done;
    const int fd_flags = fcntl(dma, F_GETFD);
    if (fd_flags < 0 || !(fd_flags & FD_CLOEXEC))
        goto done;
    /* Kernel DMA-BUF permits SEEK_END/SEEK_SET solely for size discovery. */
    const off_t total = lseek(dma, 0, SEEK_END);
    if (total <= 0 || lseek(dma, 0, SEEK_SET) != 0 ||
        !duo_import_layout_valid(width,height,buf.stride,buf.offset,(uint64_t)total,1))
        goto done;

    const VkSubresourceLayout plane = {.offset = buf.offset, .rowPitch = buf.stride};
    const VkImageDrmFormatModifierExplicitCreateInfoEXT modifier_layout = {
        .sType = VK_STRUCTURE_TYPE_IMAGE_DRM_FORMAT_MODIFIER_EXPLICIT_CREATE_INFO_EXT,
        .drmFormatModifier = modifier, .drmFormatModifierPlaneCount = 1,
        .pPlaneLayouts = &plane
    };
    const VkExternalMemoryImageCreateInfo external_image = {
        .sType = VK_STRUCTURE_TYPE_EXTERNAL_MEMORY_IMAGE_CREATE_INFO,
        .pNext = &modifier_layout, .handleTypes = VK_EXTERNAL_MEMORY_HANDLE_TYPE_DMA_BUF_BIT_EXT
    };
    const VkImageCreateInfo image = {
        .sType = VK_STRUCTURE_TYPE_IMAGE_CREATE_INFO, .pNext = &external_image,
        .imageType = VK_IMAGE_TYPE_2D, .format = DUO_SCANOUT_VK_FORMAT,
        .extent = {width,height,1}, .mipLevels = 1, .arrayLayers = 1,
        .samples = VK_SAMPLE_COUNT_1_BIT, .tiling = VK_IMAGE_TILING_DRM_FORMAT_MODIFIER_EXT,
        .usage = DUO_SCANOUT_IMPORT_USAGE, .sharingMode = VK_SHARING_MODE_EXCLUSIVE,
        .initialLayout = VK_IMAGE_LAYOUT_UNDEFINED
    };
    status = DUO_IMPORT_VK_IMAGE;
    VkImage created = VK_NULL_HANDLE;
    if (vkCreateImage(device, &image, NULL, &created) != VK_SUCCESS || !created)
        goto done;
    buf.image = created;

    status = DUO_IMPORT_MEMORY;
    VkMemoryRequirements requirements;
    vkGetImageMemoryRequirements(device, buf.image, &requirements);
    if (!duo_import_layout_valid(width,height,buf.stride,buf.offset,
                                 (uint64_t)total,requirements.size))
        goto done;
    PFN_vkGetMemoryFdPropertiesKHR get_fd_properties =
        (PFN_vkGetMemoryFdPropertiesKHR)vkGetDeviceProcAddr(device,"vkGetMemoryFdPropertiesKHR");
    VkMemoryFdPropertiesKHR external = {.sType = VK_STRUCTURE_TYPE_MEMORY_FD_PROPERTIES_KHR};
    if (!get_fd_properties || get_fd_properties(device,
            VK_EXTERNAL_MEMORY_HANDLE_TYPE_DMA_BUF_BIT_EXT, dma, &external) != VK_SUCCESS)
        goto done;
    VkPhysicalDeviceMemoryProperties memory_types;
    vkGetPhysicalDeviceMemoryProperties(physical,&memory_types);
    const int index = duo_import_memory_index(requirements.memoryTypeBits,
                                               external.memoryTypeBits,&memory_types);
    if (index < 0)
        goto done;
    const VkMemoryDedicatedAllocateInfo dedicated = {
        .sType = VK_STRUCTURE_TYPE_MEMORY_DEDICATED_ALLOCATE_INFO, .image = buf.image
    };
    const VkImportMemoryFdInfoKHR import = {
        .sType = VK_STRUCTURE_TYPE_IMPORT_MEMORY_FD_INFO_KHR, .pNext = &dedicated,
        .handleType = VK_EXTERNAL_MEMORY_HANDLE_TYPE_DMA_BUF_BIT_EXT, .fd = dma
    };
    const VkMemoryAllocateInfo memory = {
        .sType = VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO, .pNext = &import,
        .allocationSize = (VkDeviceSize)total, .memoryTypeIndex = (uint32_t)index
    };
    VkDeviceMemory allocated = VK_NULL_HANDLE;
    if (vkAllocateMemory(device,&memory,NULL,&allocated) != VK_SUCCESS)
        goto done;
    /* The driver owns dma ONLY after successful import. Don't double close it. */
    dma = -1;
    if (!allocated)
        goto done;
    buf.memory = allocated;

    status = DUO_IMPORT_BIND;
    if (vkBindImageMemory(device,buf.image,buf.memory,0) != VK_SUCCESS)
        goto done;
    *result = buf;
    return DUO_IMPORT_OK;
done:
    if (dma >= 0)
        close(dma);
    duo_release_unused_import(device,&buf);
    return status;
}
