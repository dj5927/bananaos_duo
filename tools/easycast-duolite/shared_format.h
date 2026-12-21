/* SPDX-License-Identifier: MIT */
#ifndef EASYCAST_DUO_SHARED_FORMAT_H
#define EASYCAST_DUO_SHARED_FORMAT_H

#include <stddef.h>
#include <stdint.h>
#include <drm_fourcc.h>

#define DUO_FOURCC DRM_FORMAT_ABGR8888
#define DUO_MAX_MODIFIERS 128u

#ifdef __cplusplus
extern "C" {
#endif

struct duo_formats {
    uint64_t modifier[DUO_MAX_MODIFIERS];
    size_t count;
};

/* Fail closed on malformed, implicit, unsupported, or ambiguous format data. */
int duo_drm_formats(const void *blob, size_t size, uint32_t fourcc,
                    struct duo_formats *result);
int duo_common_formats(const struct duo_formats *top,
                       const struct duo_formats *bottom,
                       struct duo_formats *result);
int duo_format_add(struct duo_formats *formats, uint64_t modifier);

#ifdef __cplusplus
}
#endif

#endif
