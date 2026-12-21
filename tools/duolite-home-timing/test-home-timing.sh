#!/bin/sh
set -eu
[ "$#" = 2 ] && [ "$1" = --synthetic-only ] ||
    { echo "usage: $0 --synthetic-only LOCAL_PINNED_BANANALINUX_REPO" >&2; exit 2; }
upstream=$(cd "$2" && pwd)
src=$(cd "$(dirname "$0")" && pwd)
repo=$(cd "$src/../.." && pwd)
pin=54123092f4cb8195d01b82ad12c880d35de059d0
tmp=$(mktemp -d "${TMPDIR:-/tmp}/duolite-home-timing.XXXXXX")
trap 'rm -rf "$tmp"' EXIT
mkdir -p "$tmp/ui/src"
for path in kms.cpp kms.h colors.h main.cpp; do
    git -C "$upstream" show "$pin:ui/src/$path" > "$tmp/ui/src/$path"
done
mkdir -p "$tmp/stock/ui/src"
cp "$tmp/ui/src/"* "$tmp/stock/ui/src/"
for header in scanout.h plane-selection.h; do
    git -C "$repo" show "4e1a00505dc23f505001aeccf03e8934ed9e9840:overlay/ui/src/$header" > "$tmp/stock/ui/src/$header"
done
(
    cd "$tmp/stock"
    git init -q
    for patch in "$repo"/patches/000*.patch "$repo"/patches/001[012]*.patch; do
        git apply --include='ui/src/kms.cpp' --include='ui/src/kms.h' --include='ui/src/main.cpp' "$patch"
    done
)
for header in scanout.h plane-selection.h home-timing.h; do
    cp "$repo/overlay/ui/src/$header" "$tmp/ui/src/$header"
done
cd "$tmp"
git init -q
for patch in "$repo"/patches/*.patch; do
    git apply --include='ui/src/kms.cpp' --include='ui/src/kms.h' --include='ui/src/main.cpp' "$patch"
done
# No test-only back doors are added to production headers.
for p in ui/src stock/ui/src; do
    sed '/^[[:space:]]*private:$/a\        friend struct HomeTimingFixture;' "$p/kms.h" > "$p/kms-fixture.h"
    mv "$p/kms-fixture.h" "$p/kms.h"
done

flags=${NATIVE_CFLAGS:-$(pkg-config --cflags libdrm)}
libs=${NATIVE_LIBS:-$(pkg-config --libs libdrm)}
for path in stock/ui/src ui/src; do
    [ "$path" = ui/src ] && stock="" || stock="-DHOMETIMING_STOCK"
    "${CXX:-c++}" -std=gnu++17 -O2 -Wall -Wextra -Werror -ffunction-sections -fdata-sections \
        $flags $stock -I"$path" "$path/kms.cpp" "$src/test-home-timing.cc" -Wl,--gc-sections,--wrap=clock_gettime $libs -o "$tmp/test"
    if [ -n "${UI_TEST_RUNNER:-}" ]; then "$UI_TEST_RUNNER" "$tmp/test"; else "$tmp/test"; fi
done
