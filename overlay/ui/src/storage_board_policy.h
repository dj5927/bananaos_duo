#pragma once
#include "board.h"
#include <string_view>

namespace banana::storagePolicy
{
    inline constexpr bool rawToolsAllowed(std::string_view board)
    {
#ifdef BANANA_DUOLITE_BUILD
        (void)board;
        return false;
#else
        return board == "rgds" || board == "rgds-plus";
#endif
    }

    inline constexpr bool rawToolPage(std::string_view key)
    {
        return key == "userdata_backup" || key == "userdata_restore" ||
               key == "sd_format" || key == "emmc_install";
    }

    inline bool donorSd2Allowed()
    {
#ifdef BANANA_DUOLITE_BUILD
        return false;
#else
        // Preserve other-board test/marker behavior; never interpret RG DS media markers on Duo.
        return detectBoard() != "duolite";
#endif
    }
}
