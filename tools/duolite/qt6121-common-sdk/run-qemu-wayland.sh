#!/usr/bin/env bash
# Test only the target QPA and QWidget over a local Weston socket under QEMU.
set -euo pipefail
[[ "${DUO_QT6121_INTERNAL_QA:-}" == 1 && "${RUNNER_ENVIRONMENT:-}" == github-hosted && $# == 4 ]] || exit 78
here=$(cd -- "$(dirname "$0")" && pwd -P)
target=$(realpath "$1")
widget=$(realpath "$2")
root=$(realpath -m "$3")
logs=$(realpath "$4")
[[ ! -e "$root" && "$root" != "$target/"* && "$root" != "/" && -x "$target/usr/bin/weston" ]] || exit 78
[[ ! -v BANANA_DRM_LEASE_FD && ! -v WAYLAND_SOCKET ]] || exit 78
tmp=$(mktemp -d "$logs/.guard.XXXXXX")
sid=
off() {
  if [[ -n "$sid" ]]; then kill "$sid" 2>/dev/null || true; wait "$sid" 2>/dev/null || true; fi
  local name
  for name in null zero urandom; do
      if mountpoint -q "$root/dev/$name"; then sudo -n umount "$root/dev/$name"; fi
  done
  rmdir "$tmp" || true
}
trap off EXIT
trap 'exit 78' INT TERM HUP
mkdir "$root"
cp -a --reflink=auto "$target/." "$root/"
# Revalidate after the copy, before any chroot, mounts or compositor startup.
python3 -B "$here/check-xkb-target.py" "$root" | tee "$logs/xkb-runtime-root.log"
mkdir -p "$root"/{qa,run/qtqa,dev,tmp}
chmod 1777 "$root/tmp"
chmod 0700 "$root/run/qtqa"
install -m 0755 -- "$widget" "$root/qa/widget"
install -m 0755 -- "$(command -v qemu-aarch64-static)" "$root/qa/qemu"
[[ ! -e "$root/dev/dri" && ! -e "$root/dev/input" ]] || exit 78
# No /dev or /proc bind mount. Three ordinary character devices only.
for name in null zero urandom; do
  [[ ! -e "$root/dev/$name" && ! -L "$root/dev/$name" ]] || exit 78
  touch "$root/dev/$name"
  sudo -n mount --bind "/dev/$name" "$root/dev/$name"
done
user="$(id -u):$(id -g)"
[[ "$(id -u)" != 0 ]] || exit 78
run() {
  local sec=$1; shift
  timeout -k 5 "$sec" sudo -n -- env -i PATH=/usr/sbin:/usr/bin:/sbin:/bin \
    XDG_RUNTIME_DIR=/run/qtqa XDG_CONFIG_HOME=/run/qtqa HOME=/run/qtqa \
    XDG_CACHE_HOME=/run/qtqa LC_ALL=C \
    chroot --userspec="$user" "$root" /qa/qemu -cpu cortex-a72 "$@"
}
socket=wayland-duo-smoke
run 60 /usr/bin/weston --backend=headless --renderer=pixman \
  --shell=kiosk-shell.so --no-config --socket="$socket" \
  >"$logs/weston.log" 2>&1 &
sid=$!
for attempt in $(seq 1 100); do
  [[ ! -S "$root/run/qtqa/$socket" ]] || break
  kill -0 "$sid" 2>/dev/null || { echo 'BLOCKED: Weston exited before its socket'; exit 78; }
  sleep 0.1
done
[[ -S "$root/run/qtqa/$socket" ]] || { echo 'BLOCKED: Weston socket did not appear'; exit 78; }
# QEMU -E applies these variables to the guest only, not sudo or chroot.
run 20 -E "WAYLAND_DISPLAY=$socket" -E QT_QPA_PLATFORM=wayland \
    -E WAYLAND_DEBUG=1 -E QT_DEBUG_PLUGINS=1 /qa/widget >"$logs/widget.log" 2>&1
grep -F 'DUOLITE_QT6_WAYLAND_OK qpa=wayland xdg_surface=exposed widget_pixels=48 qt=6.12.1 modules=gui-private,concurrent,dbus,multimedia' "$logs/widget.log"
# Qt 6.12 logs the target library path before the exact loaded action.
grep -Fx 'qt.core.library: "/usr/lib/qt6/plugins/platforms/libqwayland.so" loaded library' "$logs/widget.log"
grep -E 'xdg_surface[@#][0-9]+\.configure\(' "$logs/widget.log"
printf '%s\n' 'QT6121_HOSTED_RUNTIME_OK qemu=arm64 drm=no moc=ok rcc=ok compositor_readback=not_tested'
