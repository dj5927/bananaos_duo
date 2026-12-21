#!/bin/sh
# SPDX-License-Identifier: MIT
set -eu
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
src=$here/../overlay/buildroot/package/peel-duo-display-test/files
abi=$(realpath "${1:?path to directory containing the pinned libretro.h}")
out=$(mktemp -d)
trap 'rm -rf "$out"' EXIT
if [ -z "${GLES_EGL_CFLAGS+x}" ]; then GLES_EGL_CFLAGS=$(pkg-config --cflags egl glesv2); fi
if [ -z "${GLES_EGL_LIBS+x}" ]; then GLES_EGL_LIBS=$(pkg-config --libs egl glesv2); fi
${CC:-cc} $GLES_EGL_CFLAGS -std=c11 -Wall -Wextra -Werror -I"$src" -I"$abi" \
    "$here/peel-duo-pattern-startup.c" "$src/duo_blit.c" "$src/duo-peel-compose.c" \
    $GLES_EGL_LIBS -ldl -o "$out/load"
${CC:-cc} $GLES_EGL_CFLAGS -std=c11 -Wall -Wextra -Werror -I"$abi" \
    -fPIC -shared "$src/pattern.c" $GLES_EGL_LIBS -o "$out/pattern.so"
LIBGL_ALWAYS_SOFTWARE=1 "$out/load" "$out/pattern.so"

