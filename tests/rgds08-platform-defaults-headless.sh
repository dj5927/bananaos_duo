#!/bin/sh
# Headless banana-ui (compiled with the trial macro and the test-only core presence wrapper).
# Usage: sh tests/rgds08-platform-defaults-headless.sh ABS_ASSET_DIR ABS_UI_OR_QEMU_WRAPPER
set -eu

[ "$#" = 2 ] || { echo "usage: $0 ABS_ASSET_DIR ABS_UI_OR_QEMU_WRAPPER" >&2; exit 2; }
assets=$1
ui=$2
case "$assets:$ui" in /*:/*) ;; *) exit 2 ;; esac
test -d "$assets/fonts"
test -x "$ui"
scratch=$(mktemp -d)
cleanup() { rc=$?; trap - EXIT; if [ "$rc" != 0 ]; then cat "$scratch"/*.log >&2; fi; rm -rf -- "$scratch"; exit "$rc"; }
trap cleanup EXIT
trap 'exit 1' HUP INT TERM
mkdir -p "$scratch"/roms/gba "$scratch"/roms/nes "$scratch"/roms/ports "$scratch"/share
# Deliberately not a ROM. The test opens its menu only; it is never executed.
printf 'headless frontend filename fixture\n' > "$scratch"/roms/gba/Fixture.gba
cat > "$scratch/systems.conf" <<'INI'
[gba]
name = Game Boy Advance
ext = gba
always = yes
run = /bin/false %ROM%

[nes]
name = NES
ext = nes
always = yes
run = /bin/false %ROM%

[ports]
name = Ports
ext = sh
always = yes
run = /bin/false %ROM%
INI
run()
{
    name=$1 flag=$2 parental=$3 script=$4
    mkdir "$scratch/$name"
    cat > "$scratch/$name/settings.conf" <<INI
wifi=off
bluetooth=off
theme=dark
language=en
parental=$parental
core.gba=gpsp
INI
    BANANA_BOARD=duolite BANANA_LANG_MISSING="$scratch/$name/lang-missing.txt" \
    BANANA_DUOLITE_RGDS08_HOME_DEFAULTS="$flag" "$ui" \
        --assets "$assets" --banana "$scratch/share" --systems "$scratch/systems.conf" \
        --roms "$scratch/roms" --data "$scratch/$name" --size 1280x960 --top-width 1707 \
        --headless "$scratch/$name/" --script "$script" > "$scratch/$name.log" 2>&1
    sed -i 's/^banana-ui: //' "$scratch/$name.log"
}
expect() { grep -Eq "$2" "$scratch/$1.log"; }
absent() { ! grep -Eq "$2" "$scratch/$1.log"; }

run shortcut 1 off 'homeid gba; press x; shot opened; press right; press b; press x; touch 1 60 442; press x; press b'
[ "$(grep -c '^press x: platform defaults core.gba$' "$scratch/shortcut.log")" -eq 3 ]
[ "$(grep -c '^press b: settings closed$' "$scratch/shortcut.log")" -eq 2 ]
expect shortcut '^touch 60 442: settings result 3$'
grep -Eq '^core\.gba[[:space:]]*=[[:space:]]*mgba$' "$scratch/shortcut/settings.conf"

# Root Settings -> Other systems -> existing Emulators page still needs three B presses.
run manual 1 off 'press start; touch 1 300 100; touch 1 300 100; press down; press down; press down; press down; press down; press a; press b; press b; press b'
[ "$(grep -c '^press b: settings result ' "$scratch/manual.log")" -eq 2 ]
[ "$(grep -c '^press b: settings closed$' "$scratch/manual.log")" -eq 1 ]

run default '' off 'homeid gba; press x; press x; press a; press x'
absent default 'platform defaults'
expect default '^press x: game page for .*/Fixture.gba$'
run parent 1 on 'homeid gba; press x'
absent parent 'platform defaults'
expect parent '^press x: used, view 0 '
run missing 1 off 'homeid nes; press x; press x; homeid ports; press x'
absent missing 'platform defaults'
[ "$(grep -c '^press x: used, view 0 ' "$scratch/missing.log")" -eq 3 ]

run legacy_edit 1 off 'homeid gba; touch 1 610 440; press x; press x; press b'
expect legacy_edit '^touch 610 440: used$'
[ "$(grep -c '^press x: platform defaults core.gba$' "$scratch/legacy_edit.log")" -eq 1 ]
expect legacy_edit '^press b: settings closed$'

echo 'RG DS .38 shortcut: native row, controller/touch back, manual breadcrumbs, disabled/guarded fallback, and old edit pass'
