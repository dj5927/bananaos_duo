/* SPDX-License-Identifier: MIT */
#ifndef DUO_EASYCAST_ACTIVE_PANELS_H
#define DUO_EASYCAST_ACTIVE_PANELS_H
#include <stdint.h>
#include <xf86drmMode.h>

/* All getters are read-only and use one already-authorized primary fd.
 * GetConnectorCurrent (not GetConnector) uses the current connector state
 * without forcing panel detection. No connector/encoder ID is hardcoded. */
struct duo_panel_ops {
    drmModeConnectorPtr (*connector)(int, uint32_t);
    drmModeEncoderPtr (*encoder)(int, uint32_t);
    drmModeCrtcPtr (*crtc)(int, uint32_t);
    void (*free_connector)(drmModeConnectorPtr);
    void (*free_encoder)(drmModeEncoderPtr);
    void (*free_crtc)(drmModeCrtcPtr);
};

static inline int duo_active_panels(int fd, const drmModeRes *r,
                                   uint32_t top, uint32_t bottom,
                                   const struct duo_panel_ops *ops)
{
    const uint32_t expected[2] = {top, bottom};
    uint32_t encoder_ids[2] = {0, 0}, connector_ids[2] = {0, 0};
    int idx[2] = {-1, -1};
    if (!top || !bottom || top == bottom || !r || !r->connectors || !r->crtcs ||
        r->count_connectors < 2 || r->count_connectors > 64 ||
        r->count_crtcs < 2 || r->count_crtcs > 32) return 0;
    for (int i = 0; i < r->count_crtcs; i++)
        for (int k = 0; k < 2; k++)
            if (r->crtcs[i] == expected[k]) {
                if (idx[k] >= 0) return 0;
                idx[k] = i;
            }
    if (idx[0] < 0 || idx[1] < 0) return 0;
    for (int i = 0; i < r->count_connectors; i++) {
        drmModeConnectorPtr c = ops->connector(fd, r->connectors[i]);
        if (!c) return 0;
        int k = -1;
        if (c->connector_type_id == 1) {
            if (c->connector_type == DRM_MODE_CONNECTOR_DSI) k = 0;
            if (c->connector_type == DRM_MODE_CONNECTOR_DisplayPort) k = 1;
        }
        int ok = c->connector_id == r->connectors[i] && c->connector_id;
        if (k >= 0 && ok) {
            int advertised = 0;
            if (c->encoders && c->count_encoders > 0 && c->count_encoders <= 64)
                for (int j = 0; j < c->count_encoders; j++)
                    advertised |= c->encoders[j] == c->encoder_id;
            ok = !encoder_ids[k] && c->connection == DRM_MODE_CONNECTED &&
                 c->encoder_id && advertised;
            drmModeEncoderPtr e = ok ? ops->encoder(fd, c->encoder_id) : NULL;
            ok = e && e->encoder_id == c->encoder_id && e->crtc_id == expected[k] &&
                 (e->possible_crtcs & (UINT32_C(1) << idx[k]));
            drmModeCrtcPtr p = ok ? ops->crtc(fd, e->crtc_id) : NULL;
            ok = p && p->crtc_id == expected[k] && p->mode_valid &&
                 p->mode.hdisplay == (k == 0 ? 1080 : 1280) &&
                 p->mode.vdisplay == (k == 0 ? 1920 : 960);
            if (ok) {
                encoder_ids[k] = e->encoder_id;
                connector_ids[k] = c->connector_id;
            }
            if (p) ops->free_crtc(p);
            if (e) ops->free_encoder(e);
        }
        ops->free_connector(c);
        if (!ok) return 0;
    }
    return encoder_ids[0] && encoder_ids[1] && encoder_ids[0] != encoder_ids[1] &&
           connector_ids[0] != connector_ids[1];
}
#endif
