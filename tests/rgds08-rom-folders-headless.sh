#!/bin/sh
# Regression at the real banana-ui --headless entry, with inert filenames only.
set -eu
[ "$#" = 2 ] || { echo "usage: $0 ABS_ASSET_DIR ABS_BANANA_UI_OR_QEMU_WRAPPER" >&2; exit 2; }
assets=$1 ui=$2
case "$assets:$ui" in /*:/*) ;; *) exit 2 ;; esac
test -d "$assets/fonts"
test -x "$ui"
scratch=$(mktemp -d)
cleanup() { rc=$?; trap - EXIT; if [ "$rc" != 0 ]; then cat "$scratch"/*.log >&2; fi; rm -rf -- "$scratch"; exit "$rc"; }
trap cleanup EXIT
trap 'exit 1' HUP INT TERM
mkdir -p "$scratch/data" "$scratch/share" "$scratch/outside" \
    "$scratch/roms/arcade/_01" "$scratch/roms/arcade/_02" "$scratch/roms/arcade/Plain" \
    "$scratch/roms/snes/_액션/_Nested/Category/Other" "$scratch/roms/ports/_Game" \
    "$scratch/roms/3ds/_Empty" "$scratch/roms/3ds/Pocket Native/_Helper"
for f in arcade/_01/hook.zip arcade/_02/next.zip arcade/Plain/Flatten.zip \
         snes/_액션/_Nested/Category/Other/Scene.zip ports/_Game.sh ports/_Game/Helper.sh \
         "3ds/Pocket Native/_Helper/Helper.3ds"; do
    printf 'fixture filename only\n' > "$scratch/roms/$f"
done
printf 'must not be scanned\n' > "$scratch/outside/Escaped.zip"
ln -s "$scratch/outside" "$scratch/roms/arcade/_Escape"
ln -s "$scratch/roms/arcade" "$scratch/roms/arcade/_01/_Loop"
cat > "$scratch/roms/arcade/gamelist.xml" <<'XML'
<?xml version="1.0"?>
<gameList>
  <!-- <game><path>./_01/hook.zip</path><name>Wrong</name></game> -->
  <folder><path>./_01</path><name>Folder metadata</name></folder>
  <game id="1"><path>./_01/hook.zip</path><name>[0001] 후크</name></game>
  <game><path>./_02/next.zip</path><name>Next in second folder</name></game>
</gameList>
XML
cat > "$scratch/systems.conf" <<'INI'
[arcade]
name = Arcade
ext = zip
run = /bin/false %ROM%

[snes]
name = Super Nintendo
ext = zip png
run = /bin/false %ROM%

[ports]
name = Ports
ext = sh
flat = yes
always = yes
run = /bin/false %ROM%

[3ds]
name = Nintendo 3DS
ext = 3ds
always = yes
run = /bin/false %ROM%
INI
python3 - "$scratch/roms/snes/_액션/_액션.png" <<'PY'
from PIL import Image
import sys
Image.new("RGB", (48, 48), (255, 0, 241)).save(sys.argv[1])
PY

run()
{
    name=$1 theme=$2 script=$3
    cat > "$scratch/data/settings.conf" <<INI
wifi=off
bluetooth=off
theme=$theme
language=ko
shelf.3ds=auto
INI
    BANANA_BOARD=duolite BANANA_LANG_MISSING="$scratch/lang-missing.txt" \
    BANANA_DUOLITE_RGDS08_HOME_DEFAULTS=0 "$ui" \
        --assets "$assets" --banana "$scratch/share" --systems "$scratch/systems.conf" \
        --roms "$scratch/roms" --data "$scratch/data" --size 1280x960 --top-width 1707 \
        --headless "$scratch/$name-" --script "$script" > "$scratch/$name.log" 2>&1
}
contains() { grep -Fq "$2" "$scratch/$1.log"; }
count() { [ "$(grep -Fc "$2" "$scratch/$1.log")" -eq "$3" ]; }

# X on a folder is not a game. First true game row gets its Korean alias;
# B from the second group retains that group at index 1 on the root shelf.
run browse dark 'homeid arcade; press a; press x; press a; press x; press b; press y; press b; press right; press a; press x; press b; press b; press a; press x; press b; press b; press right; press x; press b; press b; homeid favorites; press a; press x'
count browse 'game page title: [0001] 후크' 2
count browse "game page for $scratch/roms/arcade/_02/next.zip" 2
contains browse "game page for $scratch/roms/arcade/Plain/Flatten.zip"
grep -qx 'arcade/_01/hook.zip' "$scratch/data/favorites.txt"
! grep -Eq 'game page for .*(Escaped|_Loop)' "$scratch/browse.log"

# A/B with a nested scope returns the game and the parent folder, without
# executing it. The synthetic file also proves literal-path resume lookup.
run launch dark 'homeid arcade; press a; press a; press a; wait 3500; wait 1; gameend; press x; press b; press b; press a; press x'
contains launch "$scratch/roms/arcade/_01/hook.zip (system arcade)"
count launch 'game page title: [0001] 후크' 2
printf 'rom=%s\nemulator=fixture\n' "$scratch/roms/arcade/_02/next.zip" > "$scratch/data/resume-boot"
run resume dark 'resumeboot; wait 1; gameend; press x'
contains resume "resume after power-off: $scratch/roms/arcade/_02/next.zip (fixture)"
contains resume "game page for $scratch/roms/arcade/_02/next.zip"
test ! -e "$scratch/data/resume-boot"

# Launch entry and nested A/B are tested in the existing Carts theme too.
run carts carts 'homeid arcade; press a; press a; press x; press b; press b; press right; press a; press x'
contains carts 'game page title: [0001] 후크'
contains carts "game page for $scratch/roms/arcade/_02/next.zip"

# An actual rendered screenshot must contain the thumbnail's distinct
# color. The same PNG extension is recognized for games on this shelf,
# but its matching _액션.png remains artwork, including after descent.
run art dark 'homeid snes; press a; shot group; touch 1 612 442; press a; press x; press b; press right; press x; press b; touch 1 28 442; press x; press b; press b'
count art "game page for $scratch/roms/snes/_액션/_Nested/Category/Other/Scene.zip" 2
! grep -Fq 'game page for '"$scratch"'/roms/snes/_액션/_액션.png' "$scratch/art.log"
python3 - "$scratch/art-group-top.png" <<'PY'
from PIL import Image
import sys
colors = Image.open(sys.argv[1]).convert("RGB").getcolors(maxcolors=2_000_000)
assert colors is not None
assert sum(n for n, (r, g, b) in colors if r > 242 and g < 15 and b > 222) > 500
PY

run ports dark 'homeid ports; press a; press x'
contains ports "game page for $scratch/roms/ports/_Game.sh"
! grep -Fq 'Helper.sh' "$scratch/ports.log"
rc=0
run hide_3ds dark 'homeid 3ds' || rc=$?
[ "$rc" -eq 2 ]
contains hide_3ds 'homeid 3ds: not on the shelf'

# Existing Delete game confirms twice. It deletes one disposable fixture
# only, and the same nested scope remains open afterwards.
printf 'delete only this fixture\n' > "$scratch/roms/arcade/_01/Zdelete.zip"
run deletion dark 'homeid arcade; press a; press a; press right; press x; press up; press a; press a; press x'
contains deletion "deleted $scratch/roms/arcade/_01/Zdelete.zip"
contains deletion "game page for $scratch/roms/arcade/_01/hook.zip"
test ! -e "$scratch/roms/arcade/_01/Zdelete.zip"
test -e "$scratch/roms/arcade/_01/hook.zip"
test -e "$scratch/roms/arcade/Plain/Flatten.zip"
test -e "$scratch/outside/Escaped.zip"

# Rename forces a catalogue rebuild; keep the actual game's row in _01.
run rename dark 'homeid arcade; press a; press a; press x; press down; press a; type -edited; press start; press b; press x'
contains rename 'titles arcade/_01/hook.zip: "[0001] 후크-edited"'
contains rename 'game page title: [0001] 후크-edited'
contains rename "game page for $scratch/roms/arcade/_01/hook.zip"

echo 'Folders: Korean alias/thumbnail, real game rows, flattening, A/B/touch, Favorites/launch/resume/delete/rename, and 3DS/Ports pass'
