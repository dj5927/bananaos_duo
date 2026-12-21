/* SPDX-License-Identifier: MIT */
#include "shared_format.h"
#include <drm_mode.h>
#include <assert.h>
#include <stdio.h>
#include <string.h>

struct sample {
    struct drm_format_modifier_blob header;
    uint32_t fmt[70];
    struct drm_format_modifier entries[2];
};

static struct sample make(uint64_t a, uint64_t b)
{
    struct sample s = {0};
    s.header.version = 1;
    s.header.count_formats = 70;
    s.header.formats_offset = offsetof(struct sample, fmt);
    s.header.count_modifiers = 2;
    s.header.modifiers_offset = offsetof(struct sample, entries);
    s.fmt[65] = DUO_FOURCC;
    s.entries[0].offset = 64;
    s.entries[0].formats = 2;
    s.entries[0].modifier = a;
    s.entries[1] = s.entries[0];
    s.entries[1].modifier = b;
    return s;
}

int main(void)
{
    struct sample left = make(0, 12), right = make(3, 12);
    struct duo_formats top, bottom, common;
    assert(duo_drm_formats(&left, sizeof(left), DUO_FOURCC, &top) && top.count == 2);
    assert(duo_drm_formats(&right, sizeof(right), DUO_FOURCC, &bottom) && bottom.count == 2);
    assert(duo_common_formats(&top, &bottom, &common) && common.count == 1 && common.modifier[0] == 12);
    /* No assumed linear buffer when it wasn't accepted by both panels. */
    right = make(50, 51);
    assert(duo_drm_formats(&right, sizeof(right), DUO_FOURCC, &bottom));
    assert(!duo_common_formats(&top, &bottom, &common) && common.count == 0);
    /* Short, duplicate format, overflow, implicit and out-of-range bits. */
    assert(!duo_drm_formats(&left, sizeof(left)-1, DUO_FOURCC, &top) && top.count == 0);
    left.fmt[1] = DUO_FOURCC;
    assert(!duo_drm_formats(&left, sizeof(left), DUO_FOURCC, &top));
    left.fmt[1] = 0;
    left.header.modifiers_offset = UINT32_MAX;
    assert(!duo_drm_formats(&left, sizeof(left), DUO_FOURCC, &top));
    left = make(DRM_FORMAT_MOD_INVALID, 12);
    assert(!duo_drm_formats(&left, sizeof(left), DUO_FOURCC, &top));
    left = make(0, 12);
    left.entries[0].formats |= UINT64_C(1)<<60;
    assert(!duo_drm_formats(&left, sizeof(left), DUO_FOURCC, &top));
    left = make(0, 12);
    unsigned char unaligned[sizeof(left)+1];
    memcpy(unaligned+1, &left, sizeof(left));
    assert(duo_drm_formats(unaligned+1, sizeof(left), DUO_FOURCC, &top));
    puts("shared modifier mock: intersection, no linear fallback, and malformed/unaligned DRM blobs verified");
    return 0;
}
