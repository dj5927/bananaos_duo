#!/bin/sh
# SPDX-License-Identifier: MIT
# Explicit host-only check; never invoked by the handheld or normal packaging.
set -eu
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
src=$here/../overlay/buildroot/package/peel-duo-display-test/files
out=$(mktemp -d)
trap 'rm -rf "$out"' EXIT
if [ -z "${GLES_EGL_CFLAGS+x}" ]; then GLES_EGL_CFLAGS=$(pkg-config --cflags egl glesv2); fi
if [ -z "${GLES_EGL_LIBS+x}" ]; then GLES_EGL_LIBS=$(pkg-config --libs egl glesv2); fi
# shellcheck disable=SC2086
${CC:-cc} ${CFLAGS:-} $GLES_EGL_CFLAGS -std=c11 -Wall -Wextra -Werror -I"$src" \
    "$here/peel-duo-geometry-gate.c" "$src/duo_blit.c" "$src/duo-peel-compose.c" \
    ${LDFLAGS:-} $GLES_EGL_LIBS -o "$out/gate"
LIBGL_ALWAYS_SOFTWARE=1 "$out/gate"
