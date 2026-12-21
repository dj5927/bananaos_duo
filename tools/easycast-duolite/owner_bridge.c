/* SPDX-License-Identifier: MIT */
#include "owner_bridge.h"
#include <fcntl.h>
#include <drm_fourcc.h>

/* Linked directly from native_caps.c in the in-process-only build. */
extern int duo_qualify_owned_offscreen(const struct duo_owner_snapshot *snapshot);

enum duo_owner_result duo_try_owner_offscreen(const struct duo_owner_snapshot *s)
{
    if (!s || s->primary_fd < 3 || s->render_fd < 3 ||
        !s->top_plane || !s->top_crtc || !s->bottom_plane || !s->bottom_crtc)
        return DUO_OWNER_UNAVAILABLE;
    if (s->leased_screen != -1 || s->pending_flips)
        return DUO_OWNER_DISPLAY_BUSY;
    if (s->primary_fd == s->render_fd || s->top_plane == s->bottom_plane ||
        s->top_crtc == s->bottom_crtc || s->modifier == DRM_FORMAT_MOD_INVALID)
        return DUO_OWNER_UNQUALIFIED;
    const int p = fcntl(s->primary_fd, F_GETFD);
    const int r = fcntl(s->render_fd, F_GETFD);
    if (p < 0 || r < 0 || !(p & FD_CLOEXEC) || !(r & FD_CLOEXEC))
        return DUO_OWNER_FD_POLICY;
    return duo_qualify_owned_offscreen(s) == 0 ? DUO_OWNER_OK : DUO_OWNER_UNQUALIFIED;
}
