/* SPDX-License-Identifier: MIT */
/* ABI-only C++ consumer test models the upstream VulkanContext boundary. */
#include "shared_format.h"
#include "fence_contract.h"
#include "offscreen_import.h"
#include "queue_sync.h"
#include <cassert>
#include <cstdio>

int main()
{
    duo_formats a{}, b{}, result{};
    assert(duo_format_add(&a, 0) && duo_format_add(&b, 0));
    assert(duo_common_formats(&a, &b, &result) && result.count==1);
    duo_fence_pair pair{};
    duo_fence_init(&pair);
    assert(!duo_take_ready(&pair,-1,42));
    duo_imported_buffer buffer{};
    assert(duo_try_offscreen_import(nullptr,nullptr,nullptr,1080,1920,0,&buffer)
           ==DUO_IMPORT_ARGUMENT);
    duo_queue_ticket ticket{};
    assert(duo_queue_start(nullptr,nullptr,nullptr,&ticket)==DUO_QUEUE_BAD_ARGUMENT);
    std::puts("EasyCast C++ ABI handoff test passed, no driver or queue operations");
}
