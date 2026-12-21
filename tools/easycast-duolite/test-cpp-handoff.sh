#!/bin/sh
# SPDX-License-Identifier: MIT
set -eu
cd "$(dirname "$0")"
tmp=$(mktemp -d "${TMPDIR:-/tmp}/easycast-cpp-handoff.XXXXXX")
trap 'rm -f "$tmp/shared_format.o" "$tmp/fence_contract.o" "$tmp/offscreen_import.o" "$tmp/queue_sync.o" "$tmp/test-handoff"; rmdir "$tmp"' EXIT
target_cflags=${NATIVE_CFLAGS:-$(pkg-config --cflags libdrm vulkan gbm)}
target_libs=${NATIVE_LIBS:-$(pkg-config --libs libdrm vulkan gbm)}
for f in shared_format fence_contract offscreen_import queue_sync; do
    "${CC:-cc}" -std=c11 -Wall -Wextra -Werror -pedantic $target_cflags -c "$f.c" -o "$tmp/$f.o"
done
"${CXX:-c++}" -std=c++17 -Wall -Wextra -Werror -pedantic $target_cflags test_cpp_handoff.cc \
    "$tmp/shared_format.o" "$tmp/fence_contract.o" "$tmp/offscreen_import.o" "$tmp/queue_sync.o" \
    $target_libs -o "$tmp/test-handoff"
"$tmp/test-handoff"
