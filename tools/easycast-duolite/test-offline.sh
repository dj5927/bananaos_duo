#!/bin/sh
# SPDX-License-Identifier: MIT
set -eu
cd "$(dirname "$0")"
# CI/artifact test directories can be supplied on the intended roomy drive.
tmp=$(mktemp -d "${TMPDIR:-/tmp}/easycast-duolite.XXXXXX")
trap 'rm -f "$tmp/reference" "$tmp/reference-arm64"; rmdir "$tmp"' EXIT
PYTHONDONTWRITEBYTECODE=1 "${PYTHON:-python3}" -m unittest -v test_preflight
"${CC:-cc}" -O2 -std=c11 -Wall -Wextra -Werror -pedantic layout_reference.c -o "$tmp/reference"
"$tmp/reference"
if command -v aarch64-linux-gnu-gcc >/dev/null && command -v qemu-aarch64 >/dev/null; then
    aarch64-linux-gnu-gcc -O2 -std=c11 -march=armv8-a -mtune=cortex-a73 -static \
        -Wall -Wextra -Werror -pedantic layout_reference.c -o "$tmp/reference-arm64"
    qemu-aarch64 -cpu cortex-a72 "$tmp/reference-arm64"
else
    echo 'ARM64 test skipped: compiler or QEMU missing'
fi
