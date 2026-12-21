#!/bin/sh
# SPDX-License-Identifier: MIT
set -eu
[ "$#" = 2 ] && [ "$1" = --synthetic-only ] ||
    { echo "usage: $0 --synthetic-only LOCAL_PINNED_BANANALINUX_REPO" >&2; exit 2; }
upstream=$(cd "$2" && pwd)
src=$(cd "$(dirname "$0")" && pwd)
base=$(cd "$src/../.." && pwd)
pin=54123092f4cb8195d01b82ad12c880d35de059d0
tmp=$(mktemp -d "${TMPDIR:-/tmp}/easycast-ui-cohort.XXXXXX")
trap 'rm -f "$tmp/ui/src/"* "$tmp/"*.o "$tmp/cohort"; rmdir "$tmp/ui/src" "$tmp/ui" "$tmp"' EXIT
mkdir -p "$tmp/ui/src"
for path in kms.cpp kms.h colors.h; do
    git -C "$upstream" show "$pin:ui/src/$path" > "$tmp/ui/src/$path"
done
for header in scanout.h plane-selection.h; do
    cp "$base/overlay/ui/src/$header" "$tmp/ui/src/$header"
done
cd "$tmp"
git apply --include='ui/src/kms.*' "$base/patches/0001-duo-lite.patch"
git apply "$src/0002-opt-in-ui-owner-trial.patch"
# This privilege-free fixture's synthetic Display state is in a temporary copy
# only; its friend is not in the owner patch and cannot enter an OS package.
sed '/^[[:space:]]*private:$/a\        friend struct EasyCastFixturePeer;' ui/src/kms.h > ui/src/kms-fixture.h
mv ui/src/kms-fixture.h ui/src/kms.h
cflags=${NATIVE_CFLAGS:-$(pkg-config --cflags libdrm)}
libs=${NATIVE_LIBS:-$(pkg-config --libs libdrm)}
CW="-std=c11 -Wall -Wextra -Werror -pedantic -ffunction-sections -fdata-sections"
CX="-std=gnu++17 -Wall -Wextra -Werror -ffunction-sections -fdata-sections"
for file in owner_bridge ui_owner_hook; do
    "${CC:-cc}" $CW $cflags -c "$src/$file.c" -o "$file.o"
done
"${CXX:-c++}" $CX $cflags -DBANANA_DUO_EASYCAST_OWNER_TRIAL -I"$src" -I"$tmp/ui/src" \
    ui/src/kms.cpp "$src/test_ui_owner_cohort.cc" owner_bridge.o ui_owner_hook.o \
    -Wl,--gc-sections $libs -o "$tmp/cohort"
if [ -n "${UI_TEST_RUNNER:-}" ]; then "$UI_TEST_RUNNER" "$tmp/cohort"; else "$tmp/cohort"; fi
