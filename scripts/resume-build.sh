#!/bin/sh
set -eu
ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
cd "$ROOT"

fail() { printf "%s\n" "$*" >&2; exit 1; }
[ "$#" -eq 1 ] || fail "Usage: sh scripts/resume-build.sh PACKAGE"
pkg=$1
case "$pkg" in
    [a-z0-9]*) ;;
    *) fail "Invalid Buildroot package name: $pkg" ;;
esac
case "$pkg" in
    *[!a-z0-9_-]*) fail "Invalid Buildroot package name: $pkg" ;;
esac
[ -s build/work/native/.config ] || fail "No existing Buildroot configuration. Refusing to start a cold build."

matches=0
pkg_dir=
for dir in build/work/native/build/"$pkg"-*; do
    [ -f "$dir/.stamp_configured" ] || continue
    # Exclude similarly named packages, e.g. foo-tools-1.0 when resuming foo.
    version=${dir##*/}; version=${version#"$pkg"-}
    case "$version" in
        [0-9]*|custom) ;;
        *) continue ;;
    esac
    matches=$((matches + 1))
    pkg_dir=$dir
done
[ "$matches" -eq 1 ] || fail "Expected one configured output for $pkg; found $matches. No build started."
[ ! -e "$pkg_dir/.stamp_built" ] || fail "$pkg is already compiled. This command is for compile failures only."
printf "Resuming %s from %s\n" "$pkg" "$pkg_dir"
exec sh scripts/build.sh "$pkg"
