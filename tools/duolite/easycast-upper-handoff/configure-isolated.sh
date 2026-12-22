#!/bin/sh
# Recipe-only review tool: configure an already patched official source,
# using an existing verified Duo SDK. Does not build or run any app.
set -eu
[ "${EASYCAST_DUO_PACKAGE_QA:-}" = 1 ] && [ "$#" = 4 ] || exit 78
src=$(realpath "$1")
out=$(realpath -m "$2")
host=$(realpath "$3")
stage=$(realpath "$4")
[ ! -e "$out" ] || exit 78
case "$out/" in "$src/"*) exit 78;; esac
case "$stage/" in "$host/"*) ;; *) exit 78;; esac
cc="$host/bin/aarch64-buildroot-linux-gnu-g++"
[ -x "$cc" ] && [ "$("$cc" -dumpmachine)" = aarch64-buildroot-linux-gnu ] && [ "$("$cc" -dumpfullversion)" = 14.3.0 ] || exit 78
[ -x "$host/bin/cmake" ] && [ -f "$host/share/buildroot/toolchainfile.cmake" ] || exit 78
ver=$("$host/bin/cmake" --version | awk 'NR==1 {print $3}')
python3 - "$ver" <<'PY'
import re,sys
m=re.fullmatch(r"([0-9]+)\.([0-9]+)\.([0-9]+)",sys.argv[1])
sys.exit(0 if m and tuple(map(int,m.groups()))>=(3,22,1) else 78)
PY
grep -q 'option(EASYCAST_DUOLITE_PACKAGE_QA' "$src/CMakeLists.txt"
grep -q 'return easycast_duo_package_qa::entry' "$src/core/linux-dist/main.cpp"
PKG_CONFIG_SYSROOT_DIR=$stage PKG_CONFIG_LIBDIR=$stage/usr/lib/pkgconfig:$stage/usr/share/pkgconfig \
exec env -u CFLAGS -u CXXFLAGS -u LDFLAGS -u PKG_CONFIG_PATH "$host/bin/cmake" -S "$src" -B "$out" \
  -DCMAKE_TOOLCHAIN_FILE="$host/share/buildroot/toolchainfile.cmake" \
  -DCMAKE_FIND_ROOT_PATH_MODE_PACKAGE=ONLY -DCMAKE_FIND_ROOT_PATH_MODE_INCLUDE=ONLY \
  -DCMAKE_FIND_ROOT_PATH_MODE_LIBRARY=ONLY -DCMAKE_SKIP_RPATH=ON \
  -DCMAKE_BUILD_TYPE=Release -DEASYCAST_DUOLITE_PACKAGE_QA=ON -DLIBRETRO=OFF \
  -DUSE_HOST_SDL=ON -DUSE_VULKAN=ON -DUSE_OPENGL=OFF -DUSE_ALSA=ON \
  -DUSE_LIBAO=OFF -DUSE_PULSEAUDIO=OFF -DUSE_OSS=OFF -DUSE_BREAKPAD=OFF \
  -DUSE_OPENMP=OFF -DENABLE_CTEST=OFF -DUSE_DISCORD=OFF -DUSE_LUA=OFF \
  -DUSE_HOST_LIBZIP=OFF -DUSE_HOST_GLSLANG=OFF
