#!/bin/bash
set -euo pipefail
here="$(cd -- "$(dirname -- "$0")" && pwd -P)"
arm=0; if [ "$#" -eq 2 ] && [ "$1" = --arm ]; then arm=1; sysroot="$2"; else [ "$#" -eq 0 ] || exit 2; fi
tmp="$(mktemp -d)"
trap 'rmdir -- "$tmp" 2>/dev/null || :' EXIT
flags=(-std=c++17 -O2 -Wall -Wextra -Wconversion -Werror)
# Compilers emit only two known transient binaries outside the checkout.
"${CXX:-c++}" "${flags[@]}" "$here/test-psp-dual.cpp" -o "$tmp/fixture"
"$tmp/fixture"
rm -f -- "$tmp/fixture"
if [ "$arm" = 1 ]; then
    test -d "$sysroot/lib"
    aarch64-linux-gnu-g++ "${flags[@]}" -march=armv8-a -mtune=cortex-a73 "$here/test-psp-dual.cpp" -o "$tmp/fixture-a73"
    timeout 20s qemu-aarch64 -cpu cortex-a72 -L "$sysroot" -E LD_LIBRARY_PATH="$sysroot/lib" "$tmp/fixture-a73"
    rm -f -- "$tmp/fixture-a73"
fi
