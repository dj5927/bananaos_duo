#!/bin/sh
# SPDX-License-Identifier: MIT
set -eu
cd "$(dirname "$0")"
tmp=$(mktemp -d "${TMPDIR:-/tmp}/easycast-offscreen-contract.XXXXXX")
trap 'rm -f "$tmp/test-native" "$tmp/test-mock" "$tmp/test-queue"; rmdir "$tmp"' EXIT
target_cflags=${NATIVE_CFLAGS:-$(pkg-config --cflags libdrm vulkan gbm)}
target_libs=${NATIVE_LIBS:-$(pkg-config --libs libdrm vulkan gbm)}
warnings="-std=c11 -Wall -Wextra -Werror -pedantic"
"${CC:-cc}" $warnings $target_cflags offscreen_import.c test_offscreen_import.c $target_libs -o "$tmp/test-native"
"$tmp/test-native"
"${CC:-cc}" $warnings $target_cflags offscreen_import.c test_offscreen_mock.c \
    -Wl,--wrap=fstat64,--wrap=fcntl64,--wrap=lseek64,--wrap=close -o "$tmp/test-mock"
"$tmp/test-mock"
"${CC:-cc}" $warnings $target_cflags queue_sync.c test_queue_sync.c -Wl,--wrap=fcntl,--wrap=close -o "$tmp/test-queue"
"$tmp/test-queue"
if nm -D "$tmp/test-native" | grep -E 'drm(SetMaster|DropMaster|ModeAtomicCommit|ModePageFlip|ModeSetCrtc)|vkQueueSubmit'; then
    echo 'unexpected display-write or queue-submit symbol in off-screen import adapter'
    exit 3
fi
