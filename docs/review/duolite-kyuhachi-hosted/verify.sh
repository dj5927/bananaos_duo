#!/bin/bash
# Invoked once on an isolated hosted QA runner, never on a user's installed Duo.
set -euo pipefail
proof=$(cd -- "$(dirname -- "$0")" && pwd)
base_path=$(realpath "$1")
review_path=$(realpath "$2")
scratch=$(realpath -m "$3")
cd "$base_path"
test "$(git rev-parse HEAD)" = 2cabe0cdd7d4c7372960a8542e97284b9feccabb
test "$(git -C "$review_path" rev-parse HEAD)" = 42db413a18aa86411335dd721ba3593e4a99204d
test ! -e build/source
test ! -e "$scratch/out"
for cmd in bc cpio rsync qemu-aarch64-static readelf git make; do command -v "$cmd"; done
mkdir -p "$scratch"/{out,logs,downloads,ccache}
# Mesa Adreno and host Python remain transitive dependencies of the selected
# package under the production board config: size gate before any download.
available=$(df -Pk "$scratch" | awk 'END {print $4}')
printf 'Initial build resources:\n'
df -h "$scratch"
grep -E '^(MemTotal|MemAvailable):' /proc/meminfo
read -r _ mem_available _ < <(grep '^MemAvailable:' /proc/meminfo)
test "$mem_available" -ge $((10*1024*1024)) || { echo 'Need at least 10 GiB available RAM before large-unit package QA'; exit 1; }
test "$available" -ge $((25*1024*1024)) || { echo 'Need at least 25GiB free before package-only build'; exit 1; }
original_version=$(git hash-object VERSION)
patch="$review_path/docs/review/duolite-kyuhachi/duo-alpha3-kyuhachi-source-trial.patch"
printf '%s  %s\n' 1a35eb3ef065e5d5a0774af0e54dac5d71ac52de28a009dea4d994022bf94a38 "$patch" | sha256sum -c
git apply --check "$patch"; git apply "$patch"
repair="$proof/repair-inputs.py"
printf '%s  %s\n' 195cca3b6b8c9be0e0f652b2db92b332c7abedd0b409b12aa55a780827d337d1 "$repair" | sha256sum -c
install -m644 "$repair" overlay/tools/duolite/kyuhachi-repair-inputs.py
python3 - overlay/tools/duolite/build-kyuhachi.py <<'HOOK'
from pathlib import Path
import sys
p=Path(sys.argv[1]); s=p.read_text(); anchor="    extract(root)\n    adapt(root,staging)"
assert s.count(anchor)==1
s=s.replace(anchor, "    extract(root)\n    from runpy import run_path\n    repair_tools=run_path(str(Path(__file__).with_name('kyuhachi-repair-inputs.py')))\n    repair_tools['repair'](root, staging)\n    adapt(root,staging)\n    repair_tools['serialize_large_unit'](root)",1)
compile(s,str(p),"exec")
p.write_text(s)
HOOK
test "$(git hash-object VERSION)" = "$original_version"
git diff --exit-code -- VERSION .github/workflows overlay/buildroot/board/duolite
python3 scripts/prepare.py
S="$base_path/build/source"
out="$scratch/out"
args=(O="$out" BR2_EXTERNAL="$S/buildroot" BR2_DL_DIR="$scratch/downloads" BR2_CCACHE_DIR="$scratch/ccache")
make -C "$S/.buildroot" "${args[@]}" banana_duolite_defconfig
! grep -q '^BR2_PACKAGE_BANANA_KYUHACHI=y$' "$out/.config"
grep -q '^BR2_PACKAGE_LIBRETRO_NP2KAI=y$' "$out/.config"
grep -q '^BR2_TOOLCHAIN_EXTERNAL_BOOTLIN_AARCH64_GLIBC_STABLE=y$' "$out/.config"
cp "$out/.config" "$scratch/logs/config.default"
"$S/.buildroot/utils/config" --file "$out/.config" -e BR2_PACKAGE_BANANA_KYUHACHI
make -C "$out" "${args[@]}" olddefconfig
grep -q '^BR2_PACKAGE_BANANA_KYUHACHI=y$' "$out/.config"
grep -q '^BR2_PACKAGE_LIBRETRO_NP2KAI=y$' "$out/.config"
grep -q '^BR2_PACKAGE_SDL2_OPENGLES=y$' "$out/.config"
cp "$out/.config" "$scratch/logs/config.opt-in"
printf 'Build one native package plus dependency closure only; no firmware targets\n'
# PARALLEL_JOBS is deliberately low for donor compilation and Mesa/host Python.
set +e
make -C "$out" "${args[@]}" BR2_JLEVEL=2 banana-kyuhachi 2>&1 | tee "$scratch/logs/package.log"
status=${PIPESTATUS[0]}
set -e
if (( status )); then
  python3 - "$out/build" "$scratch/logs/compile-failures.txt" <<'BUILD_LOGS'
import pathlib, re, sys
root, out = map(pathlib.Path, sys.argv[1:])
parts=[]
for base in sorted(root.glob("banana-kyuhachi-*/arm-build")):
    for f in [base/"last-failed.txt", base/"hybrid-diagnostic/link.log", base/"hybrid-diagnostic/ownership.txt", *sorted((base/"logs").glob("*.log"))]:
        if f.is_file() and not f.is_symlink() and f.stat().st_size and len(parts)<36:
            with f.open("rb") as inp:
                lines=inp.read(64*1024).decode(errors="replace")
            if f.name in {"last-failed.txt","link.log","ownership.txt"} or re.search(r"fatal error:|error:|undefined reference", lines, re.I):
                parts.append("=== "+f.name+" ===\n"+lines)
out.write_text("\n".join(parts) if parts else "No donor compiler stderr captured.\n")
BUILD_LOGS
  exit "$status"
fi
target="$out/target"
runtime=usr/lib/banana/kyuhachix/runtime-0.8.1-duolite
binary="$target/$runtime/kyuhachi-x"
# ownership.txt sits beneath arm-build/hybrid-diagnostic (not at maxdepth 2).
built=$(find "$out/build" -path '*/banana-kyuhachi-*/arm-build/hybrid-diagnostic/ownership.txt' -print -quit)
test -n "$built"
cp "$built" "$scratch/logs/ownership.txt"
cp "$(dirname "$built")/link.log" "$scratch/logs/link.log"
grep -Eq 'objects [1-9][0-9]* audited collisions [0-9]+ unresolved 0 exit 0' "$scratch/logs/package.log"
test -x "$binary"
test "$(cat "$target/$runtime/trial-ready")" = kyuhachi-duolite-leased-top-v1
# A package target is intentionally pre-target-finalize. Apply only the
# exact pinned Buildroot finalizer's RPATH slice; no images/target-finalize.
# DT_RPATH in libfreetype/libxcb otherwise prefers the toolchain sysroot.
original_binary_sha="$(sha256sum "$binary" | cut -d" " -f1)"
for f in libfreetype.so.6 libxcb.so.1; do
  printf '== %s before ==\n' "$f"
  readelf -d "$target/usr/lib/$f"
done >"$scratch/logs/rpath-before.txt"
make -C "$out" "${args[@]}" BR2_JLEVEL=2 host-patchelf 2>&1 | tee "$scratch/logs/host-patchelf.log"
HOST_DIR="$out/host" STAGING_DIR="$out/staging" TARGET_DIR="$target" \
  PER_PACKAGE_DIR="$out/per-package" PARALLEL_JOBS=2 \
  bash "$S/.buildroot/support/scripts/fix-rpath" target
test "$(sha256sum "$binary" | cut -d" " -f1)" = "$original_binary_sha"
for f in libfreetype.so.6 libxcb.so.1; do
  printf '== %s after ==\n' "$f"
  readelf -d "$target/usr/lib/$f"
done >"$scratch/logs/rpath-after.txt"
if grep -E '\((RPATH|RUNPATH)\).*[/]host[/]' "$scratch/logs/rpath-after.txt"; then exit 85; fi
for lib in libbz2.so.1.0 libXau.so.6 libXdmcp.so.6; do
  p="$(readlink -e "$target/usr/lib/$lib")"
  case "$p" in "$target/"*) ;; *) exit 85 ;; esac
  readelf -h "$p" | grep -E 'Machine: +AArch64'
  readelf -d "$p" | grep -F "Library soname: [$lib]"
  sha256sum "$p"
done >"$scratch/logs/target-providers.txt"
readelf -hld "$binary" > "$scratch/logs/elf.txt"
grep -Eq 'Machine: +AArch64' "$scratch/logs/elf.txt"
! grep -Eq '\((RUNPATH|RPATH)\)' "$scratch/logs/elf.txt"
sha256sum "$binary" "$target/$runtime/licenses/LICENSE" | tee "$scratch/logs/sha256.txt"
# Use the package target's loader plus explicit library paths. Audit every
# resolved path; host libraries are not accepted even if the loader can find them.
ld="$target/lib/ld-linux-aarch64.so.1"
test -x "$ld"
libs="$target/usr/lib:$target/lib"
for lib in libSDL2-2.0.so.0 libfluidsynth.so.3; do
  test "$(readlink "$target/$runtime/lib/$lib")" = "/usr/lib/$lib"
done
qa=(qemu-aarch64-static -cpu cortex-a72 -L "$target" "$ld" --inhibit-cache --library-path "$libs")
"${qa[@]}" --list "$binary" | tee "$scratch/logs/target-loader.txt"
python3 - "$target" "$scratch/logs/target-loader.txt" <<'CHECK'
import pathlib,re,sys
root=pathlib.Path(sys.argv[1]).resolve()
text=pathlib.Path(sys.argv[2]).read_text()
assert 'not found' not in text
linked={}
for line in text.splitlines():
    m=re.match(r"^\s*(\S+)\s+=>\s+(\S+)",line)
    if not m: continue
    name,path=m.groups()
    if name in ('linux-vdso.so.1','linux-vdso.so.1.1'):
        continue
    # Some loaders display their own interpreter name rooted at /lib.
    if name=='ld-linux-aarch64.so.1' and path=='/lib/'+name:
        path=str(root/path.lstrip('/'))
    assert pathlib.Path(path).resolve(strict=True).is_relative_to(root),line
    linked[name]=path
assert {'libSDL2-2.0.so.0','libfluidsynth.so.3','libbz2.so.1.0','libXau.so.6','libXdmcp.so.6'}<=linked.keys(),linked
CHECK
# Do not mount /dev, enter a GPU namespace or add a ROM. Fixture opens its own memfd.
# The compiler wrapper name is the Buildroot prefix, not GCC's target triple.
toolchain=$(make -s --no-print-directory -C "$out" "${args[@]}" printvars VARS=TARGET_CC |
  sed -n 's/^TARGET_CC=//p')
name=${toolchain##*/}
case "$name" in ""|*[!a-zA-Z0-9_.+-]*) exit 84 ;; esac
test "$toolchain" = "$out/host/bin/$name" && test -x "$toolchain" || exit 84
case "$("$toolchain" -dumpmachine)" in aarch64*-linux*) ;; *) exit 84 ;; esac
{ printf 'TARGET_CC=%s\n' "$name"; "$toolchain" -dumpmachine; "$toolchain" -dumpfullversion; } \
  | tee "$scratch/logs/compiler.txt"
# A package-only target does not run staging-finalize or create out/staging.
# Select the actual build-time STAGING_DIR, not a guessed symlink.
# QEMU still uses only the validated target runtime tree above.
staging="$(make -s --no-print-directory -C "$out" "${args[@]}" printvars VARS=STAGING_DIR |
  sed -n 's/^STAGING_DIR=//p')"
compiler_sysroot="$("$toolchain" -print-sysroot)"
staging="$(realpath -e -- "$staging")"
compiler_sysroot="$(realpath -e -- "$compiler_sysroot")"
case "$staging" in "$out"/host/*/sysroot) ;; *) exit 86 ;; esac
test "$staging" = "$compiler_sysroot"
test -d "$staging/usr/include/SDL2"
hdr="$(find -L "$staging/usr/include" -name drm_mode.h -type f -print -quit)"
test -n "$hdr"
{ printf 'STAGING_DIR=%s\n' "$staging"; printf 'DRM_UAPI=%s\n' "$hdr"; } |
  tee "$scratch/logs/header-sysroot.txt"
mkdir -p "$scratch/include" "$target/qa"
ln -s "$(dirname "$hdr")" "$scratch/include/drm"
for f in lease-guard lease-sim; do
  "$toolchain" -std=c11 -D_GNU_SOURCE -O2 -rdynamic -I"$scratch/include" \
      -I"$staging/usr/include/SDL2" "$proof/$f.c" -ldl -o "$target/qa/$f" \
      2>&1 | tee "$scratch/logs/$f-compile.txt"
  "${qa[@]}" "$target/qa/$f" 2>&1 | tee "$scratch/logs/$f.txt"
done
grep -q '1 modeset, 0 full-master claims' "$scratch/logs/lease-sim.txt"
grep -q 'not an active DRM lease; inherited descriptor preserved' "$scratch/logs/lease-guard.txt"
# The stock launcher accepts an existing .hdi path. This text fixture is not an
# image or firmware; video must refuse the deliberately absent DRM lease before
# gameplay. The exact AArch64 binary is run with immediate symbol resolution.
printf 'synthetic reject-only fixture; not a PC98 disk image\n' > "$target/qa/reject.hdi"
set +e
timeout 20 env -u BANANA_DRM_LEASE_FD LD_BIND_NOW=1 SDL_AUDIODRIVER=dummy SDL_VIDEODRIVER=offscreen \
  EGL_PLATFORM=surfaceless BANANA_KYUHACHI_DIRECT=1 BANANA_SDL_LEASED_TOP=1 \
  SDL_BANANA_PANELS=top SDL_BANANA_TOP=DSI-1 SDL_BANANA_TOP_ROTATION=270 \
  "${qa[@]}" "$binary" --gamefile "$target/qa/reject.hdi" --out "$target/qa" --savedir "$target/qa" \
  > "$scratch/logs/native-refusal.txt" 2>&1
status=$?
set -e
test "$status" -ne 0
test "$status" -ne 124
grep -q 'leased top requires one inherited DRM lease' "$scratch/logs/native-refusal.txt"
! grep -Eiq 'symbol lookup error|error while loading shared libraries' "$scratch/logs/native-refusal.txt"
make -C "$out" "${args[@]}" banana-kyuhachi-legal-info 2>&1 | tee "$scratch/logs/legal-info.log"
test -f "$out/legal-info/manifest.csv"
grep -i 'kyuhachi' "$out/legal-info/manifest.csv" > "$scratch/logs/legal-manifest-package.txt"
if [ "${KYUHACHI_GUEST_SMOKE:-0}" = 1 ]; then
  package_src=$(dirname "$(dirname "$(dirname "$built")")")
  python3 "$proof/guest.py" "$target" "$binary" "$package_src/tests/guest-input.asm" "$scratch/guest" 2>&1 |
      tee "$scratch/logs/guest.txt"
fi
echo 'Package smoke passes: ARM ELF + exact target loader + synthetic top lease + ROM-free refusal. No game/hardware play claim.'
