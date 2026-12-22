#!/usr/bin/env bash
set -euo pipefail
root="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$root"
out="$1"
mkdir -p "$out"
test "$(< VERSION)" = 0.8.0-alpha.3
python3 -B scripts/review-alpha3/check-artifact.py --source-only
make prepare
python3 -B tests/test-n64-scene-pacing.py
python3 -B tests/test-ota-refresh.py
python3 -B tests/test-duolite-sftp-package.py
python3 -B tests/test-pce-cd-iso-registry.py build/source
python3 -B tools/duolite/alpha2-frontend-regression/test-bananafront-lease.py build/source/system/rootfs/usr/libexec/banana after
src=build/source/ui
c++ -O2 -std=c++17 -I"$src/src" "$src/tests/duo-display-trace-test.cpp" -o "$out/duo-display-trace"
"$out/duo-display-trace"
c++ -O2 -std=c++17 -I"$src/src" "$src/tests/home-independent-scheduler-test.cpp" -o "$out/home-scheduler"
"$out/home-scheduler"
for name in home-independent-kms-test duolite-fmenu-return-test duolite-home-fmenu-combined-test; do
  # pkg-config flag expansion is intentional.
  c++ -O2 -std=c++17 -I"$src/src" $(pkg-config --cflags libdrm) \
    "$src/tests/$name.cpp" "$src/src/kms.cpp" "$src/src/colors.cpp" \
    $(pkg-config --libs libdrm) -o "$out/$name"
  "$out/$name"
done
