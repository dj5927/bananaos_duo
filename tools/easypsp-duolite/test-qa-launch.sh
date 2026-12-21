#!/bin/bash
set -euo pipefail
[ "$#" -eq 3 ] || { echo "usage: $0 qa-binary stock-rootfs private-sdl-libdir" >&2; exit 2; }
exe="$(realpath -- "$1")"; stock="$(realpath -- "$2")"; private="$(realpath -- "$3")"
test -f "$exe" && test -d "$stock/lib" && test -d "$private"
LC_ALL=C readelf -h "$exe" | grep -q "Machine:.*AArch64"
if readelf -d "$exe" | grep -qi "libmali"; then echo "unexpected Mali library" >&2; exit 4; fi
trace="$(mktemp -d)"; mkdir "$trace/home"
# Preserve traces for developers; only the exact staged QA executable is supported.
q() {
  env -i PATH="$PATH" HOME="$trace/home" XDG_CONFIG_HOME="$trace/home" XDG_DATA_HOME="$trace/home" \
    SDL_VIDEODRIVER=invalid-synthetic-test BANANA_DRM_LEASE_FD=9999 \
    timeout 25s qemu-aarch64 -strace -cpu cortex-a72 -L "$stock" \
    -E LD_LIBRARY_PATH="$private:$stock/lib" -E LD_BIND_NOW=1 "$exe" "$@"
}
q --version >"$trace/version.out" 2>"$trace/version.trace"
grep -F "Duo Lite synthetic QA only" "$trace/version.out"
q --duolite-lower-panel-proof >"$trace/canvas.out" 2>"$trace/canvas.trace"
grep -F "PASS actual EasyPSP lower Canvas" "$trace/canvas.out"
deny() {
  local id="$1" rc=0; shift
  q "$@" >"$trace/$id.out" 2>"$trace/$id.trace" || rc=$?
  test "$rc" = 64 && test ! -s "$trace/$id.out" && grep -qF "normal game and hardware startup disabled" "$trace/$id.trace"
}
deny noargs
deny game synthetic-must-not-open.iso
deny extra --duolite-lower-panel-proof synthetic-must-not-open.iso
deny firmware --banana-install-firmware synthetic-must-not-open.iso
# The complete PPSSPP link reads only this standard CPU topology file before main.
# Never allow display, GPU, input, other system device, configuration or content paths.
grep -Eh "/dev/(dri|mali|input|dma_heap|fb[0-9])|/sys/(class/drm|devices)|synthetic-must-not-open[.]iso|ppsspp[.]ini|controls[.]ini|PSP/SYSTEM" "$trace/"*.trace >"$trace/guard-paths" || [ "$?" -eq 1 ]
if grep -Evq '^[0-9]+ openat\(AT_FDCWD,"/sys/devices/system/cpu/present",O_RDONLY\) = [0-9]+[[:space:]]*$' "$trace/guard-paths" || grep -Fq "$trace/home/" "$trace/"*.trace; then
  echo "Unexpected device or content path; see $trace" >&2; exit 5
fi
test -z "$(find "$trace/home" -type f -print -quit)"
printf "PASS 4 startup denials and 2 supported QA modes. No hardware/content/config access. Traces: %s\n" "$trace"
