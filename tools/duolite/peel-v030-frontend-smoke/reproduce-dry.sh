#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-or-later
# Existing ARM64 SDK + exact official sources only; ROM-free frontend branch.
set -eu
[ "$#" -eq 3 ] || exit 78
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
asset=$(realpath "$1")
old=$(realpath "$2") # exact reviewed 0001 lower-touch patch
out=$(realpath -m "$3")
[ ! -e "$out" ] || exit 78
: "${CROSS_CC:?existing AArch64 GCC}" "${QEMU_ARM64:?qemu-aarch64}" \
  "${DRM_HEADERS:?libdrm target include directory}" "${SYS_HEADERS:?target ALSA/png/FreeType include directory}"
[ "$("$CROSS_CC" -dumpmachine)" = aarch64-buildroot-linux-gnu ] || exit 78
printf '%s  %s\n' 303c66e3338fe23d584dd3a5107d1940c7a215b4247d03b459fa83937156268d "$asset" | sha256sum -c -
printf '%s  %s\n' f9e6664d8313a4923db813f7c320e17be89d8e574542a0f802913a8f4c9e0712 "$old" | sha256sum -c -
mkdir -p "$out/src"
tar ztf "$asset" | grep -E '^\./standalone/(play-card|front|include|state)/[^/]+\.h$|^\./standalone/front/peel\.c$|^\./zest/(light/)?[^/]+\.h$|^\./core/externals/xxHash/xxhash\.h$|^\./core/externals/libretro-common/libretro-common/include/libretro\.h$' > "$out/header-members"
tar xf "$asset" -C "$out/src" -T "$out/header-members"
patch -d "$out/src" -p1 --batch --fuzz=0 < "$old"
patch -d "$out/src" -p1 --batch --fuzz=0 < "$here/0002-peel-v030-duolite-frontend-dry-entry.patch"
src="$out/src"
"$CROSS_CC" -march=armv8-a -mtune=cortex-a73 -O2 -std=gnu11 \
  -DPEEL_DUOLITE_DRY_START_QA -ffunction-sections -fdata-sections \
  -I"$src/standalone/play-card" -I"$src/standalone/include" -I"$src/zest" \
  -I"$src/core/externals/libretro-common/libretro-common/include" -I"$src/core/externals/xxHash" \
  -I"$DRM_HEADERS" -I"$DRM_HEADERS/libdrm" -I"$SYS_HEADERS" -I"$SYS_HEADERS/aarch64-linux-gnu" -I"$SYS_HEADERS/freetype2" \
  -c "$src/standalone/front/peel.c" -o "$out/frontend-arm.o"
"$CROSS_CC" -static -Wl,--gc-sections "$out/frontend-arm.o" -o "$out/peel030-frontend-dry-arm" -lm
QA="$out/peel030-frontend-dry-arm"
readelf -h "$QA" | grep AArch64
! readelf -d "$QA" | grep NEEDED
case "$(nm "$QA" | grep -E '\b(drm_open|egl_open|bufs_make|input_open|retro_load_game)\b' || :) " in
' ') ;; *) exit 78;;
esac
PEEL_LOG="$out/must-not-exist.log" PEEL_SAVE="$out/must-not-exist-save" \
 "$QEMU_ARM64" -cpu cortex-a72 -strace "$QA" --duolite-no-rom-smoke >"$out/smoke.trace" 2>&1
grep 'PEEL030_FRONTEND_DRY_START_OK' "$out/smoke.trace"
r=0
PEEL_LOG="$out/must-not-exist.log" PEEL_SAVE="$out/must-not-exist-save" PEEL_RENDERER=vulkan BANANA_DRM_LEASE_FD=3 \
 "$QEMU_ARM64" -cpu cortex-a72 -strace "$QA" /dev/null /never/open/donor.3ds 3</dev/null >"$out/deny-rom.trace" 2>&1 || r=$?
[ "$r" = 78 ]
r=0; "$QEMU_ARM64" -cpu cortex-a72 "$QA" || r=$?; [ "$r" = 78 ]
! grep -Eq 'openat\(|ioctl\(|mkdir(at)?\(' "$out/smoke.trace" "$out/deny-rom.trace"
test ! -e "$out/must-not-exist.log" && test ! -e "$out/must-not-exist-save"
sha256sum "$QA"
