#!/bin/sh
# SPDX-License-Identifier: MIT
set -eu
[ "$#" = 1 ] || { echo "usage: $0 LOCAL_PINNED_BANANALINUX_REPO" >&2; exit 2; }
upstream=$(cd "$1" && pwd)
src=$(cd "$(dirname "$0")" && pwd)
base=$(cd "$src/../.." && pwd)
pin=54123092f4cb8195d01b82ad12c880d35de059d0
tmp=$(mktemp -d "${TMPDIR:-/tmp}/easycast-ui-owner.XXXXXX")
trap 'rm -f "$tmp/mock" "$tmp/default.o" "$tmp/ui_owner_hook.o" "$tmp/display" "$tmp/"*.o "$tmp/ui/src/"*; rmdir "$tmp/ui/src" "$tmp/ui" "$tmp"' EXIT
mkdir -p "$tmp/ui/src"
for path in kms.cpp kms.h colors.h; do
    git -C "$upstream" show "$pin:ui/src/$path" > "$tmp/ui/src/$path"
done
for header in scanout.h plane-selection.h; do
    cp "$base/overlay/ui/src/$header" "$tmp/ui/src/$header"
done
cd "$tmp"
git apply --check --include='ui/src/kms.*' "$base/patches/0001-duo-lite.patch"
git apply --include='ui/src/kms.*' "$base/patches/0001-duo-lite.patch"
git apply --check "$src/0002-opt-in-ui-owner-trial.patch"
git apply "$src/0002-opt-in-ui-owner-trial.patch"
cflags=${NATIVE_CFLAGS:-$(pkg-config --cflags libdrm vulkan gbm)}
libs=${NATIVE_LIBS:-$(pkg-config --libs libdrm vulkan gbm)}
CW="-std=c11 -Wall -Wextra -Werror -pedantic"
CX="-std=gnu++17 -Wall -Wextra -Werror -ffunction-sections -fdata-sections"
"${CC:-cc}" $CW $cflags "$src/ui_owner_hook.c" "$src/test_ui_owner_hook.c" -o "$tmp/mock"
"$tmp/mock"
"${CXX:-c++}" $CX $cflags -c ui/src/kms.cpp -o default.o
if nm -C default.o | grep -F 'Display::easyCastOffscreenTrial'; then
    echo "EasyCast leaked into default UI build" >&2; exit 3
fi
for file in native_caps shared_format offscreen_import offscreen_pair owner_bridge ui_owner_hook; do
    "${CC:-cc}" $CW $cflags -DDUO_IN_PROCESS_OWNER -DDUO_WITH_OFFSCREEN_IMPORT \
        -ffunction-sections -fdata-sections -c "$src/$file.c" -o "$file.o"
done
if nm -u ui_owner_hook.o | grep -Ei 'drm(SetClientCap|SetMaster|ModeAtomicCommit|ModeCreateLease)|vkQueueSubmit|close|open|[[:space:]]dup'; then
    echo "Unexpected ownership or setting change in UI hook" >&2; exit 4
fi
"${CXX:-c++}" $CX $cflags -DBANANA_DUO_EASYCAST_OWNER_TRIAL -I"$src" -I"$tmp/ui/src" \
    ui/src/kms.cpp "$src/test_ui_owner_display.cc" native_caps.o shared_format.o offscreen_import.o \
    offscreen_pair.o owner_bridge.o ui_owner_hook.o -Wl,--gc-sections $libs -o "$tmp/display"
"$tmp/display"
