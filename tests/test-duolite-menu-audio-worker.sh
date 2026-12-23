#!/bin/sh
# Uses a fixture ALSA implementation, no device and no user/card data.
set -eu
source_dir=${1:-build/source}
source_dir=$(cd "$source_dir" && pwd)
temp=$(mktemp -d)
trap 'rm -rf "$temp"' EXIT HUP INT TERM
"${CXX:-c++}" -std=c++17 -O2 -pthread -Wall -Wextra -Werror -DBANANA_ALSA \
    -DBANANA_MENU_AUDIO_TEST_ROUTE=\""$temp/route"\" \
    -I"$source_dir/ui/tests/duolite-audio-fixture" \
    "$source_dir/ui/src/sound.cpp" "$source_dir/ui/tests/duolite-menu-audio-test.cpp" \
    -o "$temp/duolite-menu-audio-test"
"$temp/duolite-menu-audio-test" "$temp"
