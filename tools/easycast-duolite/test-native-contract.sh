#!/bin/sh
# SPDX-License-Identifier: MIT
set -eu
cd "$(dirname "$0")"
tmp=$(mktemp -d "${TMPDIR:-/tmp}/easycast-native-contract.XXXXXX")
trap 'rm -f "$tmp/test-panels" "$tmp/test-format" "$tmp/test-fence" "$tmp/native-caps" "$tmp/blocked"; rmdir "$tmp"' EXIT
target_cflags=${NATIVE_CFLAGS:-$(pkg-config --cflags libdrm vulkan)}
target_libs=${NATIVE_LIBS:-$(pkg-config --libs libdrm vulkan)}
warnings="-std=c11 -Wall -Wextra -Werror -pedantic"
"${CC:-cc}" $warnings $target_cflags shared_format.c test_shared_format.c -o "$tmp/test-format"
"$tmp/test-format"
"${CC:-cc}" $warnings $target_cflags test_active_panels.c -o "$tmp/test-panels"
"$tmp/test-panels"
"${CC:-cc}" $warnings fence_contract.c test_fence_contract.c -o "$tmp/test-fence"
"$tmp/test-fence"
"${CC:-cc}" $warnings $target_cflags shared_format.c native_caps.c $target_libs -o "$tmp/native-caps"
"$tmp/native-caps" --help
# Invalid CLI needs no UI, Vulkan or DRM fd, on any build host.
if "$tmp/native-caps" --query-borrowed-fds 3 3 10 20 11 21 >"$tmp/blocked" 2>&1; then
    echo 'malformed input unexpectedly passed'
    exit 2
fi
grep -F 'distinct-borrowed-nodes-planes-crtcs-required' "$tmp/blocked"
# The capability binary must not link queue submission or display writes.
if nm -D "$tmp/native-caps" | grep -E 'drm(SetMaster|DropMaster|ModeAtomicCommit|ModePageFlip|ModeSetCrtc)|vkQueueSubmit'; then
    echo 'unexpected display-write symbol in capability binary'
    exit 3
fi
