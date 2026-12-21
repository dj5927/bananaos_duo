// SPDX-License-Identifier: GPL-2.0-or-later
#pragma once
#include "../../overlay/ui/src/scanout.h"
#include <cstdint>
#include <cstddef>
#include <limits>

namespace easycast_duolite
{
    inline constexpr int VMU_W = 640, VMU_H = 480;
    inline constexpr int PANEL_W = 1280, PANEL_H = 960;
    inline constexpr size_t CANVAS_PIXELS = (size_t)VMU_W * VMU_H;

    // Memory-only adapter. Caller owns each buffer and its lifetime. No FD,
    // device or release commands, no decision to reuse a queued/front buffer.
    // The names describe this board's fixed lower 4:3 projection.
    inline bool renderVmuLower(const uint32_t* canvas, size_t count,
                               uint32_t* destination, size_t capacityWords,
                               size_t pitchWords, int width, int height)
    {
        if (!canvas || !destination || count != CANVAS_PIXELS ||
            width != PANEL_W || height != PANEL_H || pitchWords < PANEL_W ||
            pitchWords > std::numeric_limits<size_t>::max() / PANEL_H / sizeof(uint32_t))
            return false;
        const size_t bytes = pitchWords * PANEL_H * sizeof(uint32_t);
        if (capacityWords < pitchWords * PANEL_H) return false;
        const auto source = reinterpret_cast<uintptr_t>(canvas);
        const auto dest = reinterpret_cast<uintptr_t>(destination);
        const size_t sourceBytes = CANVAS_PIXELS * sizeof(uint32_t);
        if (source > UINTPTR_MAX - sourceBytes || dest > UINTPTR_MAX - bytes ||
            (source < dest + bytes && dest < source + sourceBytes))
            return false;
        banana::fitScanout(reinterpret_cast<uint8_t*>(destination), pitchWords * sizeof(uint32_t),
                           PANEL_W, PANEL_H, 0, canvas, VMU_W, VMU_H);
        return true;
    }

    // Only for coordinates already normalized by the trusted lower-panel
    // owner into unrotated physical pixels. Not evdev calibration/discovery.
    inline bool lowerTouchPoint(int px, int py, int& x, int& y)
    {
        if (px < 0 || py < 0 || px >= PANEL_W || py >= PANEL_H) return false;
        x = px / 2; y = py / 2;
        return true;
    }
}
