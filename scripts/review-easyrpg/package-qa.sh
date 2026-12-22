#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."
pilot=ed73856baf109d320370a62574f3c6bba4d87716
base=2cabe0cdd7d4c7372960a8542e97284b9feccabb
test "${EASYRPG_PACKAGE_QA:-}" = "$pilot"
git merge-base --is-ancestor "$pilot" HEAD
test "$(git rev-parse "$pilot^{tree}")" = db8058439369ab497f457cd3ea8c14394c7d1502
test "$(git show -s --format=%P "$pilot")" = "$base"
git diff --quiet HEAD
while IFS= read -r path; do
  case "$path" in .github/workflows/easyrpg-package-qa.yml|scripts/review-easyrpg/*) ;; *) exit 79;; esac
done < <(git diff --name-only "$pilot" HEAD)
git diff --quiet "$base" "$pilot" -- VERSION sources.json .gitmodules .github overlay/buildroot/configs/banana_duolite_defconfig
make prepare
src="$PWD/build/source"
qa="$PWD/build/work/easyrpg-qa"
test ! -e "$qa"; test ! -e "$PWD/build/work/native"
mkdir -p "$qa/evidence" build/work/native-dl build/work/native-ccache
df -h "$qa"
test "$(df -PB1 "$qa" | awk 'NR==2{print $4}')" -ge 8500000000
python3 -B "$src/tools/duolite/test-easyrpg-pilot.py"
docker build -t banana-duolite-builder:bookworm -f "$src/tools/duolite/Dockerfile" "$src"
docker build -t banana-duolite-native-builder:bookworm -f "$src/tools/duolite/Dockerfile.native" "$src"
docker run --rm --user "$(id -u):$(id -g)" -e CCACHE_MAXSIZE=2G \
  -v "$src:/source:ro" -v "$PWD/scripts/review-easyrpg/patches:/easyrpg-qa-patches:ro" -v "$PWD/build/work:/work" banana-duolite-native-builder:bookworm \
  sh -euc '
    export HOME=/tmp; o=/work/easyrpg-qa/arm
    mkdir "$o"
    make -C /source/.buildroot O="$o" BR2_EXTERNAL=/source/buildroot BR2_DL_DIR=/work/native-dl banana_duolite_defconfig
    cp "$o/.config" /work/easyrpg-qa/evidence/board-default.config
    grep -Fx "# BR2_PACKAGE_DUO_EASYRPG_PLAYER is not set" "$o/.config"
    sed -i "/^# BR2_PACKAGE_DUO_EASYRPG_PLAYER is not set$/d" "$o/.config"
    echo BR2_PACKAGE_DUO_EASYRPG_PLAYER=y >> "$o/.config"
    sed -i "/^BR2_GLOBAL_PATCH_DIR=/ s@\"\$@ /easyrpg-qa-patches\"@" "$o/.config"
    make -C "$o" olddefconfig
    grep -F "/easyrpg-qa-patches" "$o/.config"
    grep -Fx "BR2_PACKAGE_DUO_EASYRPG_PLAYER=y" "$o/.config"
    # Qt6 architecture/GL capability helpers may be true when no Qt package is selected.
    if grep -E "^BR2_PACKAGE_(QT6[A-Z0-9]*|[A-Z0-9_]*(MKXP|DUCKSTATION)[A-Z0-9_]*)=[ym]$" "$o/.config"; then exit 81; fi
    # Reproduce and verify the specific formerly failing ARM package first.
    make -C "$o" BR2_DL_DIR=/work/native-dl BR2_CCACHE_DIR=/work/native-ccache BR2_JLEVEL=4 fluidsynth
    f="$o/build/fluidsynth-2.4.7"
    grep -F "PROPERTY NO_SYSTEM_FROM_IMPORTED TRUE" "$f/src/CMakeLists.txt"
    cp "$f/src/CMakeFiles/libfluidsynth-OBJ.dir/flags.make" /work/easyrpg-qa/evidence/fluidsynth-flags.make
    # Use the compiler wrappers CMake actually recorded after this cross-build.
    # GNU target triple/sysroot name != the Buildroot external wrapper filename.
    declared_compiler() {
      wrapper=$(grep -h "^set(CMAKE_${1}_COMPILER " "$f"/CMakeFiles/*/"CMake${1}Compiler.cmake" | cut -d\" -f2)
      case "$wrapper" in "$o/host/bin/"*) ;; *) return 84 ;; esac
      name=${wrapper##*/}
      case "$name" in ""|*[!a-zA-Z0-9_.+-]*) return 84 ;; esac
      test "$wrapper" = "$o/host/bin/$name" && test -x "$wrapper" || return 84
      case "$("$wrapper" -dumpmachine)" in aarch64*-linux*) ;; *) return 84 ;; esac
      printf "%s\n" "$wrapper"
    }
    cc=$(declared_compiler C)
    c=$(declared_compiler CXX)
    printf "%s\n" "${cc##*/}" > /work/easyrpg-qa/evidence/target-cc-name
    { printf "%s\n" "C=${cc##*/}" "CXX=${c##*/}"; "$c" -dumpmachine; "$c" -dumpfullversion; } \
      | tee /work/easyrpg-qa/evidence/compiler-identity.txt
    root=$("$c" -print-sysroot)
    test -f "$root/usr/include/stdlib.h"
    if grep -F -- "-isystem $root/usr/include " /work/easyrpg-qa/evidence/fluidsynth-flags.make; then exit 83; fi
    test -s "$f/src/CMakeFiles/libfluidsynth-OBJ.dir/rvoice/fluid_iir_filter_impl.cpp.o"
    readelf -h "$f/src/CMakeFiles/libfluidsynth-OBJ.dir/rvoice/fluid_iir_filter_impl.cpp.o" | grep -E "Machine:[[:space:]]+AArch64"
    sha256sum "$f/src/CMakeFiles/libfluidsynth-OBJ.dir/rvoice/fluid_iir_filter_impl.cpp.o" \
      /easyrpg-qa-patches/fluidsynth/2.4.7/0001-object-keep-cross-stdlib-search-order.patch > /work/easyrpg-qa/evidence/fluidsynth.sha256
    # No all, target-finalize, filesystem image, package.py, publish or native-output reuse.
    make -C "$o" BR2_DL_DIR=/work/native-dl BR2_CCACHE_DIR=/work/native-ccache BR2_JLEVEL=4 \
        duo-easyrpg-player duo-easyrpg-player-all-legal-info
    make -s -C "$o" duo-easyrpg-player-show-info > /work/easyrpg-qa/evidence/package-info.json
  '
arm="$qa/arm"
target="$arm/target"
mkdir -p "$target/etc/banana" "$target/usr/libexec/banana"
printf 'duolite\n' > "$target/etc/banana/board" # scratch package fixture, NOT booted firmware
install -m755 "$src/system/rootfs/usr/libexec/banana/run-rpg-duolite" "$target/usr/libexec/banana/run-rpg-duolite"
python3 -B "$src/tools/duolite/stage-easyrpg.py" --target "$target" --config "$arm/.config"
python3 -B scripts/review-easyrpg/verify-package.py "$qa" "$pilot"
bash scripts/review-easyrpg/qemu-replay.sh "$qa"
python3 - "$qa" <<'PY'
import json, pathlib, sys
d=pathlib.Path(sys.argv[1]); p=d/'inventory.json'; r=json.loads(p.read_text())
e=(d/'replay.log').read_text().splitlines()
assert e==['PASS 2000 disabled legacy and quit','PASS 2000 armed pause/resume and quit','PASS 2003 armed pause/resume and quit','PASS exact wrapper reset and quit']
r['compilerIdentity']=(d/'evidence/compiler-identity.txt').read_text().splitlines()
r['fluidsynthTargetProof']=(d/'evidence/fluidsynth.sha256').read_text().splitlines()
r['qemu']=e; r['actualHardware']=False; r['factoryImageBuilt']=False; r['publication']=False
(d/'receipt.json').write_text(json.dumps(r,sort_keys=True,indent=2)+'\n')
PY
