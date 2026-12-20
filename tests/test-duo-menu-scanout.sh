#!/bin/sh
# Synthetic host-side byte-parity and copy benchmark. Does not open DRM.
set -eu
root=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
ui="$root/build/source/ui"
out=$(mktemp -d)
trap 'rm -rf -- "$out"' EXIT
"${CXX:-c++}" -std=c++17 -O3 -Wall -Wextra -Werror -I"$ui/src" "$ui/tests/duo-scanout-damage-test.cpp" -o "$out/duo-test"
"$out/duo-test"
