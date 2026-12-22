#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <inttypes.h>
#include <limits.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <sys/sysmacros.h>
#include <unistd.h>
#include <xf86drm.h>
#include <xf86drmMode.h>
#include <drm_fourcc.h>
#include <stdint.h>
#include <signal.h>
#include <vulkan/vulkan.h>
#include "import.inc"

static void deadline(int unused) {
    (void)unused;
    static const char msg[] = "EASYPSP_DUO_DENY probe-deadline\n";
    (void)write(STDERR_FILENO, msg, sizeof(msg)-1);
    _exit(78); /* the stock Ports owner closes its inherited lease on exit */
}

static int deny(const char *reason) {
    fprintf(stderr, "EASYPSP_DUO_DENY %s\n", reason);
    return 78;
}

static int owns(const drmModeObjectListRes *l, uint32_t id) {
    for (uint32_t i = 0; i < l->count; i++) if (l->objects[i] == id) return 1;
    return 0;
}

int main(int argc, char **argv) {
    if (argc != 2) return deny("lease-descriptor-required");
    char *end = NULL;
    errno = 0;
    long num = strtol(argv[1], &end, 10);
    if (errno || end == argv[1] || *end || num < 3 || num > INT_MAX)
        return deny("invalid-descriptor");
    int fd = (int)num;
    struct stat st;
    if (fstat(fd, &st) || !S_ISCHR(st.st_mode) || major(st.st_rdev) != 226u ||
        minor(st.st_rdev) >= 64) return deny("not-an-inherited-primary-drm-descriptor");
    /* Bounded ROM-free qualification. Kernel uninterruptible I/O is a device failure, not a pass. */
    if (signal(SIGALRM, deadline) == SIG_ERR) return deny("no-probe-deadline");
    alarm(12);
    drmVersionPtr v = drmGetVersion(fd);
    int msm = v && v->name_len == 3 && !memcmp(v->name, "msm", 3);
    if (v) drmFreeVersion(v);
    if (!msm) return deny("kernel-is-not-msm");
    uint64_t modifiers = 0;
    if (drmGetCap(fd, DRM_CAP_ADDFB2_MODIFIERS, &modifiers) || !modifiers)
        return deny("no-addfb2-modifier-support");
    drmModeObjectListPtr lease = drmModeGetLease(fd);
    if (!lease || lease->count < 3 || lease->count > 4) {
        if (lease) drmFree(lease);
        return deny("expected-single-panel-lease");
    }
    uint64_t prime = 0, dumb = 0;
    if (drmGetCap(fd, DRM_CAP_PRIME, &prime) || !(prime & DRM_PRIME_CAP_EXPORT) ||
        drmGetCap(fd, DRM_CAP_DUMB_BUFFER, &dumb) || !dumb) {
        drmFree(lease);
        return deny("KMS-dumb-or-PRIME-export-unavailable");
    }
    drmModeResPtr resources = drmModeGetResources(fd);
    if (!resources) { drmFree(lease); return deny("no-mode-resources"); }
    uint32_t crtc = 0, connector = 0, crtc_index = UINT32_MAX;
    for (int i = 0; i < resources->count_crtcs; i++) {
        if (!owns(lease, resources->crtcs[i])) continue;
        if (crtc) { crtc = 0; break; }
        crtc = resources->crtcs[i];
        crtc_index = (uint32_t)i;
    }
    unsigned relevant = 0;
    for (int i = 0; i < resources->count_connectors; i++) {
        if (!owns(lease, resources->connectors[i])) continue;
        ++relevant;
        drmModeConnectorPtr c = drmModeGetConnectorCurrent(fd, resources->connectors[i]);
        if (!c) continue;
        if (c->connector_type == DRM_MODE_CONNECTOR_DSI && c->connector_type_id == 1 &&
            c->connection == DRM_MODE_CONNECTED) {
            for (int j = 0; j < c->count_modes; j++) {
                if (c->modes[j].hdisplay != 1080 || c->modes[j].vdisplay != 1920) continue;
                for (int k = 0; k < c->count_encoders; k++) {
                    drmModeEncoderPtr e = drmModeGetEncoder(fd, c->encoders[k]);
                    if (!e) continue;
                    for (int l = 0; l < resources->count_crtcs && l < 32; l++) {
                        if (crtc && resources->crtcs[l] == crtc && (e->possible_crtcs & (1u << l)))
                            connector = c->connector_id;
                    }
                    drmModeFreeEncoder(e);
                }
            }
        }
        drmModeFreeConnector(c);
    }
    drmModeFreeResources(resources);
    int supported = 0;
    // Only an already-active stock mode; do not modeset from this probe.
    drmModeCrtcPtr active = crtc ? drmModeGetCrtc(fd, crtc) : NULL;
    int stock_mode = active && active->mode_valid &&
        active->mode.hdisplay == WIDTH && active->mode.vdisplay == HEIGHT;
    if (active) drmModeFreeCrtc(active);
    if (relevant == 1 && connector && crtc && crtc_index < 32 && stock_mode) {
        for (uint32_t i = 0; i < lease->count; i++) {
            if (lease->objects[i] == crtc || lease->objects[i] == connector) continue;
            drmModePlanePtr p = drmModeGetPlane(fd, lease->objects[i]);
            if (!p) continue;
            int compatible = 0;
            for (uint32_t j = 0; j < p->count_formats; j++) if (p->formats[j] == DRM_FORMAT_ABGR8888) compatible = 1;
            if (compatible && (p->possible_crtcs & (1u << crtc_index))) {
                drmModeObjectPropertiesPtr props = drmModeObjectGetProperties(fd,p->plane_id,DRM_MODE_OBJECT_PLANE);
                if (props) {
                    int primary = 0, linear = 0;
                    for (uint32_t j = 0; j < props->count_props; j++) {
                        drmModePropertyPtr prop = drmModeGetProperty(fd,props->props[j]);
                        if (!prop) continue;
                        if (!strcmp(prop->name, "type") &&
                             props->prop_values[j] == DRM_PLANE_TYPE_PRIMARY) primary = 1;
                        if (!strcmp(prop->name, "IN_FORMATS") && props->prop_values[j] &&
                             props->prop_values[j] <= UINT32_MAX) {
                            drmModePropertyBlobPtr blob = drmModeGetPropertyBlob(fd, (uint32_t)props->prop_values[j]);
                            if (blob) {
                                linear = abgr_linear_blob(blob->data, blob->length);
                                drmModeFreePropertyBlob(blob);
                            }
                        }
                        drmModeFreeProperty(prop);
                    }
                    if (primary && linear) ++supported;
                    drmModeFreeObjectProperties(props);
                }
            }
            drmModeFreePlane(p);
        }
    }
    drmFree(lease);
    if (supported != 1) return deny("no-unique-DSI-1-ABGR8888-LINEAR-primary-plane");
    printf("EASYPSP_DUO_KMS_METADATA_OK connector=DSI-1 mode=1080x1920 required_rotation=270 crtc=%" PRIu32 "\n", crtc);
    fflush(stdout);
    const char *reason = import_one(fd);
    if (reason) return deny(reason);
    alarm(0);
    puts("EASYPSP_DUO_TURNIP_IMPORT_OK format=ABGR8888 modifier=LINEAR buffers=1 draw=not_tested addfb=not_tested scanout=not_tested");
    return 0;
}
