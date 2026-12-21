/* SPDX-License-Identifier: MIT */
#include "offscreen_import.h"
#include "shared_format.h"
#include <assert.h>
#include <stdio.h>

int main(void)
{
    const uint64_t full_top = 1080u * 4u * 1920u;
    assert(duo_import_layout_valid(1080,1920,4320,0,full_top,full_top));
    assert(duo_import_layout_valid(1280,960,5120,64,4915264,4915200));
    assert(!duo_import_layout_valid(1920,1080,7680,0,full_top,full_top));
    assert(!duo_import_layout_valid(1080,1920,4319,0,full_top,full_top));
    assert(!duo_import_layout_valid(1080,1920,4320,1,full_top,full_top));
    assert(!duo_import_layout_valid(1080,1920,4320,0,full_top,full_top+1));
    assert(!duo_import_layout_valid(1080,1920,4320,0,UINT64_MAX,full_top));
    assert(!duo_import_layout_valid(1080,1920,4320,0,full_top,0));
    struct duo_imported_buffer out = {0};
    assert(duo_try_offscreen_import(NULL,VK_NULL_HANDLE,VK_NULL_HANDLE,1080,1920,0,&out)
           == DUO_IMPORT_ARGUMENT);
    assert(!out.bo && !out.image && !out.memory);
    VkPhysicalDeviceMemoryProperties types = {.memoryTypeCount=4, .memoryTypes={
        {.propertyFlags = VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT},
        {.propertyFlags = VK_MEMORY_PROPERTY_DEVICE_LOCAL_BIT},
        {.propertyFlags = VK_MEMORY_PROPERTY_PROTECTED_BIT | VK_MEMORY_PROPERTY_DEVICE_LOCAL_BIT},
        {.propertyFlags = VK_MEMORY_PROPERTY_LAZILY_ALLOCATED_BIT}
    }};
    assert(duo_import_memory_index(15,15,&types)==1);
    assert(duo_import_memory_index(15,1,&types)==0);
    assert(duo_import_memory_index(7,12,&types)==-1);
    assert(duo_import_memory_index(15,8,&types)==-1);
    assert(duo_import_memory_index(0,15,&types)==-1);
    types.memoryTypeCount = VK_MAX_MEMORY_TYPES+1;
    assert(duo_import_memory_index(15,15,&types)==-1);
    puts("off-screen import arithmetic, invalid args, and shared memory type validation passed; no GPU allocations");
    return 0;
}
