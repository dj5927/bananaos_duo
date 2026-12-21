/* SPDX-License-Identifier: MIT */
#include "shared_format.h"
#include <drm_mode.h>
#include <string.h>

static int range_ok(size_t length, size_t offset, size_t count, size_t item)
{
    return offset <= length && count <= (length - offset) / item;
}

int duo_format_add(struct duo_formats *formats, uint64_t modifier)
{
    if (!formats || formats->count > DUO_MAX_MODIFIERS ||
        modifier == DRM_FORMAT_MOD_INVALID)
        return 0;
    for (size_t i = 0; i < formats->count; ++i)
        if (formats->modifier[i] == modifier)
            return 1;
    if (formats->count == DUO_MAX_MODIFIERS)
        return 0;
    formats->modifier[formats->count++] = modifier;
    return 1;
}

int duo_drm_formats(const void *blob, size_t size, uint32_t fourcc,
                    struct duo_formats *result)
{
    struct drm_format_modifier_blob header;
    struct duo_formats found = {0};
    unsigned idx = 0, matches = 0;
    if (!result)
        return 0;
    result->count = 0;
    if (!blob || size < sizeof(header) || size > 1024u*1024u)
        return 0;
    const unsigned char *bytes = blob;
    memcpy(&header, bytes, sizeof(header));
    if (header.version != 1 || header.flags != 0 ||
        !header.count_formats || header.count_formats > 4096 ||
        !header.count_modifiers || header.count_modifiers > 4096 ||
        header.formats_offset < sizeof(header) ||
        !range_ok(size, header.formats_offset, header.count_formats, sizeof(uint32_t)) ||
        header.modifiers_offset < header.formats_offset + sizeof(uint32_t)*header.count_formats ||
        !range_ok(size, header.modifiers_offset, header.count_modifiers,
                  sizeof(struct drm_format_modifier)))
        return 0;
    for (unsigned i = 0; i < header.count_formats; ++i) {
        uint32_t fmt;
        memcpy(&fmt, bytes + header.formats_offset + i*sizeof(fmt), sizeof(fmt));
        if (fmt == fourcc) {
            idx = i;
            ++matches;
        }
    }
    if (matches != 1)
        return 0;
    for (unsigned i = 0; i < header.count_modifiers; ++i) {
        struct drm_format_modifier m;
        memcpy(&m, bytes + header.modifiers_offset + i*sizeof(m), sizeof(m));
        if (m.pad != 0 || !m.formats || m.offset >= header.count_formats)
            return 0;
        const unsigned remaining = header.count_formats - m.offset;
        if (remaining < 64 && (m.formats >> remaining))
            return 0;
        if (idx >= m.offset && idx - m.offset < 64 &&
            (m.formats & (UINT64_C(1) << (idx - m.offset)))) {
            if (!duo_format_add(&found, m.modifier))
                return 0;
        }
    }
    if (!found.count)
        return 0;
    *result = found;
    return 1;
}

int duo_common_formats(const struct duo_formats *top,
                       const struct duo_formats *bottom,
                       struct duo_formats *result)
{
    struct duo_formats matched = {0};
    if (!result || !top || !bottom || top->count > DUO_MAX_MODIFIERS ||
        bottom->count > DUO_MAX_MODIFIERS || result == top || result == bottom)
        return 0;
    result->count = 0;
    for (size_t t = 0; t < top->count; ++t)
        for (size_t b = 0; b < bottom->count; ++b)
            if (top->modifier[t] == bottom->modifier[b] &&
                !duo_format_add(&matched, top->modifier[t]))
                return 0;
    if (!matched.count)
        return 0;
    *result = matched;
    return 1;
}
