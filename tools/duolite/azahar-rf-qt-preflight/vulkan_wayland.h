// SPDX-License-Identifier: MIT
#pragma once

#include <vulkan/vulkan.h>
#include <cstdio>

inline int test_wayland_instance(PFN_vkGetInstanceProcAddr get_proc, FILE* diag) {
    const auto create = get_proc ? reinterpret_cast<PFN_vkCreateInstance>(
        get_proc(VK_NULL_HANDLE, "vkCreateInstance")) : nullptr;
    if (!create) {
        std::fputs("Vulkan loader has no vkCreateInstance.\n", diag);
        return 4;
    }
    const char* extensions[] = {"VK_KHR_surface", "VK_KHR_wayland_surface"};
    VkInstanceCreateInfo info{};
    info.sType = VK_STRUCTURE_TYPE_INSTANCE_CREATE_INFO;
    info.enabledExtensionCount = 2;
    info.ppEnabledExtensionNames = extensions;
    VkInstance instance{};
    const VkResult res = create(&info, nullptr, &instance);
    if (res != VK_SUCCESS) {
        std::fprintf(diag, "vkCreateInstance(Wayland) failed: %d\n", static_cast<int>(res));
        return 5;
    }
    const auto destroy = reinterpret_cast<PFN_vkDestroyInstance>(
        get_proc(instance, "vkDestroyInstance"));
    const auto wayland = get_proc(instance, "vkCreateWaylandSurfaceKHR");
    if (destroy)
        destroy(instance, nullptr);
    if (!destroy || !wayland) {
        std::fputs("Missing Vulkan instance cleanup or Wayland surface entry point.\n", diag);
        return 6;
    }
    return 0;
}
