// SPDX-License-Identifier: MIT
#include "vulkan_wayland.h"

#include <cassert>
#include <cstring>

namespace {
int mode;
int count;
int cleanup;
VkInstance fake_instance = reinterpret_cast<VkInstance>(1);

VKAPI_ATTR VkResult VKAPI_CALL create(const VkInstanceCreateInfo* config,
                                     const VkAllocationCallbacks*, VkInstance* instance) {
    ++count;
    assert(config->sType == VK_STRUCTURE_TYPE_INSTANCE_CREATE_INFO);
    assert(config->enabledExtensionCount == 2);
    assert(!std::strcmp(config->ppEnabledExtensionNames[0], "VK_KHR_surface"));
    assert(!std::strcmp(config->ppEnabledExtensionNames[1], "VK_KHR_wayland_surface"));
    if (mode == 1)
        return VK_ERROR_EXTENSION_NOT_PRESENT;
    *instance = fake_instance;
    return VK_SUCCESS;
}

VKAPI_ATTR void VKAPI_CALL destroy(VkInstance instance, const VkAllocationCallbacks*) {
    assert(instance == fake_instance);
    ++cleanup;
}

VKAPI_ATTR void VKAPI_CALL unused_wayland() {}

VKAPI_ATTR PFN_vkVoidFunction VKAPI_CALL get(VkInstance instance, const char* name) {
    if (!std::strcmp(name, "vkCreateInstance")) {
        assert(instance == VK_NULL_HANDLE);
        return mode == 4 ? nullptr : reinterpret_cast<PFN_vkVoidFunction>(create);
    }
    assert(instance == fake_instance);
    if (!std::strcmp(name, "vkDestroyInstance"))
        return mode == 3 ? nullptr : reinterpret_cast<PFN_vkVoidFunction>(destroy);
    assert(!std::strcmp(name, "vkCreateWaylandSurfaceKHR"));
    return mode == 2 ? nullptr : unused_wayland;
}
}  // namespace

int main() {
    constexpr int codes[] = {0, 5, 6, 6, 4};
    constexpr int destroys[] = {1, 0, 1, 0, 0};
    FILE* diag = std::tmpfile();
    assert(diag);
    assert(test_wayland_instance(nullptr, diag) == 4);
    for (mode = 0; mode < 5; ++mode) {
        count = cleanup = 0;
        assert(test_wayland_instance(get, diag) == codes[mode]);
        assert(count == (mode != 4));
        assert(cleanup == destroys[mode]);
    }
    std::fclose(diag);
    std::puts("PASS: loader missing, create missing, Wayland extension absent, missing functions, success");
}
