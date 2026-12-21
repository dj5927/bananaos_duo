#!/bin/sh
# SPDX-License-Identifier: MIT
set -eu
cd "$(dirname "$0")"
tmp=$(mktemp -d "${TMPDIR:-/tmp}/easycast-offscreen-optin.XXXXXX")
trap 'rm -f "$tmp/probe" "$tmp/pair" "$tmp/blocked"; rmdir "$tmp"' EXIT
cflags=${NATIVE_CFLAGS:-$(pkg-config --cflags libdrm vulkan gbm)}
libs=${NATIVE_LIBS:-$(pkg-config --libs libdrm vulkan gbm)}
warnings="-std=c11 -Wall -Wextra -Werror -pedantic"
"${CC:-cc}" $warnings $cflags offscreen_pair.c test_offscreen_pair.c -o "$tmp/pair"
"$tmp/pair"
"${CC:-cc}" $warnings $cflags -DDUO_WITH_OFFSCREEN_IMPORT shared_format.c native_caps.c offscreen_import.c offscreen_pair.c $libs -o "$tmp/probe"
"$tmp/probe" --help | grep -F -- '--check-offscreen-buffers'
if "$tmp/probe" --check-offscreen-buffers 3 4 10 20 11 21 -0x1 >"$tmp/blocked" 2>&1; then exit 2; fi
grep -F 'explicit-hex-modifier-required' "$tmp/blocked"
if "$tmp/probe" --check-offscreen-buffers 3 3 10 20 11 21 0x0 >"$tmp/blocked" 2>&1; then exit 2; fi
grep -F 'distinct-borrowed-nodes-planes-crtcs-required' "$tmp/blocked"
if nm -D "$tmp/probe" | grep -Ei 'drm(setmaster|dropmaster|modeatomiccommit|modepageflip|modesetcrtc|modecreatelease|modeaddfb)|vkQueueSubmit'; then
    echo 'unexpected display operation or queue submission in opt-in probe'
    exit 3
fi
