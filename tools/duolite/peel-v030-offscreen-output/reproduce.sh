#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-or-later
set -eu
[ "$#" -eq 5 ] || exit 78
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
asset=$(realpath "$1")
lower=$(realpath "$2")
dry=$(realpath "$3")
pair=$(realpath "$4")
out=$(realpath -m "$5")
[ ! -e "$out" ] || exit 78
: "${CROSS_CC:?AArch64 compiler}" "${QEMU_ARM64:?qemu-aarch64}" "${DRM_HEADERS:?libdrm headers}" \
  "${SYS_HEADERS:?ALSA/png/FreeType headers}" "${EGL_HEADERS:?EGL/GLES3/KHR headers}"
[ "$("$CROSS_CC" -dumpmachine)" = aarch64-buildroot-linux-gnu ] || exit 78
printf '%s  %s\n' 303c66e3338fe23d584dd3a5107d1940c7a215b4247d03b459fa83937156268d "$asset" | sha256sum -c -
printf '%s  %s\n' f9e6664d8313a4923db813f7c320e17be89d8e574542a0f802913a8f4c9e0712 "$lower" | sha256sum -c -
printf '%s  %s\n' bd164bb9302193ca85f3316f2ba8c2be88cda1457b812fe8ad638cdc127d2fc8 "$dry" | sha256sum -c -
mkdir -p "$out/src"
src="$out/src"
tar ztf "$asset" | grep -E '^\./standalone/(play-card|front|include|state)/[^/]+\.h$|^\./standalone/front/peel\.c$|^\./zest/(light/)?[^/]+\.h$|^\./core/externals/xxHash/xxhash\.h$|^\./core/externals/libretro-common/libretro-common/include/libretro\.h$' > "$out/members"
tar xf "$asset" -C "$src" -T "$out/members"
canonical="$src/standalone/front/peel.c"
printf '%s  %s\n' c99d1e9a3fa009c1337954d36767fe41b463705e4210c372efae86878b9207d0 "$canonical" | sha256sum -c -
sed -n '/^static void screen_rect(int s,/,/^}/p' "$canonical" > "$out/official-screen-rect.inc"
[ "$(wc -l < "$out/official-screen-rect.inc")" -eq 5 ]
patch -d "$src" -p1 --batch --fuzz=0 < "$lower"
patch -d "$src" -p1 --batch --fuzz=0 < "$dry"
patch -d "$src" -p1 --batch --fuzz=0 < "$here/0003-peel-v030-duolite-offscreen-qa-entry.patch"
cc=${CC:-cc}
compile_frontend() {
    "$1" -std=gnu11 -O2 -DPEEL_DUOLITE_OFFSCREEN_QA -ffunction-sections -fdata-sections \
        -I"$here" -I"$src/standalone/play-card" -I"$src/standalone/include" -I"$src/zest" \
        -I"$src/core/externals/libretro-common/libretro-common/include" -I"$src/core/externals/xxHash" \
        -I"$DRM_HEADERS" -I"$DRM_HEADERS/libdrm" -I"$SYS_HEADERS" -I"$SYS_HEADERS/freetype2" \
        -c "$canonical" -o "$2"
}
compile_frontend "$CROSS_CC" "$out/official-front-aarch64.o"
readelf -h "$out/official-front-aarch64.o" | grep 'AArch64'
compile_frontend "$cc" "$out/official-front-host.o"
"$cc" -std=c11 -O2 -Wall -Wextra -Werror -fsanitize=undefined -fno-sanitize-recover=all \
    -I"$pair" -I"$EGL_HEADERS" -Wl,--gc-sections "$out/official-front-host.o" \
    "$here/readback.c" "$here/egl-offscreen-qa.c" "$pair/owned_pair_api.c" \
    -l:libEGL.so.1 -l:libGLESv2.so.2 -o "$out/offscreen-host"
nm "$out/offscreen-host" > "$out/offscreen-host.symbols"
if grep -Eq '\b(drm_open|egl_open|bufs_make|input_open|retro_load_game|drmDropMaster)\b' "$out/offscreen-host.symbols"; then exit 79; fi
export PEEL_LOG="$out/never.log" PEEL_SAVE="$out/never-save" PEEL_SYSTEM="$out/never-system" \
       PEEL_VK_DIRECT=1 BANANA_DRM_LEASE_FD=3 MESA_SHADER_CACHE_DISABLE=true XDG_CACHE_HOME="$out/never-cache"
# Only run the software probe on an environment with no DRM device.
test ! -e /dev/dri
timeout 20s "$out/offscreen-host" --duolite-no-rom-offscreen-smoke 3</dev/null >"$out/offscreen-host.log" 2>&1
grep 'PEEL030_EGL_FBO_OK' "$out/offscreen-host.log"
grep 'PEEL030_OWNER_READBACK_OK' "$out/offscreen-host.log"
r=0; timeout 20s "$out/offscreen-host" --duolite-no-rom-offscreen-smoke /never/open/rom.3ds || r=$?
[ "$r" = 78 ]
r=0; timeout 20s "$out/offscreen-host" || r=$?
[ "$r" = 78 ]
r=0; MESA_LOADER_DRIVER_OVERRIDE=invalid-peel-driver GALLIUM_DRIVER=invalid-peel-driver \
    timeout 20s "$out/offscreen-host" --duolite-no-rom-offscreen-smoke >"$out/renderer-denied.log" 2>&1 || r=$?
[ "$r" = 79 ]
if grep -q 'PEEL030_OWNER_READBACK_OK' "$out/renderer-denied.log"; then exit 79; fi
test ! -e "$PEEL_LOG" && test ! -e "$PEEL_SAVE" && test ! -e "$PEEL_SYSTEM" && test ! -e "$XDG_CACHE_HOME"
"$CROSS_CC" -march=armv8-a -mtune=cortex-a73 -static -std=c11 -O2 -Wall -Wextra -Werror \
    -I"$pair" -I"$out" "$here/readback-arm-fixture.c" "$here/readback.c" "$pair/owned_pair_api.c" \
    -o "$out/readback-arm"
timeout 20s "$QEMU_ARM64" -cpu cortex-a72 -strace "$out/readback-arm" --rom-free-readback-fixture >"$out/readback-arm.trace" 2>&1
grep 'PEEL030_READBACK_FIXTURE_OK' "$out/readback-arm.trace"
if grep -Eq 'openat\(|ioctl\(|mkdir(at)?\(' "$out/readback-arm.trace"; then exit 79; fi
sha256sum "$out/official-front-aarch64.o" "$out/offscreen-host" "$out/readback-arm"
