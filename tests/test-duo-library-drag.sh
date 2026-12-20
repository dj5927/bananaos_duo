#!/usr/bin/env bash
# Run against "make prepare" output; this validates real UI classes without DRM hardware.
set -euo pipefail
root=$(cd -- "$(dirname -- "$0")/.." && pwd)
ui=${1:-"$root/build/source/ui"}
ui=$(cd -- "$ui" && pwd)
tmp=$(mktemp -d /tmp/duo-library-drag-test.XXXXXX)
trap 'rm -f "$tmp/test" "$tmp/test-center.json" "$tmp/test-edge.json"; rmdir "$tmp"' EXIT
if [[ ! -f "$ui/tests/duo-library-drag-test.cpp" ]]; then
    echo "Run make prepare or select a prepared source tree containing the Duo touch fixture." >&2
    exit 2
fi
cd "$ui"
read -ra cflags <<< "$(pkg-config --cflags freetype2)"
read -ra libs <<< "$(pkg-config --libs freetype2 zlib)"
"${CXX:-g++}" -std=c++17 -O1 -ffunction-sections -fdata-sections -Wl,--gc-sections \
    -Isrc -Irnds "${cflags[@]}" -o "$tmp/test" tests/duo-library-drag-test.cpp \
    src/{layout,soft,json,expr,colors,library,theme,zip,zipdir}.cpp rnds/{RndsRaster,RndsUI}.cpp "${libs[@]}" -lpthread
"$tmp/test" "$ui/assets/rnds" "$tmp"
