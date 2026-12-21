/* SPDX-License-Identifier: MIT */
/*
 * Native DRM/Turnip capability query. Does not open DRM devices, change client
 * caps, become master, allocate BOs, write DMA-BUFs, set a mode or flip frames.
 * Only a stock, already authorized display owner may supply the descriptors.
 */
#define _POSIX_C_SOURCE 200809L
#include "shared_format.h"
#include "active_panels.h"

#include <xf86drm.h>
#include <xf86drmMode.h>
#include <vulkan/vulkan.h>

#include <errno.h>
#include <limits.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <sys/sysmacros.h>
#include <sys/utsname.h>

#define MAX_PHYSICAL 32u
#define MAX_EXTENSIONS 8192u
#define MAX_VK_MODIFIERS 1024u
#define STOCK_ICD "/usr/share/vulkan/icd.d/freedreno_icd.cortex-a73.json"

static const char *const required[] = {
    VK_EXT_PHYSICAL_DEVICE_DRM_EXTENSION_NAME,
    VK_EXT_IMAGE_DRM_FORMAT_MODIFIER_EXTENSION_NAME,
    VK_EXT_EXTERNAL_MEMORY_DMA_BUF_EXTENSION_NAME,
    VK_KHR_EXTERNAL_MEMORY_FD_EXTENSION_NAME,
    VK_KHR_EXTERNAL_SEMAPHORE_FD_EXTENSION_NAME,
    VK_EXT_QUEUE_FAMILY_FOREIGN_EXTENSION_NAME
};

static int failure(const char *stage)
{
    fprintf(stderr, "EasyCast qualification blocked: %s (no scanout attempted)\n", stage);
    return 2;
}

static size_t small_file(const char *name, char *out, size_t cap)
{
    FILE *f = fopen(name, "rb");
    if (!f)
        return 0;
    const size_t count = fread(out, 1, cap, f);
    const int ok = !ferror(f) && count < cap;
    fclose(f);
    return ok ? count : 0;
}

static int native_board(void)
{
    struct utsname system;
    if (uname(&system) || strcmp(system.machine, "aarch64") || sizeof(void *) != 8)
        return 0;
    char id[32], compatible[1024];
    const size_t board = small_file("/etc/banana/board", id, sizeof(id));
    if ((board != 7 || memcmp(id, "duolite", 7)) &&
        (board != 8 || memcmp(id, "duolite\n", 8)))
        return 0;
    const size_t count = small_file("/proc/device-tree/compatible",
                                     compatible, sizeof(compatible));
    size_t scan = 0;
    int retroid = 0, sm6125 = 0;
    while (scan < count) {
        const char *item = compatible + scan;
        const char *end = memchr(item, '\0', count - scan);
        if (!end)
            return 0;
        retroid |= !strcmp(item, "retroidpocket,duolite");
        sm6125 |= !strcmp(item, "qcom,sm6125");
        scan += (size_t)(end - item) + 1;
    }
    return retroid && sm6125;
}

static int get_uint(const char *input, uint32_t *answer)
{
    char *end;
    if (!input[0] || strspn(input, "0123456789") != strlen(input))
        return 0;
    errno = 0;
    unsigned long value = strtoul(input, &end, 10);
    if (errno || *end || value > UINT32_MAX)
        return 0;
    *answer = (uint32_t)value;
    return 1;
}

/* Query a named property, never change it. A value of zero can be meaningful. */
static int property(int fd, uint32_t object, uint32_t type, const char *name,
                    int blob, uint64_t *value)
{
    drmModeObjectProperties *props = drmModeObjectGetProperties(fd, object, type);
    if (!props)
        return 0;
    int found = 0;
    for (uint32_t i = 0; i < props->count_props; ++i) {
        drmModePropertyRes *p = drmModeGetProperty(fd, props->props[i]);
        if (!p)
            continue;
        if (!strcmp(name, p->name) && !!(p->flags & DRM_MODE_PROP_BLOB) == blob) {
            ++found;
            if (value)
                *value = props->prop_values[i];
        }
        drmModeFreeProperty(p);
    }
    drmModeFreeObjectProperties(props);
    return found == 1;
}

static int read_plane(int fd, uint32_t plane_id, uint32_t crtc_id,
                      const drmModeRes *resources, struct duo_formats *formats)
{
    if (!resources || resources->count_crtcs <= 0 || resources->count_crtcs > 32)
        return 0;
    int index = -1;
    for (int i = 0; i < resources->count_crtcs; ++i)
        if (resources->crtcs[i] == crtc_id)
            index = i;
    if (index < 0)
        return 0;
    drmModePlane *plane = drmModeGetPlane(fd, plane_id);
    if (!plane)
        return 0;
    const int allowed = !!(plane->possible_crtcs & (UINT32_C(1) << index));
    drmModeFreePlane(plane);
    uint64_t blob_id = 0;
    if (!allowed || !property(fd, plane_id, DRM_MODE_OBJECT_PLANE, "IN_FENCE_FD", 0, NULL) ||
        !property(fd, crtc_id, DRM_MODE_OBJECT_CRTC, "OUT_FENCE_PTR", 0, NULL) ||
        !property(fd, plane_id, DRM_MODE_OBJECT_PLANE, "IN_FORMATS", 1, &blob_id) ||
        !blob_id || blob_id > UINT32_MAX)
        return 0;
    drmModePropertyBlobRes *blob = drmModeGetPropertyBlob(fd, (uint32_t)blob_id);
    if (!blob)
        return 0;
    const int valid = duo_drm_formats(blob->data, blob->length, DUO_FOURCC, formats);
    drmModeFreePropertyBlob(blob);
    return valid;
}

static int match_msm_fd(int fd, int kind, struct stat *status)
{
    if (fstat(fd, status) || !S_ISCHR(status->st_mode) ||
        drmGetNodeTypeFromFd(fd) != kind)
        return 0;
    drmVersionPtr version = drmGetVersion(fd);
    if (!version)
        return 0;
    const int msm = version->name && !strcmp(version->name, "msm");
    drmFreeVersion(version);
    return msm;
}

static int extensions_available(VkPhysicalDevice physical)
{
    uint32_t n = 0;
    if (vkEnumerateDeviceExtensionProperties(physical, NULL, &n, NULL) != VK_SUCCESS ||
        !n || n > MAX_EXTENSIONS)
        return 0;
    VkExtensionProperties *props = calloc(n, sizeof(*props));
    if (!props)
        return 0;
    int ok = vkEnumerateDeviceExtensionProperties(physical, NULL, &n, props) == VK_SUCCESS;
    for (size_t j = 0; ok && j < sizeof(required)/sizeof(required[0]); ++j) {
        int found = 0;
        for (uint32_t i = 0; i < n; ++i)
            if (!strcmp(required[j], props[i].extensionName))
                found = 1;
        ok = found;
    }
    free(props);
    return ok;
}

static int same_device(VkPhysicalDevice p, const struct stat *primary, const struct stat *render)
{
    VkPhysicalDeviceDrmPropertiesEXT drm = {
        .sType = VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_DRM_PROPERTIES_EXT
    };
    VkPhysicalDeviceProperties2 properties = {
        .sType = VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_PROPERTIES_2, .pNext = &drm
    };
    vkGetPhysicalDeviceProperties2(p, &properties);
    return properties.properties.apiVersion >= VK_API_VERSION_1_1 &&
        drm.hasPrimary && drm.hasRender &&
        drm.primaryMajor == major(primary->st_rdev) && drm.primaryMinor == minor(primary->st_rdev) &&
        drm.renderMajor == major(render->st_rdev) && drm.renderMinor == minor(render->st_rdev);
}

static int sync_file_transfer(VkPhysicalDevice p)
{
    VkPhysicalDeviceExternalSemaphoreInfo info = {
        .sType = VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_EXTERNAL_SEMAPHORE_INFO,
        .handleType = VK_EXTERNAL_SEMAPHORE_HANDLE_TYPE_SYNC_FD_BIT
    };
    VkExternalSemaphoreProperties properties = {
        .sType = VK_STRUCTURE_TYPE_EXTERNAL_SEMAPHORE_PROPERTIES
    };
    vkGetPhysicalDeviceExternalSemaphoreProperties(p, &info, &properties);
    const unsigned both = VK_EXTERNAL_SEMAPHORE_FEATURE_EXPORTABLE_BIT |
                          VK_EXTERNAL_SEMAPHORE_FEATURE_IMPORTABLE_BIT;
    return (properties.compatibleHandleTypes & info.handleType) &&
        (properties.externalSemaphoreFeatures & both) == both;
}

static int dma_buf_image(VkPhysicalDevice p, uint64_t modifier)
{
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
        .format = VK_FORMAT_R8G8B8A8_UNORM, .type = VK_IMAGE_TYPE_2D,
        .tiling = VK_IMAGE_TILING_DRM_FORMAT_MODIFIER_EXT,
        .usage = VK_IMAGE_USAGE_TRANSFER_DST_BIT | VK_IMAGE_USAGE_COLOR_ATTACHMENT_BIT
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
         /* Dimensions cover the full native top and bottom targets. */
           properties.imageFormatProperties.maxExtent.width >= 1280 &&
           properties.imageFormatProperties.maxExtent.height >= 1920 &&
           (properties.imageFormatProperties.sampleCounts & VK_SAMPLE_COUNT_1_BIT);
}

static int filter_modifiers(VkPhysicalDevice p, const struct duo_formats *input,
                            struct duo_formats *output)
{
    VkDrmFormatModifierPropertiesListEXT list = {
        .sType = VK_STRUCTURE_TYPE_DRM_FORMAT_MODIFIER_PROPERTIES_LIST_EXT
    };
    VkFormatProperties2 properties = {
        .sType = VK_STRUCTURE_TYPE_FORMAT_PROPERTIES_2, .pNext = &list
    };
    vkGetPhysicalDeviceFormatProperties2(p, VK_FORMAT_R8G8B8A8_UNORM, &properties);
    if (!list.drmFormatModifierCount || list.drmFormatModifierCount > MAX_VK_MODIFIERS)
        return 0;
    list.pDrmFormatModifierProperties = calloc(list.drmFormatModifierCount,
                                             sizeof(*list.pDrmFormatModifierProperties));
    if (!list.pDrmFormatModifierProperties)
        return 0;
    const unsigned capacity = list.drmFormatModifierCount;
    vkGetPhysicalDeviceFormatProperties2(p, VK_FORMAT_R8G8B8A8_UNORM, &properties);
    int ok = list.drmFormatModifierCount <= capacity;
    const VkFormatFeatureFlags needed = VK_FORMAT_FEATURE_COLOR_ATTACHMENT_BIT |
                                        VK_FORMAT_FEATURE_TRANSFER_DST_BIT;
    for (size_t i = 0; ok && i < input->count; ++i)
        for (uint32_t j = 0; j < list.drmFormatModifierCount; ++j) {
            const VkDrmFormatModifierPropertiesEXT *mod = &list.pDrmFormatModifierProperties[j];
            if (mod->drmFormatModifier == input->modifier[i] &&
                mod->drmFormatModifierPlaneCount == 1 &&
                (mod->drmFormatModifierTilingFeatures & needed) == needed &&
                dma_buf_image(p, mod->drmFormatModifier)) {
                ok = duo_format_add(output, mod->drmFormatModifier);
                break;
            }
        }
    free(list.pDrmFormatModifierProperties);
    return ok && output->count;
}

static int probe_vk(const struct stat *primary, const struct stat *render,
                    const struct duo_formats *input, struct duo_formats *result)
{
    VkApplicationInfo app = {.sType = VK_STRUCTURE_TYPE_APPLICATION_INFO,
                            .pApplicationName = "EasyCast-Duo-qualification",
                            .apiVersion = VK_API_VERSION_1_1};
    VkInstanceCreateInfo info = {.sType = VK_STRUCTURE_TYPE_INSTANCE_CREATE_INFO,
                                 .pApplicationInfo = &app};
    VkInstance instance = VK_NULL_HANDLE;
    if (vkCreateInstance(&info, NULL, &instance) != VK_SUCCESS)
        return 0;
    uint32_t count = MAX_PHYSICAL;
    VkPhysicalDevice devices[MAX_PHYSICAL];
    int matches = 0;
    VkPhysicalDevice selected = VK_NULL_HANDLE;
    if (vkEnumeratePhysicalDevices(instance, &count, devices) == VK_SUCCESS)
        for (uint32_t i = 0; i < count; ++i)
            if (extensions_available(devices[i]) && same_device(devices[i], primary, render)) {
                selected = devices[i];
                ++matches;
            }
    const int ok = matches == 1 && sync_file_transfer(selected) &&
                   filter_modifiers(selected, input, result);
    vkDestroyInstance(instance, NULL);
    return ok;
}

int main(int argc, char **argv)
{
    if (argc == 2 && !strcmp(argv[1], "--help")) {
        puts("Diagnostic only; no display operations.\n"
             "  native_caps --query-borrowed-fds PRIMARY_FD RENDER_FD TOP_PLANE TOP_CRTC BOTTOM_PLANE BOTTOM_CRTC\n"
             "Use only a verified Duo Lite board and the stock UI's already authorized DRM descriptors.");
        return 0;
    }
    if (argc != 8 || strcmp(argv[1], "--query-borrowed-fds"))
        return failure("explicit-borrowed-descriptors-required");
    uint32_t args[6];
    for (int i = 0; i < 6; ++i)
        if (!get_uint(argv[i+2], &args[i]))
            return failure("invalid-numeric-descriptor-or-object");
    if (args[0] < 3 || args[0] > INT_MAX || args[1] < 3 || args[1] > INT_MAX ||
        args[0] == args[1] || !args[2] || !args[3] || !args[4] || !args[5] ||
        args[2] == args[4] || args[3] == args[5])
        return failure("distinct-borrowed-nodes-planes-crtcs-required");
    if (!native_board())
        return failure("not-native-retroid-sm6125");
    const char *icd = getenv("VK_DRIVER_FILES");
    const char *legacy = getenv("VK_ICD_FILENAMES");
    if (!icd || strcmp(icd, STOCK_ICD) ||
        (legacy && *legacy && strcmp(legacy, STOCK_ICD)) ||
        getenv("VK_ADD_DRIVER_FILES") || getenv("VK_INSTANCE_LAYERS"))
        return failure("explicit-stock-freedreno-only");
    const int fd = (int)args[0];
    struct stat primary, render;
    if (!match_msm_fd(fd, DRM_NODE_PRIMARY, &primary) ||
        !match_msm_fd((int)args[1], DRM_NODE_RENDER, &render))
        return failure("not-msm-fd-pair");

    drmModeRes *resources = drmModeGetResources(fd);
    static const struct duo_panel_ops ops = {
        drmModeGetConnectorCurrent, drmModeGetEncoder, drmModeGetCrtc,
        drmModeFreeConnector, drmModeFreeEncoder, drmModeFreeCrtc
    };
    if (!duo_active_panels(fd, resources, args[3], args[5], &ops)) {
        if (resources) drmModeFreeResources(resources);
        return failure("borrowed-crtcs-do-not-match-active-duo-panels");
    }
    struct duo_formats a, b, common, validated = {0};
    const int have = read_plane(fd, args[2], args[3], resources, &a) &&
              read_plane(fd, args[4], args[5], resources, &b) &&
              duo_common_formats(&a, &b, &common);
    if (resources)
        drmModeFreeResources(resources);
    if (!have)
        return failure("no-common-explicit-msm-format-or-fences");
    if (!probe_vk(&primary, &render, &common, &validated))
        return failure("no-matching-turnip-device-dmabuf-format-or-sync-fd");
    for (size_t i = 0; i < validated.count; ++i)
        printf("ABGR8888 common candidate modifier=0x%016llx\n",
               (unsigned long long)validated.modifier[i]);
    puts("capabilities only: no BO allocation, buffer import, queue submit or scanout");
    return 0;
}
