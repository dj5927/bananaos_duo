#!/bin/bash
# Adapter for the v0.2.10 corresponding source archive.
set -euo pipefail
archive=$(realpath -- "${1:?path to Peel-3DS-v0.2.10-source.tar.gz}")
mkdir -p -- "${2:?output directory}"
out=$(realpath -- "$2")
patchfile=$(realpath -- "${3:?path to peel-core-cache.patch}")
expected=5a3d09b866f3db5ff977f45cba433994964ba39c40b3e7e1dc040b5208bad4e7
printf '%s  %s\n' "$expected" "$archive" | sha256sum -c -
work=$(mktemp -d "${TMPDIR:-/tmp}/peel-duolite-core.XXXXXXXX")
printf 'BUILD_WORK=%s\n' "$work"
export LC_ALL=C TMPDIR="$work/tmp"
mkdir -p "$work/source" "$TMPDIR"
tar -xzf "$archive" -C "$work/source"
base="$work/source"; build="$work/build"
sed -i 's/-mcpu=cortex-a55/-march=armv8-a -mtune=cortex-a73/g' \
    "$base/r22/aarch64.cmake" "$base/r22/rt11-build-command.json"
PEEL_PGO=0 PEEL_CONFIGURE_ONLY=1 bash "$base/standalone/state/build-core.sh" "$base" "$build"
grep -x 'CMAKE_C_FLAGS:STRING=-march=armv8-a -mtune=cortex-a73' "$build/build/CMakeCache.txt"
grep -x 'CMAKE_CXX_FLAGS:STRING=-march=armv8-a -mtune=cortex-a73' "$build/build/CMakeCache.txt"
grep -x 'ENABLE_BUILTIN_KEYBLOB:BOOL=OFF' "$build/build/CMakeCache.txt"
patch --batch --fuzz=0 -d "$build/core-src" -p1 < "$patchfile"
if [[ ${DUO_CONFIGURE_ONLY:-0} == 1 ]]; then exit 0; fi
cmake --build "$build/build" --target azahar_libretro --parallel "${JOBS:-4}"
aarch64-linux-gnu-readelf --dyn-syms -W "$build/build/bin/Release/azahar_libretro.so" | grep -w peel_state_v1
aarch64-linux-gnu-strip -s -o "$out/duo-azahar_libretro.so" "$build/build/bin/Release/azahar_libretro.so"
sha256sum "$out/duo-azahar_libretro.so"
