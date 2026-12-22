#!/usr/bin/env bash
# Run only on a disposable Linux runner with sudo and a real build budget.
set -euo pipefail
[[ "${DUO_QT6113_INTERNAL_QA:-}" == 1 && $# == 3 ]] || exit 78
repo=$(realpath "$1")
w=$(realpath -m "$2")
logs=$(realpath -m "$3")
base=232860e8adfcc3e77dfda7886c162dcc9974eb77
[[ $(git -C "$repo" rev-parse HEAD) == "$base" && ! -e "$w" ]] || exit 78
[[ "$logs" != "$repo" && "$logs" != "$repo/"* && "$w" != "$repo/"* ]] || exit 78
qa="$repo/tools/duolite/qt6113-wayland"
here=$(cd -- "$(dirname "$0")" && pwd -P)
mkdir -p "$logs"
free=$(df --output=avail -k "$(dirname "$w")" | tail -1 | tr -d ' ')
[[ "$free" =~ ^[0-9]+$ && "$free" -ge 41943040 ]] || { echo 'BLOCKED: <40 GiB free; use a sufficiently large disposable hosted runner'; exit 78; }
for tool in git make python3 timeout readelf qemu-aarch64-static aarch64-linux-gnu-gcc; do command -v "$tool" >/dev/null; done
qemu=$(command -v qemu-aarch64-static)
file "$qemu" | tee "$logs/qemu-file.txt" | grep -Eq 'statically linked|static-pie'
"$qemu" --version | sed -n '1p' > "$logs/qemu-version.txt"
testdir=$(mktemp -d)
trap 'rm -f -- "$testdir/qt-socket"; rmdir -- "$testdir"' EXIT
aarch64-linux-gnu-gcc -std=c11 -Wall -Wextra -Werror -static \
  "$here/socket-preflight.c" -o "$testdir/qt-socket"
timeout -k 3 10 "$qemu" -cpu cortex-a72 "$testdir/qt-socket" | tee "$logs/socket-preflight.log"
grep -Fx 'QEMU_AARCH64_AF_UNIX_MEMFD_SCM_RIGHTS_OK' "$logs/socket-preflight.log"
# Git's smart HTTP may otherwise spin indefinitely on a stall.
export GIT_HTTP_LOW_SPEED_LIMIT=512 GIT_HTTP_LOW_SPEED_TIME=90
timeout -k 15 25m make -C "$repo" prepare 2>&1 | tee "$logs/prepare.log"
opts=(); targets=(qt6base qt6wayland weston)
if [[ "${DUO_QT6113_HOST_LINGUIST:-0}" == 1 ]]; then opts+=(--host-linguist); targets+=(host-qt6tools); fi
timeout -k 15 10m python3 "$qa/prepare.py" "$repo/build/source" "$w" "${opts[@]}" 2>&1 | tee "$logs/recipe.log"
cp -- "$w/RECIPE.txt" "$logs/RECIPE.txt"
cp -- "$w/out/.config" "$logs/Kconfig.txt"
# Literal package list only. No all, image generation, kernel, release or firmware targets.
timeout -k 120 235m make -C "$w/br" O="$w/out" -j "${DUO_QT6113_JOBS:-2}" "${targets[@]}" 2>&1 | tee "$logs/packages.log"
python3 "$qa/check-sdk.py" "$w/out" "${opts[@]}" | tee "$logs/sdk.log"
o="$w/out"
timeout -k 10 5m "$o/host/bin/cmake" -S "$qa/smoke" -B "$w/widget" \
  -DCMAKE_TOOLCHAIN_FILE="$o/host/share/buildroot/toolchainfile.cmake" \
  -DQT_HOST_PATH="$o/host" -DQt6_DIR="$o/staging/usr/lib/cmake/Qt6" \
  -DCMAKE_SKIP_RPATH=ON 2>&1 | tee "$logs/client-configure.log"
timeout -k 20 10m "$o/host/bin/cmake" --build "$w/widget" -j 2 2>&1 | tee "$logs/client-build.log"
readelf -hdV "$w/widget/duo-qt6-wayland-smoke" > "$logs/client-elf.txt"
grep -q 'AArch64' "$logs/client-elf.txt"
# Raw entire package-only staging footprint, not flash/firmware size.
du --apparent-size -sb "$o/target" > "$logs/package-stage-bytes.txt"
bash "$here/run-qemu-wayland.sh" "$o/target" "$w/widget/duo-qt6-wayland-smoke" "$w/runtime" "$logs"
