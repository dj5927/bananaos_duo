// SPDX-License-Identifier: GPL-2.0-or-later
#pragma once
#include <cstddef>
#include <cstdint>

namespace easypsp_duolite {
enum class Panel { Upper, Lower };
struct PanelSpec {
    const char *connector;
    int physicalW, physicalH, logicalW, logicalH, rotation;
};
constexpr PanelSpec Profiles(Panel p) {
    return p == Panel::Upper ? PanelSpec{"DSI-1",1080,1920,1920,1080,270}
                             : PanelSpec{"DP-1",1280,960,1280,960,0};
}
constexpr bool ValidLowerBuffer(const void *pixels, int w, int h, int pitch, size_t bytes) {
    const auto mode=Profiles(Panel::Lower);
    return pixels && w==mode.logicalW && h==mode.logicalH && pitch>=w*4 &&
        pitch<=w*4+4096 && !(pitch&3) && bytes>=static_cast<size_t>(pitch)*h;
}
// This build is for a synthetic main/auxiliary test only. Never escalate to
// legacy RGDS master, lease, touch-bus, or real scanout even if env flags ask.
constexpr bool MayOpenLegacyDrm() {
#if defined(BANANA_EASYPSP_DUOLITE_EXPERIMENTAL)
    return false;
#else
    return true;
#endif
}
}
