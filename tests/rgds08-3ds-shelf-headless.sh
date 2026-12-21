#!/bin/sh
# Native banana-ui must be built from the prepared source (ordinary, no test linker hooks needed).
set -eu
[ "$#" = 2 ] || { echo "usage: $0 ABS_ASSET_DIR ABS_UI_OR_QEMU_WRAPPER" >&2; exit 2; }
assets=$1 ui=$2
case "$assets:$ui" in /*:/*) ;; *) exit 2 ;; esac
test -d "$assets/fonts"
test -x "$ui"
scratch=$(mktemp -d)
cleanup() { rc=$?; trap - EXIT; if [ "$rc" != 0 ]; then cat "$scratch"/*.log >&2; fi; rm -rf -- "$scratch"; exit "$rc"; }
trap cleanup EXIT
trap 'exit 1' HUP INT TERM
mkdir -p "$scratch/data" "$scratch/share" "$scratch/roms/legacy" "$scratch/roms/native" \
    "$scratch/roms/3ds/Media" "$scratch/roms/3ds/UPDATA_DLC" "$scratch/roms/3ds/Pocket Native" \
    "$scratch/roms/3ds/Pocket-Native" "$scratch/roms/3ds/Categories/Empty" "$scratch/roms/3ds/Directory.3ds"
cat > "$scratch/systems.conf" <<'INI'
[3ds]
name = Nintendo 3DS
folder = 3ds
ext = 3ds 3dsx cci cxi app elf axf
always = yes
run = /bin/false %ROM%

[n3ds]
name = Legacy 3DS
folder = legacy
ext = 3ds
always = yes
run = /bin/false %ROM%

[3ds_native]
name = Existing custom 3DS Native
folder = native
ext = elf
always = yes
run = /bin/false %ROM%

[ports]
name = Ports
ext = sh
always = yes
run = /bin/false %ROM%

[nds]
name = Nintendo DS
ext = nds
always = yes
run = /bin/false %ROM%

[peeldisplay]
name = Peel 3DS Display Test
ext = peelqa
always = yes
run = /bin/false %ROM%
INI
# Inert filename fixtures. Nothing is ever executed or treated as a real game.
for folder in Media UPDATA_DLC "Pocket Native" Pocket-Native; do
    : > "$scratch/roms/3ds/$folder/NotAGame.3ds"
done
: > "$scratch/roms/3ds/Categories/Empty/README.txt"
mkfifo "$scratch/roms/3ds/NotAFile.elf"
ln -s "$scratch/missing.3ds" "$scratch/roms/3ds/Dangling.3ds"
printf 'rows=2\nports=1\n' > "$scratch/data/home-layout.conf"
cp "$scratch/data/home-layout.conf" "$scratch/original-layout.conf"

settings()
{
    cat > "$scratch/data/settings.conf" <<INI
wifi=off
bluetooth=off
theme=dark
language=en
$*
INI
}

run()
{
    name=$1 script=$2
    BANANA_BOARD=duolite BANANA_LANG_MISSING="$scratch/lang-missing.txt" \
    BANANA_DUOLITE_RGDS08_HOME_DEFAULTS=0 "$ui" \
        --assets "$assets" --banana "$scratch/share" --systems "$scratch/systems.conf" \
        --roms "$scratch/roms" --data "$scratch/data" --size 1280x960 --top-width 1707 \
        --headless "$scratch/out-" --script "$script" > "$scratch/$name.log" 2>&1
}
absent()
{
    case_id=$1
    rc=0
    run "absent-$case_id" "homeid $case_id" || rc=$?
    [ "$rc" -eq 2 ]
    grep -Fq "homeid $case_id: not on the shelf" "$scratch/absent-$case_id.log"
}

settings 'shelf.3ds=auto
shelf.3ds_native=auto'
absent 3ds
absent n3ds
absent 3ds_native
run stock 'homeid ports; homeid nds; homeid peeldisplay; homeid files'
for id in ports nds peeldisplay files; do grep -Fq "homeid $id: tile" "$scratch/stock.log"; done

settings 'shelf.3ds=show
shelf.n3ds=show
shelf.3ds_native=show'
run show 'homeid 3ds; press a; press x; press b; homeid n3ds; homeid 3ds_native'
for id in 3ds n3ds 3ds_native; do grep -Fq "homeid $id: tile" "$scratch/show.log"; done
grep -Fq 'press a: used, view 1' "$scratch/show.log"
! grep -Fq 'press x: game page for' "$scratch/show.log"

printf 'scanner fixture\n' > "$scratch/roms/3ds/Categories/Game.3DS"
printf 'scanner fixture\n' > "$scratch/roms/legacy/Legacy.3ds"
printf 'scanner fixture\n' > "$scratch/roms/native/Custom.elf"
settings 'shelf.3ds=auto
shelf.n3ds=auto
shelf.3ds_native=auto'
run with_games 'homeid 3ds; press a; press x; press b; homeid n3ds; press a; press x; press b; homeid 3ds_native; press a; press x'
for file in 3ds/Categories/Game.3DS legacy/Legacy.3ds native/Custom.elf; do
    grep -Fq "press x: game page for $scratch/roms/$file" "$scratch/with_games.log"
done
! grep -Fq 'NotAGame.3ds' "$scratch/with_games.log"

settings 'shelf.3ds=hide
shelf.n3ds=hide
shelf.3ds_native=hide'
absent 3ds
absent n3ds
absent 3ds_native
cmp "$scratch/original-layout.conf" "$scratch/data/home-layout.conf"
echo '3DS shelf: automatic/always/hidden, empty UI, existing games, helper folders, and original layout/Tools/Ports pass'
