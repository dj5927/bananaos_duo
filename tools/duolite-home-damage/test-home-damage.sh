#!/bin/sh
set -eu
[ "$#" = 2 ] && [ "$1" = --synthetic-only ] ||
    { echo "usage: $0 --synthetic-only LOCAL_PINNED_BANANALINUX_REPO" >&2; exit 2; }
upstream=$(cd "$2" && pwd)
src=$(cd "$(dirname "$0")" && pwd)
repo=$(cd "$src/../.." && pwd)
pin=54123092f4cb8195d01b82ad12c880d35de059d0
tmp=$(mktemp -d "${TMPDIR:-/tmp}/duolite-home-damage.XXXXXX")
trap 'rm -rf "$tmp"' EXIT
mkdir -p "$tmp/ui/src"
for path in kms.cpp kms.h colors.h main.cpp; do
    git -C "$upstream" show "$pin:ui/src/$path" > "$tmp/ui/src/$path"
done
for header in scanout.h plane-selection.h home-timing.h; do
    cp "$repo/overlay/ui/src/$header" "$tmp/ui/src/$header"
done
# Generate a byte-for-byte stock alpha.65 renderer reference under an
# independent name, from the exact ancestor commit.
git -C "$repo" show 4e1a00505dc23f505001aeccf03e8934ed9e9840:overlay/ui/src/scanout.h |
    sed 's/namespace banana/namespace reference/' > "$tmp/reference.h"
cd "$tmp"
git init -q
for patch in "$repo"/patches/*.patch; do
    git apply --include='ui/src/kms.cpp' --include='ui/src/kms.h' --include='ui/src/main.cpp' "$patch"
done
# No test-only back doors are added to production headers.
sed '/^[[:space:]]*private:$/a\        friend struct HomeDamageFixture;' ui/src/kms.h > ui/src/kms-fixture.h
mv ui/src/kms-fixture.h ui/src/kms.h

flags=${NATIVE_CFLAGS:-$(pkg-config --cflags libdrm)}
libs=${NATIVE_LIBS:-$(pkg-config --libs libdrm)}
"${CXX:-c++}" -std=gnu++17 -O2 -Wall -Wextra -Werror -ffunction-sections -fdata-sections \
    $flags -I"$tmp" -Iui/src ui/src/kms.cpp "$src/test-home-damage.cc" -Wl,--gc-sections $libs -o "$tmp/test"
if [ -n "${UI_TEST_RUNNER:-}" ]; then "$UI_TEST_RUNNER" "$tmp/test"; else "$tmp/test"; fi
