#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <drm_mode.h>
#include <drm_fourcc.h>
#define EASYPSP_LAYOUT_UNIT_TEST
#include "import.inc"
int main(void) {
    struct {
        struct drm_format_modifier_blob h;
        uint32_t formats[2];
        struct drm_format_modifier modifiers[2];
    } f = {0};
    f.h.version = FORMAT_BLOB_CURRENT;
    f.h.count_formats = f.h.count_modifiers = 2;
    f.h.formats_offset = sizeof(f.h);
    f.h.modifiers_offset = sizeof(f.h) + sizeof(f.formats);
    f.formats[0] = DRM_FORMAT_XRGB8888;
    f.formats[1] = DRM_FORMAT_ABGR8888;
    f.modifiers[0].formats = 2;
    assert(abgr_linear_blob(&f, sizeof(f)) == 1);
    f.modifiers[0].pad = 1;
    assert(!abgr_linear_blob(&f, sizeof(f)));
    f.modifiers[0].pad = 0;
    f.modifiers[0].modifier = 99;
    assert(!abgr_linear_blob(&f, sizeof(f)));
    f.modifiers[0].modifier = 0;
    f.modifiers[0].offset = 1;
    assert(!abgr_linear_blob(&f, sizeof(f)));  /* bit 1 is now index 2 */
    f.modifiers[0].formats = 1;
    assert(abgr_linear_blob(&f, sizeof(f)));
    assert(!abgr_linear_blob(&f, sizeof(f)-1));
    f.h.modifiers_offset = f.h.formats_offset;
    assert(!abgr_linear_blob(&f, sizeof(f)));
    f.h.modifiers_offset = sizeof(f.h) + sizeof(f.formats);
    f.h.count_modifiers = UINT32_MAX;
    assert(!abgr_linear_blob(&f, sizeof(f)));
    f.h.count_modifiers = 2;
    f.h.count_formats = UINT32_MAX;
    assert(!abgr_linear_blob(&f, sizeof(f)));
    f.h.count_formats = 2;
    f.h.version++;
    assert(!abgr_linear_blob(&f, sizeof(f)));
    assert(!abgr_linear_blob(NULL, 0));
    puts("PASS 11 ABGR8888 LINEAR modifier checks");
}
