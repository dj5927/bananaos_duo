#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Disposable trusted GitHub-hosted runner only. Never builds an image or uploads a binary.
set -euo pipefail
[[ "${DUO_QT6121_INTERNAL_QA:-}" == 1 && "${RUNNER_ENVIRONMENT:-}" == github-hosted && $# == 3 ]] || exit 78
[[ "${GITHUB_REPOSITORY:-}" == dj5927/bananaos_duo &&
   "${GITHUB_REF:-}" == refs/heads/review/duolite-qt6121-package-qa ]] || exit 78
base=232860e8adfcc3e77dfda7886c162dcc9974eb77
pr2=b5e43bd5a2c62d64a4ab042441d155031801e8be
prior=fd4822e150b59dc037516044e7eb161ffb3cf058
repo=$(realpath "$1")
w=$(realpath -m "$2")
logs=$(realpath -m "$3")
tmp=$(realpath "$RUNNER_TEMP")
here=$(cd -- "$(dirname "$0")" && pwd -P)
candidate=$(git -C "$here" rev-parse --show-toplevel)
[[ $(git -C "$repo" rev-parse HEAD) == "$base" &&
   $(git -C "$candidate" rev-parse HEAD) == "${GITHUB_SHA:?}" &&
   $(git -C "$candidate" rev-parse HEAD^) == "$prior" &&
   $(git -C "$candidate" rev-parse HEAD^^) == "$pr2" ]] || exit 78
[[ "$w" == "$tmp/"* && "$logs" == "$tmp/"* && "$logs" != "$w/"* &&
   "$w" != "$logs/"* && "$w" != "$logs" && ! -e "$w" && ! -e "$logs" ]] || exit 78
mkdir -- "$logs"
# Keep stderr of every stage, particularly the post-build SDK gate.
exec > >(tee -a "$logs/entrypoint.log") 2>&1
printf '%s\n' "qa_commit=$GITHUB_SHA" "pr2_parent=$pr2" "previous_qa=$prior" "firmware_source=$base"
free=$(df --output=avail -k "$tmp" | tail -1 | tr -d ' ')
[[ "$free" =~ ^[0-9]+$ && "$free" -ge 41943040 ]] || { echo 'BLOCKED: <40 GiB free'; exit 78; }
jobs=${DUO_QT6121_JOBS:-2}
[[ "$jobs" =~ ^[1-4]$ ]] || exit 78
for tool in git make python3 timeout readelf qemu-aarch64-static aarch64-linux-gnu-gcc; do command -v "$tool" >/dev/null; done
qemu=$(command -v qemu-aarch64-static)
file "$qemu" | tee "$logs/qemu-file.txt" | grep -Eq 'statically linked|static-pie'
"$qemu" --version | sed -n '1p' > "$logs/qemu-version.txt"
testdir=$(mktemp -d "$tmp/qt6121-probe.XXXXXX")
trap 'rm -f -- "$testdir/qt-socket"; rmdir -- "$testdir"' EXIT
aarch64-linux-gnu-gcc -std=c11 -Wall -Wextra -Werror -static \
    "$here/socket-preflight.c" -o "$testdir/qt-socket"
timeout -k 3 10 "$qemu" -cpu cortex-a72 "$testdir/qt-socket" 2>&1 | tee "$logs/socket-preflight.log"
grep -Fx 'QEMU_AARCH64_AF_UNIX_MEMFD_SCM_RIGHTS_OK' "$logs/socket-preflight.log"

export GIT_HTTP_LOW_SPEED_LIMIT=512 GIT_HTTP_LOW_SPEED_TIME=90
timeout -k 15 25m make -C "$repo" prepare 2>&1 | tee "$logs/prepare.log"
timeout -k 15 10m python3 -B "$here/prepare.py" "$repo/build/source" "$w" 2>&1 | tee "$logs/recipe.log"
cp -- "$w/RECIPE.txt" "$w/out/.config" "$logs/"
# QtWaylandClient and its scanner are built by qt6base (Qt >=6.11); do not
# build or count the legacy qt6wayland repository as a QPA test.
timeout -k 90 235m make -C "$w/br" O="$w/out" -j "$jobs" \
    qt6base qt6multimedia qt6shadertools host-qt6tools weston 2>&1 | tee "$logs/packages.log"
python3 -B "$here/check-sdk.py" "$w/out" "$logs" 2>&1 | tee "$logs/sdk.log"
o="$w/out"
sysroot=$(python3 -B "$here/check-sdk.py" "$o" "$logs" --print-sysroot)
timeout -k 10 5m "$o/host/bin/cmake" -S "$here/smoke" -B "$w/widget" \
    -DCMAKE_TOOLCHAIN_FILE="$o/host/share/buildroot/toolchainfile.cmake" \
    -DQT_HOST_PATH="$o/host" -DQt6_DIR="$sysroot/usr/lib/cmake/Qt6" \
    -DCMAKE_SKIP_RPATH=ON 2>&1 | tee "$logs/client-configure.log"
timeout -k 20 10m "$o/host/bin/cmake" --build "$w/widget" -j "$jobs" 2>&1 | tee "$logs/client-build.log"
readelf -hdV "$w/widget/duo-qt6-wayland-smoke" > "$logs/client-elf.txt"
grep -Fq 'AArch64' "$logs/client-elf.txt"
bash "$here/run-qemu-wayland.sh" "$o/target" "$w/widget/duo-qt6-wayland-smoke" "$w/runtime" "$logs"
