#!/bin/sh
set -eu
HERE=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
a=$(cat /proc/sys/kernel/random/uuid)
b=$(cat /proc/sys/kernel/random/uuid)
test "$a" != "$b"
sed "s/@DUO_ROOT_A@/$a/g" "$HERE/banana.conf" > "$BINARIES_DIR/banana.conf"
sed -e "s/@DUO_ROOT_A@/$a/g" -e "s/@DUO_ROOT_B@/$b/g" "$HERE/genimage.cfg" > "$BUILD_DIR/duolite-genimage.cfg"
rm -rf "$BUILD_DIR/genimage-duolite.tmp"
genimage --rootpath "$TARGET_DIR" --tmppath "$BUILD_DIR/genimage-duolite.tmp" \
    --inputpath "$BINARIES_DIR" --outputpath "$BINARIES_DIR" --config "$BUILD_DIR/duolite-genimage.cfg"
gzip -kf6 "$BINARIES_DIR/banana-duolite.img"
( cd "$BINARIES_DIR" && sha256sum banana-duolite.img.gz > banana-duolite.img.gz.sha256 )
