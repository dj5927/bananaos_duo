#!/bin/sh
# SPDX-License-Identifier: MIT
set -eu
cd "$(dirname "$0")"
tmp=$(mktemp -d "${TMPDIR:-/tmp}/easycast-owner-bridge.XXXXXX")
trap 'rm -f "$tmp/mock" "$tmp/linked"; rmdir "$tmp"' EXIT
cflags=${NATIVE_CFLAGS:-$(pkg-config --cflags libdrm vulkan gbm)}
libs=${NATIVE_LIBS:-$(pkg-config --libs libdrm vulkan gbm)}
warnings="-std=c11 -Wall -Wextra -Werror -pedantic"
"${CC:-cc}" $warnings $cflags owner_bridge.c test_owner_bridge.c -o "$tmp/mock"
"$tmp/mock"
"${CC:-cc}" $warnings $cflags -DDUO_IN_PROCESS_OWNER -DDUO_WITH_OFFSCREEN_IMPORT -DTEST_REAL_OWNER_ENTRY \
    native_caps.c shared_format.c offscreen_import.c offscreen_pair.c owner_bridge.c test_owner_bridge.c $libs -o "$tmp/linked"
"$tmp/linked"
if nm -D "$tmp/linked" | grep -Ei 'drm(setmaster|dropmaster|modeatomiccommit|modepageflip|modesetcrtc|modecreatelease|modeaddfb)|vkQueueSubmit|[[:space:]](dup[23]?|setuid|seteuid|execv[^@]*|sendmsg)@'; then
    echo 'unexpected display or descriptor-transfer operation in the owner bridge'
    exit 3
fi
