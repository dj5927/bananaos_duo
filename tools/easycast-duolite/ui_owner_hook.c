/* SPDX-License-Identifier: MIT */
#include "ui_owner_hook.h"
#include <fcntl.h>
#include <drm_fourcc.h>
#include <stddef.h>
#include <string.h>
#include <xf86drmMode.h>

static int primary_plane(int fd, uint32_t plane)
{
    drmModeObjectPropertiesPtr props = drmModeObjectGetProperties(fd, plane, DRM_MODE_OBJECT_PLANE);
    if (!props) return -1;
    int result = -1;
    unsigned seen = 0;
    if (props->count_props <= 128 && props->props && props->prop_values) {
        for (uint32_t i = 0; i < props->count_props; ++i) {
            drmModePropertyPtr p = drmModeGetProperty(fd, props->props[i]);
            if (!p) { result = -1; break; }
            if (!strcmp(p->name, "type")) {
                if (++seen == 1)
                    result = props->prop_values[i] == DRM_PLANE_TYPE_PRIMARY;
                else
                    result = -1;
            }
            drmModeFreeProperty(p);
            if (seen > 1) break;
        }
    }
    drmModeFreeObjectProperties(props);
    return result;
}

enum duo_owner_result duo_ui_owner_try(const struct duo_ui_owner_state *s)
{
    if (!s || !s->enable || s->primary_fd < 3 || s->render_fd < 3 ||
        !s->top_crtc || !s->bottom_crtc || !s->top_front_fb || !s->bottom_front_fb)
        return DUO_OWNER_UNAVAILABLE;
    if (s->leased_screen != -1 || s->pending_flips)
        return DUO_OWNER_DISPLAY_BUSY;
    if (s->primary_fd == s->render_fd || s->top_crtc == s->bottom_crtc ||
        s->top_front_fb == s->bottom_front_fb || s->modifier == DRM_FORMAT_MOD_INVALID)
        return DUO_OWNER_UNQUALIFIED;
    const int p = fcntl(s->primary_fd, F_GETFD), r = fcntl(s->render_fd, F_GETFD);
    if (p < 0 || r < 0 || !(p & FD_CLOEXEC) || !(r & FD_CLOEXEC))
        return DUO_OWNER_FD_POLICY;

    drmModePlaneResPtr planes = drmModeGetPlaneResources(s->primary_fd);
    uint32_t ids[2] = {0, 0};
    int valid = planes && planes->planes && planes->count_planes && planes->count_planes <= 128;
    for (uint32_t i = 0; valid && i < planes->count_planes; ++i) {
        drmModePlanePtr plane = drmModeGetPlane(s->primary_fd, planes->planes[i]);
        if (!plane) { valid = 0; break; }
        if (!plane->plane_id || plane->plane_id != planes->planes[i]) {
            drmModeFreePlane(plane);
            valid = 0;
            break;
        }
        const int k = plane->crtc_id == s->top_crtc && plane->fb_id == s->top_front_fb ? 0 :
                      plane->crtc_id == s->bottom_crtc && plane->fb_id == s->bottom_front_fb ? 1 : -1;
        if (k >= 0) {
            const int type = primary_plane(s->primary_fd, plane->plane_id);
            if (type < 0 || (type && ids[k])) valid = 0;
            else if (type) ids[k] = plane->plane_id;
        }
        drmModeFreePlane(plane);
    }
    if (planes) drmModeFreePlaneResources(planes);
    if (!valid || !ids[0] || !ids[1])
        return DUO_OWNER_UNQUALIFIED;
    const struct duo_owner_snapshot snap = {
        .primary_fd = s->primary_fd, .render_fd = s->render_fd,
        .leased_screen = s->leased_screen, .pending_flips = s->pending_flips,
        .top_plane = ids[0], .top_crtc = s->top_crtc,
        .bottom_plane = ids[1], .bottom_crtc = s->bottom_crtc, .modifier = s->modifier
    };
    return duo_try_owner_offscreen(&snap);
}
