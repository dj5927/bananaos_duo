#!/bin/sh
set -eu
src=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
out=$(mktemp -d)
trap 'rm -f -- "$out/host" "$out/arm"; rmdir -- "$out"' EXIT
compile() { "$1" -std=c11 -O2 -Wall -Wextra -Werror "$2" "$src/session.c" "$src/owned_pair_api.c" -o "$3"; }
compile "${CC:-cc}" -fsanitize=undefined "$out/host"
runs() {
    for s in normal disconnect forced; do
        PEEL_DUO_OWNER_PATTERN_QA=1 "$@" --no-rom-pattern "$s"
    done
    unset PEEL_DUO_OWNER_PATTERN_QA
    ret=0; "$@" --no-rom-pattern normal || ret=$?
    [ "$ret" -eq 78 ]
    ret=0; PEEL_DUO_OWNER_PATTERN_QA=1 "$@" --no-rom-pattern /never/open/demo.3ds || ret=$?
    [ "$ret" -eq 78 ]
}
runs "$out/host"
case "${CROSS_CC:-}:${QEMU_ARM64:-}" in
:) ;;
:*|*:) printf 'provide both CROSS_CC and QEMU_ARM64\n' >&2; exit 78;;
*) compile "$CROSS_CC" -static "$out/arm"; runs "$QEMU_ARM64" "$out/arm";;
esac
