#!/bin/sh
# SPDX-License-Identifier: GPL-2.0-or-later
set -eu
[ "$#" = 2 ] && [ "$1" = --synthetic-only ] ||
    { echo "usage: $0 --synthetic-only LOCAL_OFFICIAL_0.3.3_GPL_SOURCE_ARCHIVE" >&2; exit 2; }
base=$(cd "$(dirname "$0")" && pwd)
tmp=$(mktemp -d "${TMPDIR:-/tmp}/easycast-vmu-lower.XXXXXX")
trap 'rm -f "$tmp/vendor_fixture.h" "$tmp/vmu-test"; rmdir "$tmp"' EXIT
python3 -B "$base/extract-vmu-fixture.py" "$2" "$tmp/vendor_fixture.h"
"${CXX:-c++}" -std=gnu++17 -Wall -Wextra -Werror -O2 -I"$tmp" "$base/test-vmu-lower.cc" -o "$tmp/vmu-test"
if [ -n "${VMU_TEST_RUNNER:-}" ]; then "$VMU_TEST_RUNNER" "$tmp/vmu-test"; else "$tmp/vmu-test"; fi
