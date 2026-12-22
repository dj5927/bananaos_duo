#!/bin/sh
# Host driver-boundary regression; requires make prepare and libdrm-dev.
set -eu
root=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
src=$root/build/source/ui/src
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT HUP INT TERM
# pkg-config expands include flags; filenames themselves remain quoted.
# shellcheck disable=SC2046
"${HOST_CXX:-c++}" -std=c++17 -O2 -I"$src" $(pkg-config --cflags libdrm) \
    "$root/tests/fmenu-return-mock.cpp" "$src/kms.cpp" "$src/colors.cpp" \
    $(pkg-config --libs libdrm) -o "$work/mock"
"$work/mock"
