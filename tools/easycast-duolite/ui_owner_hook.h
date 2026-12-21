/* SPDX-License-Identifier: MIT */
#ifndef EASYCAST_DUO_UI_OWNER_HOOK_H
#define EASYCAST_DUO_UI_OWNER_HOOK_H
#include "owner_bridge.h"
#ifdef __cplusplus
extern "C" {
#endif

struct duo_ui_owner_state {
    int enable, primary_fd, render_fd, leased_screen;
    unsigned pending_flips;
    uint32_t top_crtc, top_front_fb, bottom_crtc, bottom_front_fb;
    uint64_t modifier;
};

/* Called synchronously only by the current owner on its display thread. The
 * given framebuffers must be the owner's last settled front buffers. Neither
 * FD is adopted or changed. No client capabilities are enabled here. */
enum duo_owner_result duo_ui_owner_try(const struct duo_ui_owner_state *state);

#ifdef __cplusplus
}
#endif
#endif
