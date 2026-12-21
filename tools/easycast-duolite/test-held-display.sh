#!/bin/sh
# SPDX-License-Identifier: MIT
set -eu
[ "$#" = 2 ] && [ "$1" = --synthetic-only ] ||
    { echo "usage: $0 --synthetic-only LOCAL_PINNED_BANANALINUX_REPO" >&2; exit 2; }
base=$(cd "$(dirname "$0")" && pwd)
repo=$(cd "$base/../.." && pwd)
u=$(cd "$2" && pwd)
upstream=54123092f4cb8195d01b82ad12c880d35de059d0
release=4e1a00505dc23f505001aeccf03e8934ed9e9840
tmp=$(mktemp -d "${TMPDIR:-/tmp}/easycast-held-source.XXXXXX")
trap 'rm -rf "$tmp"' EXIT
mkdir "$tmp/ui"
mkdir "$tmp/ui/src"
for path in kms.cpp main.cpp bovl.h bovl.c; do
    git -C "$u" show "$upstream:ui/src/$path" > "$tmp/ui/src/$path"
done
cd "$tmp"
git init -q
git -C "$repo" ls-tree -r --name-only "$release" patches |
    LC_ALL=C sort | while IFS= read -r patch; do
        git -C "$repo" show "$release:$patch" > layer.patch
        git apply --include='ui/src/kms.cpp' --include='ui/src/main.cpp' layer.patch
    done
# Real stock Display::lease body. Its libdrm create-lease call is substituted
# by a local descriptor fixture; no modeset, graphics or input call is linked.
sed -n '/^[[:space:]]*int Display::lease(int s)/,/^[[:space:]]*}[[:space:]]*$/p' ui/src/kms.cpp > stock-lease.inc
# Verify the existing Dreamcast launch classification and teardown ordering.
python3 -B "$base/audit-held-display.py" ui/src/main.cpp stock-lease.inc
"${CC:-cc}" -std=c11 -O2 -Wall -Wextra -Werror -Iui/src -c ui/src/bovl.c -o bovl.o
"${CXX:-c++}" -std=gnu++17 -O2 -Wall -Wextra -Werror -Iui/src -I"$tmp" \
    "$base/test-held-display.cc" bovl.o -o test-held-display
if [ -n "${HELD_TEST_RUNNER:-}" ]; then timeout 30 "$HELD_TEST_RUNNER" ./test-held-display; else timeout 30 ./test-held-display; fi
