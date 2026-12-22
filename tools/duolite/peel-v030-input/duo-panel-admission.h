/* SPDX-License-Identifier: MIT
 * Pure admission of an owner-validated DRM metadata snapshot.
 * No environment authority, opening KMS, mode-setting or input. */
#ifndef PEEL030_DUO_PANEL_ADMISSION_H
#define PEEL030_DUO_PANEL_ADMISSION_H
#include <stdint.h>
#include <stddef.h>
#include <string.h>
struct peel_duo_panel {
    const char *name;
    uint32_t connector, crtc, primary;
    unsigned width, height, rotation, lower_touch;
};
static inline int peel_duo_panel_admit(const struct peel_duo_panel p[2],
                                        const uint32_t *lease, size_t n) {
    if (!p || !lease || n!=6 || !p[0].name || !p[1].name) return 0;
    if (strcmp(p[0].name,"DSI-1") || strcmp(p[1].name,"DP-1") ||
        p[0].width!=1080 || p[0].height!=1920 || p[0].rotation!=270 || p[0].lower_touch ||
        p[1].width!=1280 || p[1].height!=960 || p[1].rotation || !p[1].lower_touch) return 0;
    uint32_t need[]={p[0].connector,p[0].crtc,p[0].primary,p[1].connector,p[1].crtc,p[1].primary};
    for(size_t i=0;i<n;i++) {
        unsigned matches=0;
        if (!need[i]) return 0;
        for(size_t j=0;j<i;j++) if(need[j]==need[i]) return 0;
        for(size_t j=0;j<n;j++) matches+=need[i]==lease[j];
        if (matches!=1) return 0;
    }
    return 1;
}
#endif
