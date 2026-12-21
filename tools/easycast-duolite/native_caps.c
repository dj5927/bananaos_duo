/* SPDX-License-Identifier: MIT */
/*
 * Native DRM/Turnip capability query. Does not open DRM devices, change client
 * caps, become master, write DMA-BUF contents, set a mode or flip frames.
 * Only the opt-in off-screen build allocates temporary BOs.
 * Only a stock, already authorized display owner may supply the descriptors.
 */
#define _POSIX_C_SOURCE 200809L
#include "shared_format.h"
#include "vk_import_caps.h"
#include "active_panels.h"
#ifdef DUO_IN_PROCESS_OWNER
#ifndef DUO_WITH_OFFSCREEN_IMPORT
#error "Owner mode must include the opt-in offscreen importer"
#endif
#include "owner_bridge.h"
#endif
#ifdef DUO_WITH_OFFSCREEN_IMPORT
#include "offscreen_pair.h"
#endif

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

#ifndef DUO_IN_PROCESS_OWNER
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

#endif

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

static int filter_modifiers(VkPhysicalDevice p, const struct duo_formats *input,
                            struct duo_formats *output)
{
    VkDrmFormatModifierPropertiesListEXT list = {
        .sType = VK_STRUCTURE_TYPE_DRM_FORMAT_MODIFIER_PROPERTIES_LIST_EXT
    };
    VkFormatProperties2 properties = {
        .sType = VK_STRUCTURE_TYPE_FORMAT_PROPERTIES_2, .pNext = &list
    };
    vkGetPhysicalDeviceFormatProperties2(p, DUO_SCANOUT_VK_FORMAT, &properties);
    if (!list.drmFormatModifierCount || list.drmFormatModifierCount > MAX_VK_MODIFIERS)
        return 0;
    list.pDrmFormatModifierProperties = calloc(list.drmFormatModifierCount,
                                             sizeof(*list.pDrmFormatModifierProperties));
    if (!list.pDrmFormatModifierProperties)
        return 0;
    const unsigned capacity = list.drmFormatModifierCount;
    vkGetPhysicalDeviceFormatProperties2(p, DUO_SCANOUT_VK_FORMAT, &properties);
    int ok = list.drmFormatModifierCount <= capacity;
    const VkFormatFeatureFlags needed = VK_FORMAT_FEATURE_COLOR_ATTACHMENT_BIT |
                                        VK_FORMAT_FEATURE_TRANSFER_DST_BIT;
    for (size_t i = 0; ok && i < input->count; ++i)
        for (uint32_t j = 0; j < list.drmFormatModifierCount; ++j) {
            const VkDrmFormatModifierPropertiesEXT *mod = &list.pDrmFormatModifierProperties[j];
            if (mod->drmFormatModifier == input->modifier[i] &&
                mod->drmFormatModifierPlaneCount == 1 &&
                (mod->drmFormatModifierTilingFeatures & needed) == needed &&
                duo_query_scanout_import(p, mod->drmFormatModifier, 1280, 1920)) {
                ok = duo_format_add(output, mod->drmFormatModifier);
                break;
            }
        }
    free(list.pDrmFormatModifierProperties);
    return ok && output->count;
}

static int probe_vk(const struct stat *primary, const struct stat *render,
                    const struct duo_formats *input, struct duo_formats *result
#ifdef DUO_WITH_OFFSCREEN_IMPORT
                    , int render_fd, int check_import, uint64_t requested
#endif
                    )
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
    int ok = matches == 1 && sync_file_transfer(selected) &&
                   filter_modifiers(selected, input, result);
#ifdef DUO_WITH_OFFSCREEN_IMPORT
    if (ok && check_import) {
        int found = 0;
        for (size_t i = 0; i < result->count; ++i)
            found |= result->modifier[i] == requested;
        if (!found) {
            fprintf(stderr, "off-screen import: requested modifier not in qualified set\n");
            ok = 0;
        } else {
            ok = duo_probe_offscreen_pair(render_fd, selected, requested, required,
                                         sizeof(required) / sizeof(required[0]));
        }
    }
#endif
    vkDestroyInstance(instance, NULL);
    return ok;
}

static int qualify(const uint32_t args[6]
#ifdef DUO_WITH_OFFSCREEN_IMPORT
                   , int check_import, uint64_t requested
#endif
                   )
{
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
    if (!probe_vk(&primary, &render, &common, &validated
#ifdef DUO_WITH_OFFSCREEN_IMPORT
                  , (int)args[1], check_import, requested
#endif
                  )) {
#ifdef DUO_WITH_OFFSCREEN_IMPORT
        if (check_import)
            return failure("no-matching-turnip-device-or-offscreen-import");
#endif
        return failure("no-matching-turnip-device-dmabuf-format-or-sync-fd");
    }
#ifdef DUO_WITH_OFFSCREEN_IMPORT
    if (check_import) {
        puts("off-screen only: both imports released; no queue submission or scanout");
        return 0;
    }
#endif
    for (size_t i = 0; i < validated.count; ++i)
        printf("ABGR8888 common candidate modifier=0x%016llx\n",
               (unsigned long long)validated.modifier[i]);
    puts("capabilities only: no BO allocation, buffer import, queue submit or scanout");
    return 0;
}

#ifdef DUO_IN_PROCESS_OWNER
int duo_qualify_owned_offscreen(const struct duo_owner_snapshot *s)
{
    const uint32_t args[6] = {(uint32_t)s->primary_fd, (uint32_t)s->render_fd,
                             s->top_plane, s->top_crtc, s->bottom_plane, s->bottom_crtc};
    return qualify(args, 1, s->modifier);
}
#else
#ifdef DUO_WITH_OFFSCREEN_IMPORT
static int get_modifier(const char *s, uint64_t *value)
{
    if (strncmp(s, "0x", 2)) return 0;
    s += 2;
    const size_t n = strlen(s);
    if (!n || n > 16 || strspn(s, "0123456789abcdefABCDEF") != n) return 0;
    *value = strtoull(s, NULL, 16);
    return *value != DRM_FORMAT_MOD_INVALID;
}
#endif

int main(int argc, char **argv)
{
    if (argc == 2 && !strcmp(argv[1], "--help")) {
        puts("Diagnostic only; no display operations.\n"
             "  native_caps --query-borrowed-fds PRIMARY_FD RENDER_FD TOP_PLANE TOP_CRTC BOTTOM_PLANE BOTTOM_CRTC\n"
             "Use only a verified Duo Lite board and the stock UI's already authorized DRM descriptors.");
#ifdef DUO_WITH_OFFSCREEN_IMPORT
        puts("  native_caps_offscreen --check-offscreen-buffers PRIMARY_FD RENDER_FD TOP_PLANE TOP_CRTC BOTTOM_PLANE BOTTOM_CRTC HEX_MODIFIER");
#endif
        return 0;
    }
    const int query_only = argc == 8 && !strcmp(argv[1], "--query-borrowed-fds");
#ifdef DUO_WITH_OFFSCREEN_IMPORT
    const int check_import = argc == 9 && !strcmp(argv[1], "--check-offscreen-buffers");
    uint64_t requested = 0;
    if (check_import && !get_modifier(argv[8], &requested))
        return failure("explicit-hex-modifier-required");
    if (!query_only && !check_import)
#else
    if (!query_only)
#endif
        return failure("explicit-borrowed-descriptors-required");
    uint32_t args[6];
    for (int i = 0; i < 6; ++i)
        if (!get_uint(argv[i+2], &args[i]))
            return failure("invalid-numeric-descriptor-or-object");
    return qualify(args
#ifdef DUO_WITH_OFFSCREEN_IMPORT
                   , check_import, requested
#endif
                   );
}
#endif
