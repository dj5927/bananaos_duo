#!/bin/bash
set -euo pipefail
here="$(cd -- "$(dirname -- "$0")" && pwd -P)"
[ "$#" -eq 1 ] || { echo "usage: $0 pristine-source-root" >&2; exit 2; }
src="$(cd -- "$1" && pwd -P)"
[ "$(git -C "$src" rev-parse HEAD)" = c605ca39d5c0fe47e952ebb2301771263c96c389 ] || { echo "wrong EasyPSP source revision" >&2; exit 3; }
(cd -- "$src" && sha256sum -c "$here/c605-base-sha256.txt")
git -C "$src" apply --check -- "$here/easypsp-lower-qa.patch"
echo "PASS pristine EasyPSP files and verified patch cleanly apply"
