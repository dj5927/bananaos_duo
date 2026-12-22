#!/bin/sh
set -eu
# Use a dedicated QA root, never in a stock Ports or firmware session.
[ "${DUO_WAYLAND_QA:-}" = 1 ] || exit 78
[ "$#" = 2 ] || exit 78
case "$1:$2" in /*:/*) ;; *) exit 78;; esac
[ -x "$1" ] && [ -x "$2" ] || exit 78
# Reject display ownership via a live physical Ports session or any inherited socket.
[ -z "${BANANA_DRM_LEASE_FD+x}${WAYLAND_SOCKET+x}" ] || exit 78
command -v timeout >/dev/null || exit 78
umask 077
r=$(mktemp -d)
pid=
cleanup() {
  if [ -n "$pid" ]; then kill "$pid" 2>/dev/null || :; wait "$pid" 2>/dev/null || :; fi
  rm -f -- "$r/wayland-duo-smoke" "$r/wayland-duo-smoke.lock"
  rmdir "$r" 2>/dev/null || :
}
trap cleanup EXIT
trap 'exit 78' HUP INT TERM
socket=wayland-duo-smoke
env -i PATH=/usr/bin:/bin HOME="$r" XDG_RUNTIME_DIR="$r" XDG_CONFIG_HOME="$r" \
  XDG_CACHE_HOME="$r" timeout -k 2 10 "$1" --backend=headless --renderer=pixman \
  --shell=kiosk-shell.so --no-config --socket="$socket" &
pid=$!
i=0
until [ -S "$r/$socket" ]; do
  kill -0 "$pid" 2>/dev/null || exit 78
  [ "$i" -lt 50 ] || exit 78
  i=$((i+1))
  sleep 0.1
done
env -i PATH=/usr/bin:/bin HOME="$r" XDG_RUNTIME_DIR="$r" XDG_CONFIG_HOME="$r" \
  XDG_CACHE_HOME="$r" WAYLAND_DISPLAY="$socket" QT_QPA_PLATFORM=wayland \
  QT_DEBUG_PLUGINS=1 timeout -k 2 5 "$2"
