#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Disposable trusted GitHub-hosted runner only. Never builds an image or uploads a binary.
set -euo pipefail
[[ "${DUO_QT6121_INTERNAL_QA:-}" == 1 && "${RUNNER_ENVIRONMENT:-}" == github-hosted && $# == 3 ]] || exit 78
[[ "${GITHUB_REPOSITORY:-}" == dj5927/bananaos_duo &&
   "${GITHUB_REF:-}" == refs/heads/review/duolite-qt6121-package-qa ]] || exit 78
base=232860e8adfcc3e77dfda7886c162dcc9974eb77
pr2=b5e43bd5a2c62d64a4ab042441d155031801e8be
prior=e32b592500c71f281fb0f893c66c5d34eae5df96
first=fd4822e150b59dc037516044e7eb161ffb3cf058
metadata_fix=9eb3e726cb03c1810cef3a2ff495ae7ee6b9e408
previous_weston=33cd69d13e50081c691fd9dc28185668c46ef862
previous_gate=64de2147bfcd6de6902ecbb0088c5b0008f50e62
repo=$(realpath "$1")
w=$(realpath -m "$2")
logs=$(realpath -m "$3")
tmp=$(realpath "$RUNNER_TEMP")
here=$(cd -- "$(dirname "$0")" && pwd -P)
candidate=$(git -C "$here" rev-parse --show-toplevel)
[[ $(git -C "$repo" remote get-url origin) == https://github.com/dj5927/bananaos_duo &&
   $(git -C "$candidate" remote get-url origin) == https://github.com/dj5927/bananaos_duo &&
   $(git -C "$repo" rev-parse --verify HEAD) == "$base" &&
   $(git -C "$candidate" rev-parse --verify HEAD) == "${GITHUB_SHA:?}" &&
   $(git -C "$candidate" rev-parse --verify HEAD~1) == "$previous_weston" &&
   $(git -C "$candidate" rev-parse --verify HEAD~2) == "$metadata_fix" &&
   $(git -C "$candidate" rev-parse --verify HEAD~3) == "$previous_gate" &&
   $(git -C "$candidate" rev-parse --verify HEAD~4) == "$prior" &&
   $(git -C "$candidate" rev-parse --verify HEAD~5) == "$first" &&
   $(git -C "$candidate" rev-parse --verify HEAD~6) == "$pr2" ]] || {
  printf '%s\n' 'BLOCKED: exact Qt QA source lineage or checkout depth changed' >&2
  exit 78
}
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
o="$w/out"
build=(make -C "$w/br" O="$o" BR2_DL_DIR="$w/dl")
toolplan="$logs/build-tools.txt"
"${build[@]}" -s --no-print-directory printvars     'VARS=BR2_CMAKE BR2_CMAKE_HOST_DEPENDENCY TARGET_CXX HOST_DIR STAGING_DIR' > "$toolplan"
mode=$(python3 -B "$here/check-sdk.py" "$o" "$logs" --tool-plan "$toolplan" --plan)
bootstrap=(toolchain)
case "$mode" in host-cmake) bootstrap+=(host-cmake) ;; runner-cmake) ;; *) exit 78 ;; esac
# Materialize only the pinned toolchain (and host CMake only when selected),
# then check the real wrapper and compile/run a trivial cross-CMake executable.
timeout -k 20 25m "${build[@]}" -j "$jobs" "${bootstrap[@]}" 2>&1 | tee "$logs/toolchain.log"
cmake=$(python3 -B "$here/check-sdk.py" "$o" "$logs" --tool-plan "$toolplan" --ready-cmake)
sysroot=$(python3 -B "$here/check-sdk.py" "$o" "$logs" --print-sysroot)
"$cmake" --version > "$logs/cmake-version.txt"
mkdir "$w/tool-contract-src"
cat > "$w/tool-contract-src/CMakeLists.txt" <<'CMAKE'
cmake_minimum_required(VERSION 3.25)
project(DuoQtToolContract LANGUAGES CXX)
add_executable(duo-qt-tool-contract main.cpp)
CMAKE
cat > "$w/tool-contract-src/main.cpp" <<'CPP'
#include <cstdlib>
#include <cstring>
#include <cstdio>
int main(int argc, char **argv) {
    const char *const token = std::getenv("DUO_QT_QEMU_TEST");
    if (argc != 2 || !token || std::strcmp(token, "arm64") ||
        std::strcmp(argv[1], "client-argv-ok")) return 7;
    std::puts("DUO_QT6121_CMAKE_CROSS_QEMU_CONTRACT_OK");
}
CPP
clean=(env -i PATH="/usr/local/bin:/usr/bin:/bin" HOME="$tmp" LC_ALL=C)
timeout -k 5 45 "${clean[@]}" "$cmake" -S "$w/tool-contract-src" -B "$w/tool-contract"   -DCMAKE_TOOLCHAIN_FILE="$o/host/share/buildroot/toolchainfile.cmake"   -DCMAKE_SKIP_RPATH=ON 2>&1 | tee "$logs/tool-contract-configure.log"
timeout -k 5 30 "${clean[@]}" "$cmake" --build "$w/tool-contract" -j "$jobs"   2>&1 | tee "$logs/tool-contract-build.log"
readelf -h "$w/tool-contract/duo-qt-tool-contract" | grep -F AArch64
timeout -k 3 12 "$qemu" -cpu cortex-a72 -L "$sysroot" -E DUO_QT_QEMU_TEST=arm64   "$w/tool-contract/duo-qt-tool-contract" client-argv-ok 2>&1 | tee "$logs/tool-contract-run.log"
grep -Fx 'DUO_QT6121_CMAKE_CROSS_QEMU_CONTRACT_OK' "$logs/tool-contract-run.log"

# The cache contains only the four exact public, checksum-verified Qt archives.
source_cache="$tmp/qt6121-public-source"
python3 -B "$here/qt-source-cache.py" restore "$source_cache" "$w/dl"
timeout -k 15 12m "${build[@]}" qt6base-source qt6multimedia-source qt6shadertools-source     host-qt6tools-source 2>&1 | tee "$logs/source.log"
python3 -B "$here/qt-source-cache.py" stage "$source_cache" "$w/dl" | tee "$logs/source-cache.log"
printf 'cache_ready=1\n' >> "$GITHUB_OUTPUT"

# Named builds do not install Kconfig-only runtime dependencies for Weston.
# Materialize the pinned XKB database in the intended target before the long Qt build.
grep -Fx BR2_PACKAGE_XKEYBOARD_CONFIG=y "$o/.config"
timeout -k 20 25m "${build[@]}" -j "$jobs" xkeyboard-config 2>&1 | tee "$logs/xkb-package.log"
python3 -B "$here/check-xkb-target.py" "$o/target" | tee "$logs/xkb-target.log"

# QtWaylandClient and its scanner are built by qt6base (Qt >=6.11); do not
# build or count the legacy qt6wayland repository as a QPA test.
timeout -k 90 215m "${build[@]}" -j "$jobs" \
    qt6base qt6multimedia qt6shadertools host-qt6tools weston 2>&1 | tee "$logs/packages.log"
python3 -B "$here/check-sdk.py" "$o" "$logs" --tool-plan "$toolplan" 2>&1 | tee "$logs/sdk.log"
timeout -k 10 5m "${clean[@]}" "$cmake" -S "$here/smoke" -B "$w/widget" \
    -DCMAKE_TOOLCHAIN_FILE="$o/host/share/buildroot/toolchainfile.cmake" \
    -DQT_HOST_PATH="$o/host" -DQt6_DIR="$sysroot/usr/lib/cmake/Qt6" -DCMAKE_FIND_ROOT_PATH_MODE_PACKAGE=ONLY \
    -DCMAKE_FIND_USE_PACKAGE_REGISTRY=OFF -DCMAKE_FIND_USE_SYSTEM_PACKAGE_REGISTRY=OFF \
    -DCMAKE_SKIP_RPATH=ON 2>&1 | tee "$logs/client-configure.log"
timeout -k 20 10m "${clean[@]}" "$cmake" --build "$w/widget" -j "$jobs" 2>&1 | tee "$logs/client-build.log"
readelf -hdV "$w/widget/duo-qt6-wayland-smoke" > "$logs/client-elf.txt"
grep -Fq 'AArch64' "$logs/client-elf.txt"
bash "$here/run-qemu-wayland.sh" "$o/target" "$w/widget/duo-qt6-wayland-smoke" "$w/runtime" "$logs"
