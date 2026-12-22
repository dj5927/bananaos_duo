/* Original qualification fixture. No scanout, device takeover or game launch. */
#define WIDTH 1080u
#define HEIGHT 1920u
#define VK_USAGE (VK_IMAGE_USAGE_COLOR_ATTACHMENT_BIT | VK_IMAGE_USAGE_TRANSFER_SRC_BIT | VK_IMAGE_USAGE_TRANSFER_DST_BIT)
#define DMA_BUF VK_EXTERNAL_MEMORY_HANDLE_TYPE_DMA_BUF_BIT_EXT

/* Kernel ABI offsets/counts are checked before emitting a capability result.
 * memcpy also permits unaligned fixture input. */
static int abgr_linear_blob(const void *data, size_t len) {
    struct drm_format_modifier_blob h;
    if (!data || len < sizeof(h) || len > 1024u*1024u) return 0;
    const unsigned char *b = data;
    memcpy(&h, b, sizeof(h));
    if (h.version != FORMAT_BLOB_CURRENT || h.flags ||
        h.formats_offset < sizeof(h) || h.formats_offset > len ||
        h.modifiers_offset < sizeof(h) || h.modifiers_offset > len ||
        h.count_formats > (len - h.formats_offset) / sizeof(uint32_t) ||
        h.count_modifiers > (len - h.modifiers_offset) / sizeof(struct drm_format_modifier) ||
        h.modifiers_offset < h.formats_offset + h.count_formats * (size_t)sizeof(uint32_t))
        return 0;
    for (uint32_t i = 0; i < h.count_formats; ++i) {
        uint32_t format;
        memcpy(&format, b + h.formats_offset + i * (size_t)sizeof(format), sizeof(format));
        if (format != DRM_FORMAT_ABGR8888) continue;
        for (uint32_t j = 0; j < h.count_modifiers; ++j) {
            struct drm_format_modifier m;
            memcpy(&m, b + h.modifiers_offset + j * (size_t)sizeof(m), sizeof(m));
            if (!m.pad && m.modifier == DRM_FORMAT_MOD_LINEAR &&
                i >= m.offset && i - m.offset < 64 && ((m.formats >> (i - m.offset)) & 1))
                return 1;
        }
    }
    return 0;
}

#ifndef EASYPSP_LAYOUT_UNIT_TEST
static const char *const required[] = {
    VK_EXT_PHYSICAL_DEVICE_DRM_EXTENSION_NAME,
    VK_KHR_EXTERNAL_MEMORY_FD_EXTENSION_NAME,
    VK_EXT_EXTERNAL_MEMORY_DMA_BUF_EXTENSION_NAME,
    VK_EXT_IMAGE_DRM_FORMAT_MODIFIER_EXTENSION_NAME,
    VK_EXT_QUEUE_FAMILY_FOREIGN_EXTENSION_NAME
};

static int gpu_extensions(VkPhysicalDevice gpu) {
    uint32_t n = 0;
    if (vkEnumerateDeviceExtensionProperties(gpu, NULL, &n, NULL) != VK_SUCCESS || !n || n > 4096) return 0;
    VkExtensionProperties *p = calloc(n, sizeof(*p));
    if (!p) return 0;
    unsigned found = 0;
    if (vkEnumerateDeviceExtensionProperties(gpu, NULL, &n, p) == VK_SUCCESS) {
        for (uint32_t i = 0; i < n; ++i)
            for (unsigned j = 0; j < sizeof(required) / sizeof(required[0]); ++j)
                if (!strcmp(p[i].extensionName, required[j])) found |= 1u << j;
    }
    free(p);
    return found == ((1u << (sizeof(required) / sizeof(required[0]))) - 1u);
}

static VkPhysicalDevice matching_turnip(VkInstance inst, dev_t render) {
    uint32_t n = 32;
    VkPhysicalDevice gpus[32], match = VK_NULL_HANDLE;
    if (vkEnumeratePhysicalDevices(inst, &n, gpus) != VK_SUCCESS) return VK_NULL_HANDLE;
    for (uint32_t i = 0; i < n; ++i) {
        if (!gpu_extensions(gpus[i])) continue;
        VkPhysicalDeviceDrmPropertiesEXT drm = {.sType=VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_DRM_PROPERTIES_EXT};
        VkPhysicalDeviceDriverProperties driver = {.sType=VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_DRIVER_PROPERTIES,.pNext=&drm};
        VkPhysicalDeviceProperties2 props = {.sType=VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_PROPERTIES_2,.pNext=&driver};
        vkGetPhysicalDeviceProperties2(gpus[i], &props);
        if (props.properties.vendorID != 0x5143 ||
            props.properties.deviceType != VK_PHYSICAL_DEVICE_TYPE_INTEGRATED_GPU ||
            props.properties.apiVersion < VK_API_VERSION_1_2 ||
            driver.driverID != VK_DRIVER_ID_MESA_TURNIP ||
            !strstr(props.properties.deviceName, "610") || !drm.hasRender ||
            drm.renderMajor != (int64_t)major(render) || drm.renderMinor != (int64_t)minor(render))
            continue;
        if (match) return VK_NULL_HANDLE; /* no ambiguous owner */
        match = gpus[i];
    }
    return match;
}

static int supports_layout(VkPhysicalDevice gpu) {
    VkPhysicalDeviceImageDrmFormatModifierInfoEXT layout = {
        .sType=VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_IMAGE_DRM_FORMAT_MODIFIER_INFO_EXT,
        .drmFormatModifier=DRM_FORMAT_MOD_LINEAR,.sharingMode=VK_SHARING_MODE_EXCLUSIVE
    };
    VkPhysicalDeviceExternalImageFormatInfo ext = {
        .sType=VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_EXTERNAL_IMAGE_FORMAT_INFO,.pNext=&layout,.handleType=DMA_BUF
    };
    VkPhysicalDeviceImageFormatInfo2 info = {
        .sType=VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_IMAGE_FORMAT_INFO_2,.pNext=&ext,
        .format=VK_FORMAT_R8G8B8A8_UNORM,.type=VK_IMAGE_TYPE_2D,
        .tiling=VK_IMAGE_TILING_DRM_FORMAT_MODIFIER_EXT,.usage=VK_USAGE
    };
    VkExternalImageFormatProperties extprops = {.sType=VK_STRUCTURE_TYPE_EXTERNAL_IMAGE_FORMAT_PROPERTIES};
    VkImageFormatProperties2 props = {.sType=VK_STRUCTURE_TYPE_IMAGE_FORMAT_PROPERTIES_2,.pNext=&extprops};
    return vkGetPhysicalDeviceImageFormatProperties2(gpu,&info,&props) == VK_SUCCESS &&
        (extprops.externalMemoryProperties.externalMemoryFeatures & VK_EXTERNAL_MEMORY_FEATURE_IMPORTABLE_BIT) &&
        (extprops.externalMemoryProperties.compatibleHandleTypes & DMA_BUF) &&
        props.imageFormatProperties.maxExtent.width >= WIDTH &&
        props.imageFormatProperties.maxExtent.height >= HEIGHT &&
        (props.imageFormatProperties.sampleCounts & VK_SAMPLE_COUNT_1_BIT);
}

static uint32_t graphics_family(VkPhysicalDevice gpu) {
    uint32_t n = 32;
    VkQueueFamilyProperties q[32];
    vkGetPhysicalDeviceQueueFamilyProperties(gpu, &n, q);
    for (uint32_t i = 0; i < n; ++i)
        if (q[i].queueCount && (q[i].queueFlags & VK_QUEUE_GRAPHICS_BIT)) return i;
    return UINT32_MAX;
}

/* Mirrors the candidate's allocation/import layout, not its render/scanout.
 * No BO on failure before exact provider, lease, format and extension checks.
 * No VkQueue is submitted and we never call AddFB/atomic/modeset/pageflip. */
static const char *import_one(int lease) {
    const char *reason = "lease-and-render-device-not-associated";
    drmDevicePtr nodes = NULL;
    struct stat st;
    if (drmGetDevice2(lease, 0, &nodes)) return reason;
    int associated = (nodes->available_nodes & (1 << DRM_NODE_RENDER)) &&
        nodes->nodes[DRM_NODE_RENDER] && !stat(nodes->nodes[DRM_NODE_RENDER], &st) &&
        S_ISCHR(st.st_mode) && major(st.st_rdev) == 226 && minor(st.st_rdev) >= 128;
    drmFreeDevice(&nodes);
    if (!associated) return reason;

    VkInstance inst = VK_NULL_HANDLE;
    VkDevice dev = VK_NULL_HANDLE;
    VkImage image = VK_NULL_HANDLE;
    VkDeviceMemory mem = VK_NULL_HANDLE;
    struct drm_mode_create_dumb bo = {.width=WIDTH,.height=HEIGHT,.bpp=32};
    int dma = -1;
    VkApplicationInfo app = {.sType=VK_STRUCTURE_TYPE_APPLICATION_INFO,.pApplicationName="easypsp-import-smoke",
                              .apiVersion=VK_API_VERSION_1_2};
    VkInstanceCreateInfo ic = {.sType=VK_STRUCTURE_TYPE_INSTANCE_CREATE_INFO,.pApplicationInfo=&app};
    reason = "stock-vulkan-instance-failed";
    if (vkCreateInstance(&ic, NULL, &inst) != VK_SUCCESS) goto out;
    reason = "no-unique-Adreno610-Turnip-on-associated-render-node";
    VkPhysicalDevice gpu = matching_turnip(inst, st.st_rdev);
    if (!gpu) goto out;
    reason = "Turnip-does-not-advertise-RGBA8888-LINEAR-DMA_BUF-import";
    if (!supports_layout(gpu)) goto out;
    uint32_t family = graphics_family(gpu);
    reason = "no-graphics-queue-family";
    if (family == UINT32_MAX) goto out;
    const float priority = 1.0f;
    VkDeviceQueueCreateInfo qc = {.sType=VK_STRUCTURE_TYPE_DEVICE_QUEUE_CREATE_INFO,
        .queueFamilyIndex=family,.queueCount=1,.pQueuePriorities=&priority};
    VkDeviceCreateInfo dc = {.sType=VK_STRUCTURE_TYPE_DEVICE_CREATE_INFO,
        .queueCreateInfoCount=1,.pQueueCreateInfos=&qc,
        .enabledExtensionCount=sizeof(required)/sizeof(required[0]),.ppEnabledExtensionNames=required};
    reason = "Turnip-device-creation-failed";
    if (vkCreateDevice(gpu, &dc, NULL, &dev) != VK_SUCCESS) goto out;
    PFN_vkGetMemoryFdPropertiesKHR getfd =
        (PFN_vkGetMemoryFdPropertiesKHR)vkGetDeviceProcAddr(dev,"vkGetMemoryFdPropertiesKHR");
    reason = "Vulkan-fd-properties-entry-missing";
    if (!getfd) goto out;
    reason = "lease-dumb-allocation-failed";
    if (drmIoctl(lease, DRM_IOCTL_MODE_CREATE_DUMB, &bo)) goto out;
    reason = "unexpected-KMS-bo-stride-or-size";
    if (bo.pitch < WIDTH*4 || bo.pitch > 65536 || bo.size < (uint64_t)bo.pitch * HEIGHT ||
        bo.size > 16u * 1024u * 1024u || !bo.handle) goto out;
    VkSubresourceLayout rows = {.rowPitch=bo.pitch};
    VkImageDrmFormatModifierExplicitCreateInfoEXT modifier = {
        .sType=VK_STRUCTURE_TYPE_IMAGE_DRM_FORMAT_MODIFIER_EXPLICIT_CREATE_INFO_EXT,
        .drmFormatModifier=DRM_FORMAT_MOD_LINEAR,.drmFormatModifierPlaneCount=1,.pPlaneLayouts=&rows
    };
    VkExternalMemoryImageCreateInfo ext = {.sType=VK_STRUCTURE_TYPE_EXTERNAL_MEMORY_IMAGE_CREATE_INFO,
        .pNext=&modifier,.handleTypes=DMA_BUF};
    VkImageCreateInfo ci = {.sType=VK_STRUCTURE_TYPE_IMAGE_CREATE_INFO,.pNext=&ext,
        .imageType=VK_IMAGE_TYPE_2D,.format=VK_FORMAT_R8G8B8A8_UNORM,
        .extent={WIDTH,HEIGHT,1},.mipLevels=1,.arrayLayers=1,.samples=VK_SAMPLE_COUNT_1_BIT,
        .tiling=VK_IMAGE_TILING_DRM_FORMAT_MODIFIER_EXT,.usage=VK_USAGE,
        .sharingMode=VK_SHARING_MODE_EXCLUSIVE,.initialLayout=VK_IMAGE_LAYOUT_UNDEFINED};
    reason = "Turnip-explicit-LINEAR-image-creation-failed";
    if (vkCreateImage(dev, &ci, NULL, &image) != VK_SUCCESS) goto out;
    reason = "lease-PRIME-export-failed";
    if (drmPrimeHandleToFD(lease, bo.handle, DRM_CLOEXEC|DRM_RDWR, &dma) || dma < 0) goto out;
    VkMemoryRequirements req;
    vkGetImageMemoryRequirements(dev, image, &req);
    VkMemoryFdPropertiesKHR props = {.sType=VK_STRUCTURE_TYPE_MEMORY_FD_PROPERTIES_KHR};
    reason = "Turnip-DMA_BUF-properties-failed";
    if (getfd(dev, DMA_BUF, dma, &props) != VK_SUCCESS) goto out;
    uint32_t bits = req.memoryTypeBits & props.memoryTypeBits;
    reason = "no-compatible-DMA_BUF-memory-layout";
    if (!bits || req.size > bo.size || !req.size) goto out;
    VkMemoryDedicatedAllocateInfo di = {.sType=VK_STRUCTURE_TYPE_MEMORY_DEDICATED_ALLOCATE_INFO,.image=image};
    VkImportMemoryFdInfoKHR mi = {.sType=VK_STRUCTURE_TYPE_IMPORT_MEMORY_FD_INFO_KHR,
        .pNext=&di,.handleType=DMA_BUF,.fd=dma};
    VkMemoryAllocateInfo ai = {.sType=VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO,.pNext=&mi,
        .allocationSize=req.size,.memoryTypeIndex=(uint32_t)__builtin_ctz(bits)};
    reason = "Turnip-DMA_BUF-allocation-import-failed";
    if (vkAllocateMemory(dev, &ai, NULL, &mem) != VK_SUCCESS) goto out;
    dma = -1; /* ownership passed to Vulkan */
    reason = "Turnip-DMA_BUF-bind-failed";
    if (vkBindImageMemory(dev, image, mem, 0) != VK_SUCCESS) goto out;
    reason = NULL;
out:
    if (image) vkDestroyImage(dev, image, NULL);
    if (mem) vkFreeMemory(dev, mem, NULL);
    if (dma >= 0) close(dma);
    if (dev) vkDestroyDevice(dev, NULL);
    if (inst) vkDestroyInstance(inst, NULL);
    if (bo.handle) {
        struct drm_mode_destroy_dumb del = {.handle=bo.handle};
        if (drmIoctl(lease, DRM_IOCTL_MODE_DESTROY_DUMB, &del) && !reason)
            reason = "probe-KMS-dumb-cleanup-failed";
    }
    return reason;
}
#endif
