/* SPDX-License-Identifier: MIT */
#ifndef EASYCAST_DUO_OWNER_BRIDGE_H
#define EASYCAST_DUO_OWNER_BRIDGE_H
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

/* An already-authorized display owner supplies an in-process snapshot while
 * holding its display transition guard. Do not populate this from CLI, IPC,
 * environment, a game lease, or another process's descriptors. */
struct duo_owner_snapshot {
    int primary_fd, render_fd;
    int leased_screen; /* exactly -1 when neither panel is leased */
    unsigned pending_flips;
    uint32_t top_plane, top_crtc, bottom_plane, bottom_crtc;
    uint64_t modifier;
};

enum duo_owner_result {
    DUO_OWNER_OK,
    DUO_OWNER_UNAVAILABLE,
    DUO_OWNER_DISPLAY_BUSY,
    DUO_OWNER_FD_POLICY,
    DUO_OWNER_UNQUALIFIED
};

/* Both descriptors remain close-on-exec and in the owner's possession.
 * Only the qualified offscreen stage temporarily allocates GPU buffers. */
enum duo_owner_result duo_try_owner_offscreen(const struct duo_owner_snapshot *snapshot);

#ifdef __cplusplus
}
#endif
#endif
