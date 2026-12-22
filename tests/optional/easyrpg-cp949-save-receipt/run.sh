#!/usr/bin/env bash
set -euo pipefail
usage(){ echo 'Usage: run.sh PREPARED_BANANA_SOURCE BUILDROOT_OUT PINNED_TESTGAME_TAR [ARM_PLAYER] (QEMU=qemu-aarch64 overrides host tool)' >&2; exit 2; }
[[ $# == 3 || $# == 4 ]] || usage
kit=$(cd "$(dirname "$0")" && pwd); source=$(realpath "$1"); out=$(realpath "$2"); tg=$(realpath "$3"); R="$out/target"; H="$out/host"; Q=$(command -v "${QEMU:-qemu-aarch64}"); Q=$(realpath "$Q"); S="$source/system/rootfs/usr/libexec/banana"; SDL="$R/usr/lib/banana/duolite-easyrpg/common/lib"; P=$(realpath "${4:-$R/usr/lib/banana/duolite-easyrpg/easyrpg/easyrpg-player}"); SYS="$H/aarch64-buildroot-linux-gnu/sysroot"; LOADER="$R/lib/ld-linux-aarch64.so.1"; LIBS="$SDL:$R/usr/lib:$R/lib"; FILTER="$R/usr/lib/libfreetype.so.6:libfreetype.so.6"
D=$(mktemp -d "${RUNNER_TEMP:-${TMPDIR:-/tmp}}/duo-cp949-receipt.XXXXXX"); echo "Receipt scratch: $D"; export TMPDIR="$D"
test -x "$P" && test -x "$LOADER" && test -s "$SDL/libSDL2-2.0.so.0" && test -x "$S/run-rpg" && test -x "$S/run-rpg-duolite"
trace=$("$Q" -cpu cortex-a72 -L "$R" "$LOADER" --list --inhibit-rpath "$FILTER" --library-path "$LIBS" "$P"); printf '%s\n' "$trace" > "$D/load-proof.log"; awk -v r="$R/" -v s="$SDL/libSDL2-2.0.so.0" '$2=="=>" && index($3,r)!=1 {bad=1} $3==s {priv=1} END{exit bad||!priv}' "$D/load-proof.log" || { echo 'SKIP optional fixture: pre-finalize loader resolves non-target libraries'; exit 77; }
"$H/bin/aarch64-linux-g++" -std=c++17 -O1 -march=armv8-a "$kit/fixture.cpp" -o "$D/fixture" -llcf -licui18n -licuuc -licudata -linih -lexpat
"$H/bin/aarch64-linux-gcc" -shared -fPIC -O1 -I"$SYS/usr/lib/banana/duolite-easyrpg-sdk/include/SDL2" "$kit/sdl-probe.c" -o "$D/probe.so" -ldl
python3 "$kit/fixtures.py" "$D" "$tg" "$Q" "$R" "$D/fixture"
mkdir -p "$D/runtime/easyrpg" "$D/runtime/common/lib" "$D/data/banana"; ln -s "$SDL/libSDL2-2.0.so.0" "$D/runtime/common/lib/libSDL2-2.0.so.0"; echo duolite > "$D/board"; echo duolite-easyrpg-kms-pilot-v1 > "$D/pilot"; exec 8<"$D/board"
for key in easyrpg/QA/A easyrpg/QA/B; do h=$(printf '%s' "$key"|od -An -tx1|tr -d ' \n'); printf '%s.encoding = 949\n%s.filename_encoding = 949\n' "$h" "$h"; done > "$D/data/banana/rpg-per-game.conf"
python3 - "$S/run-rpg-duolite" "$D" "$S/run-rpg" <<'PY'
import pathlib,sys
s,d,orig=map(pathlib.Path,sys.argv[1:]); t=s.read_text()
for a,b in {'/usr/lib/banana/duolite-easyrpg':d/'runtime','/etc/banana/board':d/'board','/usr/share/banana/duolite/easyrpg-kms-pilot':d/'pilot','/usr/libexec/banana/run-rpg-duolite':d/'run-rpg-duolite','/usr/libexec/banana/run-rpg':orig}.items(): t=t.replace(a,str(b))
(d/'run-rpg-duolite').write_text(t);(d/'run-rpg-duolite').chmod(0o755)
PY
cat > "$D/runtime/easyrpg/easyrpg-player" <<WRAP
#!/bin/sh
[ "\$SDL_VIDEODRIVER" = kmsdrm ] && [ "\$BANANA_TOP" = DSI-1 ] && [ "\$BANANA_SA_CMD" = "\$BANANA_RA_CMD" ] || exit 91
printf '%s\n' "\$@" > "\$QA_RUN/argv"
printf '%s\n' "\$BANANA_RPG_ENCODING/\$BANANA_RPG_FILENAME_ENCODING" > "\$QA_RUN/encoding"
unset LD_LIBRARY_PATH; export SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
case "\$QA_MODE" in new|picture) set -- "\$@" --new-game --start-map-id 1 --start-position 4 4;; load) set -- "\$@" --load-game-id 1;; esac
exec "$Q" -cpu cortex-a72 -L "$R" -E LD_PRELOAD="$D/probe.so" "$LOADER" --inhibit-rpath "$FILTER" --library-path "$LIBS" "$P" "\$@" --window --no-rtp --seed 267 --log-file "\$QA_RUN/game.log" --no-log-color
WRAP
chmod +x "$D/runtime/easyrpg/easyrpg-player"; job=; trap 'if [ -n "$job" ]; then kill "$job" 2>/dev/null || :; wait "$job" || :; fi' EXIT
count(){ if [ -s "$s/frames" ]; then wc -l < "$s/frames"; else echo 0; fi; }
waitframe(){ for _ in $(seq 1 175); do kill -0 "$job" 2>/dev/null || { tail -26 "$s/launch.log"; return 1; }; [ "$(count)" -lt "$1" ] || return 0; sleep .15; done; tail -26 "$s/launch.log"; return 1; }
run_case() {
 local g=$1 mode=$2 entry=$3 expected=$4 marker=$5 key= group=$1 old
 s="$D/$g-$mode"; mkdir "$s"; mkfifo "$s/cmd"; exec 7<>"$s/cmd"; [ "$mode" != new ] || key=1; [ "$g" != negative ] || group=B
 env QA_RUN="$s" QA_MODE="$mode" BANANA_GAME_KEY="easyrpg/QA/$group" BANANA_DRM_LEASE_FD=8 BANANA_RA_CMD="$s/cmd" BANANA_RPG_DATA="$D/data" BANANA_RPG_LOG=0 BANANA_SA_DUO_MENU=1 SAVEQA_FRAMES="$s/frames" SAVEQA_KEY="$key" timeout 70 "$D/run-rpg-duolite" easyrpg "$entry" >"$s/launch.log" 2>&1 & job=$!
 waitframe 10; grep -qxF '949/949' "$s/encoding"; test "$(awk '/^--save-path$/{getline;print}' "$s/argv")" = "$expected"; test "$(awk '/^--encoding$/{getline;print}' "$s/argv")" = 949
 if [ "$mode" = new ]; then for _ in $(seq 1 155); do test ! -s "$marker" || break; sleep .17; done; test -s "$marker"; fi
 if [ "$mode" = load ]; then
   for _ in $(seq 1 150); do if grep -q "Loading Save Save01.lsd" "$s/launch.log"; then break; fi; kill -0 "$job"; sleep .15; done
   grep -q "Loading Save Save01.lsd" "$s/launch.log"
 fi
 if [ "$mode" = picture ]; then
   waitframe 150; test -s "$s/frame-600.bmp"
 else
   printf 'PAUSE\n' >&7; sleep .6; old=$(count); sleep .65; test "$(count)" -eq "$old"; printf 'RESUME\n' >&7; waitframe "$((old+6))"
 fi
 printf 'QUIT\n' >&7; wait "$job"; job=; exec 7>&-; if [ "$mode" = load ]; then grep -q 'Loading Save Save01.lsd' "$s/launch.log"; fi
 echo "PASS actual ARM wrapper $g $mode"
}
a="$D/save-A/RPG_RT.ldb"; b="$D/save-B.zip"; sa="$D/save-A/Save01.lsd"; sb="$D/save-B.zip.save/Save01.lsd"; hA0=$(sha256sum "$a"); hB0=$(sha256sum "$b")
run_case A new "$a" "$D/save-A" "$sa"; hA=$(sha256sum "$sa"); run_case B new "$b" "$b.save" "$sb"; test "$(sha256sum "$sa")" = "$hA"; hB=$(sha256sum "$sb"); test "${hA%% *}" != "${hB%% *}"
"$Q" -cpu cortex-a72 -L "$R" -E LD_LIBRARY_PATH="$R/usr/lib:$R/lib" "$D/fixture" inspect "$sa" | grep -Fx '한글가'
"$Q" -cpu cortex-a72 -L "$R" -E LD_LIBRARY_PATH="$R/usr/lib:$R/lib" "$D/fixture" inspect "$sb" | grep -Fx '한글나'
run_case B load "$b" "$b.save" "$sb"; run_case A load "$a" "$D/save-A" "$sa"; test "$(sha256sum "$sa")" = "$hA"; test "$(sha256sum "$sb")" = "$hB"; test "$(sha256sum "$a")" = "$hA0"; test "$(sha256sum "$b")" = "$hB0"
run_case A picture "$D/picture-A/RPG_RT.ldb" "$D/picture-A" ''; run_case B picture "$D/picture-B.zip" "$D/picture-B.zip.save" ''; run_case negative picture "$D/picture-negative.zip" "$D/picture-negative.zip.save" ''
python3 - "$D" <<'PY'
from collections import Counter
from PIL import Image
import pathlib,sys
p=pathlib.Path(sys.argv[1]);expected={'A':(9216,0),'B':(0,9216),'negative':(0,0)}
for g,want in expected.items():
 c=Counter(Image.open(p/(g+'-picture')/'frame-600.bmp').convert('RGB').getdata()); got=(c[(241,21,153)],c[(31,230,101)]); print(g,got); assert got==want
PY
printf '%s\n' "$hA" "$hB"; echo 'PASS OPTIONAL CP949 decode, per-game Save01 isolation/reload, and Korean-named loose+legacy ZIP asset receipt'
