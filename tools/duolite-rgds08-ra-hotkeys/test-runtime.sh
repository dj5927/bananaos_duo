#!/bin/sh
# Parse with exact shipped RetroArch + SDL; test virtual input with test-only SDL
# from the same version. All writes take place in a fresh caller-provided scratch.
set -eu
[ "$#" -eq 8 ] || {
    echo 'usage: test-runtime.sh qemu-aarch64 .65-runtime-root retroarch.real compiled-fixture.so verified-append.cfg virtual-SDL-lib-dir scratch evidence-output-dir' >&2
    exit 64
}
qemu=$1 stock=$2 ra=$3 witness=$4 append=$5 virtual=$6 scratch=$7 out=$8
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
repo=$(CDPATH= cd -- "$here/../.." && pwd)
profile="$repo/overlay/buildroot/board/duolite/retroarch.cfg"
mapping="$repo/overlay/system/rootfs/usr/share/banana/portmaster/gamecontrollerdb-duolite.txt"
printf '%s  %s\n' \
    13143efc7623669a7f3e81981f90c69f2e77986359b43bbc51b07253e1497393 "$ra" \
    68bf394de019ca794b7a2fced42a6849bff0883f935eb18cf345b20663685403 "$stock/usr/lib/libSDL2-2.0.so.0.3200.10" \
    deb248c5f10598390538864eb2f206305bf2818a8ed45cb3ec3418b6c6f79e89 "$profile" \
    79976f63cc19d1c5400bbef926812c7198a1d583e2624af09025e60e5cc4cb59 "$mapping" |
    sha256sum -c
[ -d "$virtual" ] && [ -f "$virtual/libSDL2-2.0.so.0" ]
[ ! -e "$out" ] && mkdir "$out"
tmp=$(mktemp -d "$scratch/duo-ra-runtime.XXXXXXXX")
trap 'rm -rf "$tmp"' EXIT HUP INT TERM
umask 077
ulimit -c 0
run() {
    name=$1 seq=$2 enabled=$3
    r="$tmp/$name"
    mkdir -p "$r/saves" "$r/states" "$r/tmp" "$r/home" "$r/config" "$r/screenshots" "$r/bios"
    : > "$r/run.cfg"
    printf 'Duo hotkeys synthetic fixture only\n' > "$r/buttons.fixture"
    libraries="$stock/usr/lib:$stock/lib"
    [ "$seq" = parse ] || libraries="$virtual:$libraries"
    files=$profile
    [ "$enabled" = no ] || files="$files|$append"
    cat > "$r/qa-overrides.cfg" <<CONFIG
config_save_on_exit = "true"
savefile_directory = "$r/saves"
savestate_directory = "$r/states"
screenshot_directory = "$r/screenshots"
system_directory = "$r/bios"
video_driver = "null"
video_context_driver = "null"
video_fullscreen = "false"
audio_enable = "false"
audio_driver = "null"
midi_driver = "null"
microphone_driver = "null"
menu_driver = "null"
video_threaded = "false"
fps_show = "false"
video_vsync = "false"
auto_overrides_enable = "false"
network_cmd_enable = "false"
cheevos_enable = "false"
savestate_thumbnail_enable = "false"
content_history_size = "0"
CONFIG
    env -u LD_PRELOAD -u LD_LIBRARY_PATH SDL_VIDEODRIVER=dummy \
        DUO_RA_QA_SEQUENCE="$seq" DUO_RA_QA_MAPPING="$mapping" \
        HOME="$r/home" XDG_CONFIG_HOME="$r/config" XDG_RUNTIME_DIR="$r/tmp" \
        timeout 20 "$qemu" -cpu cortex-a72 -L "$stock" -E LD_LIBRARY_PATH="$libraries" -E LD_BIND_NOW=1 \
        "$ra" --config "$r/run.cfg" --appendconfig "$files|$r/qa-overrides.cfg" --verbose --max-frames=145 \
        -L "$witness" "$r/buttons.fixture" > "$out/$name.log" 2>&1
    grep -qx 'input_enable_hotkey_btn = "5"' "$r/run.cfg"
    grep -qx 'input_load_state_btn = "9"' "$r/run.cfg"
    grep -qx 'input_save_state_btn = "10"' "$r/run.cfg"
    grep -qx 'input_toggle_fast_forward_axis = "+5"' "$r/run.cfg"
    case "$enabled" in
        no) grep -qx 'input_fps_toggle_axis = "nul"' "$r/run.cfg"
            grep -qx 'video_font_enable = "false"' "$r/run.cfg" ;;
        *)  grep -qx 'input_fps_toggle_axis = "+4"' "$r/run.cfg"
            grep -qx 'video_font_enable = "true"' "$r/run.cfg" ;;
    esac
    case "$seq:$enabled" in
        chords:yes) grep -qx 'fps_show = "true"' "$r/run.cfg" ;;
        *) grep -qx 'fps_show = "false"' "$r/run.cfg" ;;
    esac
    case "$seq" in
        chords)
            grep -q 'Duo fixture: SAVE serializer frame ' "$out/$name.log"
            grep -q 'Duo fixture: LOAD serializer frame ' "$out/$name.log"
            grep -q 'Duo fixture: fast forward=1 frame ' "$out/$name.log"
            grep -q 'Duo fixture: fast forward=0 frame ' "$out/$name.log"
            [ -s "$r/states/Duo hotkeys fixture/buttons.state" ]
            [ "$(grep -c 'game buttons L=0 R=0 L2=0 R2=0 frame ' "$out/$name.log")" -eq 4 ] ;;
        unmodified)
            ! grep -Eq 'Duo fixture: (SAVE|LOAD|fast forward=)' "$out/$name.log"
            grep -q 'game buttons L=0 R=1 L2=0 R2=0 frame 25' "$out/$name.log"
            grep -q 'game buttons L=1 R=0 L2=0 R2=0 frame 75' "$out/$name.log"
            grep -q 'game buttons L=0 R=0 L2=0 R2=1 frame 91' "$out/$name.log"
            grep -q 'game buttons L=0 R=0 L2=1 R2=0 frame 110' "$out/$name.log"
            [ -z "$(find "$r/states" -type f -print)" ] ;;
    esac
    grep -E '^(fps_show|video_font_enable|input_(enable_hotkey|fps_toggle|save_state|load_state|toggle_fast_forward)_(axis|btn)) = ' "$r/run.cfg" > "$out/$name.cfg"
    printf '%s\n' "PASS $name"
}
run stock-parser parse no
run candidate-parser parse yes
run stock-chords chords no
run candidate-chords chords yes
run candidate-no-F unmodified yes
