#!/bin/sh
# Private ROM-free detector run only through BananaOS Ports (not through SSH).
# Put the probe binary beside this script in a dedicated .easypsp-import folder.
set -eu
PATH=/usr/bin:/bin
export PATH
deny() { printf '%s\n' "EASYPSP_DUO_DENY $1" >&2; exit 78; }
[ "$#" = 0 ] || deny 'no-options-or-game-launch'
[ "$(uname -m)" = aarch64 ] || deny 'native-aarch64-required'
[ "$(cat /etc/banana/board 2>/dev/null)" = duolite ] || deny 'wrong-board'
[ "$(cat /etc/banana/release 2>/dev/null)" = 0.8.0-alpha.2 ] || deny 'requires-measured-alpha.2-base'
[ "${BANANA_SYSTEM:-}" = ports ] || deny 'start-from-Ports-with-existing-display-owner'
[ "${BANANA_PORT_GPU_DRIVER:-}" = freedreno ] || deny 'stock-freedreno-Ports-session-required'
case "${BANANA_DRM_LEASE_FD:-}" in ''|*[!0-9]*) deny 'stock-top-lease-required' ;; esac
icd=/usr/share/vulkan/icd.d/freedreno_icd.cortex-a73.json
[ -r "$icd" ] && [ -r /usr/lib/libvulkan_freedreno.so ] || deny 'stock-Turnip-unavailable'
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd -P)
probe="$here/.easypsp-import/probe"
[ -x "$probe" ] || deny 'matched-import-probe-missing'
exec env -i PATH=/usr/bin:/bin LC_ALL=C HOME=/nonexistent \
    MESA_SHADER_CACHE_DISABLE=true VK_DRIVER_FILES="$icd" VK_ICD_FILENAMES="$icd" \
    VK_LOADER_LAYERS_DISABLE='~all~' "$probe" "$BANANA_DRM_LEASE_FD"
