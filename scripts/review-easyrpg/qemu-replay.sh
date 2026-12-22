#!/usr/bin/env bash
set -euo pipefail
qa="$(realpath "$1")"; R="$qa/arm/target"
P="$R/usr/lib/banana/duolite-easyrpg/easyrpg/easyrpg-player"
SDL="$R/usr/lib/banana/duolite-easyrpg/common/lib"
Q="$(command -v qemu-aarch64)"; T="$qa/evidence"; S="$PWD/build/source/system/rootfs/usr/libexec/banana"
# Compiler selected by CMake in the container; use its relocated wrapper on host.
IFS= read -r cc_name < "$qa/evidence/target-cc-name"
case "$cc_name" in ""|*[!a-zA-Z0-9_.+-]*) exit 84 ;; esac
tgt="$qa/arm/host/bin/$cc_name"
test -x "$tgt"
case "$("$tgt" -dumpmachine)" in aarch64*-linux*) ;; *) exit 84 ;; esac
test "$(sha256sum "$P" | cut -d' ' -f1)" = "$(python3 -c 'import sys,json;print(json.load(open(sys.argv[1]))["paths"]["usr/lib/banana/duolite-easyrpg/easyrpg/easyrpg-player"])' "$qa/inventory.json")"
game=4bbedb73492c80b79d8290e0b06ea86875b0bdc8
curl --proto '=https' --proto-redir '=https' -fsSL --retry 3 --max-time 300 --max-filesize 60000000 \
  "https://codeload.github.com/EasyRPG/TestGame/tar.gz/$game" -o "$T/games.tar.gz"
printf '871a60d2370f529e3df8ea47b7c5bba45fb5b13b3216a27a9505a00f5741478c  %s\n' "$T/games.tar.gz" | sha256sum -c
mkdir "$T/testgame"
python3 - "$T" <<'PY_GAME'
import pathlib, sys, tarfile
d=pathlib.Path(sys.argv[1])
with tarfile.open(d/'games.tar.gz','r:gz') as f:
    for m in f:
        p=pathlib.PurePosixPath(m.name)
        if len(p.parts)<2 or p.parts[1] not in ('TestGame-2000','TestGame-2003'): continue
        assert not p.is_absolute() and '..' not in p.parts and (m.isdir() or m.isreg())
        m.name='/'.join(p.parts[1:])
        f.extract(m,d/'testgame',filter='data')
PY_GAME
"$tgt" -fPIC -shared -O2 scripts/review-easyrpg/present-probe.c -o "$T/present-probe.so" -ldl
: > "$qa/replay.log"
libs="$SDL:$R/usr/lib:$R/lib"
trace=$(env -i PATH="$PATH" "$Q" -cpu cortex-a72 -L "$R" -E LD_LIBRARY_PATH="$libs" -E LD_TRACE_LOADED_OBJECTS=1 "$P"); printf '%s\n' "$trace" | awk -v r="$R/" -v s="$SDL/libSDL2-2.0.so.0" '$2=="=>" && index($3,r)!=1 {bad=1} $3==s {priv=1} END{exit bad||!priv}'; printf '%s\n' "$trace" > "$qa/evidence/loader.log"
for spec in 2000:0 2000:1 2003:1; do
  edition=${spec%:*}; enable=${spec#*:}; d=$(mktemp -d "$qa/evidence/game.XXXXXX"); mkdir "$d/home" "$d/save"; mkfifo "$d/cmd"; exec 7<>"$d/cmd"
  env HOME="$d/home" SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy BANANA_SYSTEM=easyrpg BANANA_SA_DUO_MENU="$enable" BANANA_SA_CMD="$d/cmd" EASYRPG_TEST_PRESENTS="$d/presents" timeout 45 "$Q" -cpu cortex-a72 -L "$R" -E LD_LIBRARY_PATH="$libs" -E LD_PRELOAD="$T/present-probe.so" "$P" --new-game --window --no-rtp --seed 379 --project-path "$T/testgame/TestGame-$edition" --save-path "$d/save" --config-path "$d/home" --log-file "$d/game.log" --no-log-color >"$d/output.log" 2>&1 & pid=$!
  count(){ if [ -s "$d/presents" ]; then wc -l < "$d/presents"; else echo 0; fi; }
  frames(){ for _ in $(seq 1 80); do kill -0 "$pid" 2>/dev/null || { cat "$d/output.log"; return 1; }; [ "$(count)" -lt "$1" ] || return 0; sleep .15; done; cat "$d/output.log"; return 1; }
  frames 12
  if [ "$enable" -eq 0 ]; then
    live=$(count); printf 'PAUSE\nPAUSE\n' >&7; frames "$((live+8))"; printf 'RESUME\n' >&7
    printf 'MENU_TOGGLE\n' >&7; sleep .6; held=$(count); sleep .7; test "$(count)" -eq "$held"; printf 'MENU_TOGGLE\n' >&7; frames "$((held+6))"
    echo "PASS trial off: PAUSE ignored; legacy MENU_TOGGLE still pauses/resumes $edition."
  else
    printf 'PAUSE\n' >&7; sleep .6; held=$(count); printf 'PAUSE\nPAUSE\n' >&7; sleep .85; test "$(count)" -eq "$held"; kill -0 "$pid"
    printf 'RESUME\n' >&7; frames "$((held+8))"; live=$(count); printf 'RESUME\nRESUME\n' >&7; frames "$((live+12))"; echo "PASS $edition: duplicate PAUSE kept all frames frozen; duplicate RESUME did not re-pause ($held frozen, $(count) active)."
  fi
  printf 'QUIT\n' >&7; wait "$pid"; exec 7>&-
  if [[ "$enable" == 0 ]]; then line="PASS $edition disabled legacy and quit"; else line="PASS $edition armed pause/resume and quit"; fi
  echo "$line" >> "$qa/replay.log"
done

d=$(mktemp -d "$qa/evidence/wrapper.XXXXXX")
job=; cleanup(){ if [ -n "$job" ] && kill -0 "$job" 2>/dev/null; then kill "$job" || :; wait "$job" || :; fi; }; trap cleanup EXIT; trap 'exit 130' INT; trap 'exit 143' TERM
mkdir -p "$d/runtime/easyrpg" "$d/runtime/common/lib" "$d/save" "$d/data"; ln -s "$SDL/libSDL2-2.0.so.0" "$d/runtime/common/lib/libSDL2-2.0.so.0"; echo duolite > "$d/board"; echo duolite-easyrpg-kms-pilot-v1 > "$d/pilot"; mkfifo "$d/cmd"; exec 7<>"$d/cmd"; exec 8<"$d/board"  # mocked open inherited FD, not claimed DRM lease
python3 - "$S/run-rpg-duolite" "$d" "$S/run-rpg" <<'PY'
import pathlib,sys
src,d,original=map(pathlib.Path,sys.argv[1:]); s=src.read_text(); paths={'/usr/lib/banana/duolite-easyrpg':d/'runtime','/etc/banana/board':d/'board','/usr/share/banana/duolite/easyrpg-kms-pilot':d/'pilot','/usr/libexec/banana/run-rpg-duolite':d/'run-rpg-duolite','/usr/libexec/banana/run-rpg':original}
for old in sorted(paths,key=len,reverse=True):
 s=s.replace(old,str(paths[old]))
(d/'run-rpg-duolite').write_text(s); (d/'run-rpg-duolite').chmod(0o755)
PY
cat > "$d/runtime/easyrpg/easyrpg-player" <<WRAP
#!/bin/sh
[ "\$SDL_VIDEODRIVER" = kmsdrm ] && [ "\$BANANA_TOP" = DSI-1 ] && [ "\$BANANA_SA_CMD" = "$d/cmd" ] && [ "\$BANANA_SA_LAUNCHER" = "$d/run-rpg-duolite" ] || { echo 'bad production handoff' >&2; exit 91; }
printf 'QEMU adapter: verified real wrapper routes, trial=%s restart=%s\n' "\$BANANA_SA_DUO_MENU" "\${BANANA_SA_RESTARTING:-0}"
unset LD_LIBRARY_PATH
# Only the lab adapter substitutes the dummy backend; the real wrapper remains KMS-only.
export SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
exec "$Q" -cpu cortex-a72 -L "$R" -E LD_LIBRARY_PATH="$SDL:$R/usr/lib" -E LD_PRELOAD="$T/present-probe.so" "$P" "\$@" --new-game --window --no-rtp --save-path "$d/save" --log-file "$d/game.log"
WRAP
chmod +x "$d/runtime/easyrpg/easyrpg-player"
BANANA_DRM_LEASE_FD=8 BANANA_RA_CMD="$d/cmd" BANANA_RPG_DATA="$d/data" BANANA_RPG_LOG=0 BANANA_SA_DUO_MENU=1 EASYRPG_TEST_PRESENTS="$d/presents" timeout 65 "$d/run-rpg-duolite" easyrpg "$T/testgame/TestGame-2000/RPG_RT.ldb" >"$d/launcher.log" 2>&1 & job=$!
count(){ if [ -s "$d/presents" ]; then wc -l < "$d/presents"; else echo 0; fi; }; fail(){ cat "$d/launcher.log"; [ ! -f "$d/game.log" ] || tail -30 "$d/game.log"; return 1; }
frames(){ for _ in $(seq 1 90); do kill -0 "$job" 2>/dev/null || { fail; return 1; }; [ "$(count)" -lt "$1" ] || return 0; sleep .2; done; fail; }
frames 12
printf 'PAUSE\nPAUSE\n' >&7; sleep .65; paused=$(count); sleep .65; test "$(count)" -eq "$paused"
printf 'RESUME\nRESUME\n' >&7; frames "$((paused+12))"; echo 'PASS relocated real Duo wrapper, real run-rpg, original parent FIFO, genuine ARM typed pause/resume callback.'
printf 'RESET\n' >&7
for _ in $(seq 1 90); do kill -0 "$job" 2>/dev/null || break; if grep -q 'QEMU adapter: verified real wrapper routes, trial=1 restart=1' "$d/launcher.log"; then break; fi; sleep .15; done
grep -q 'QEMU adapter: verified real wrapper routes, trial=1 restart=1' "$d/launcher.log" || fail
seen=$(count); frames "$((seen+12))"; echo 'PASS typed RESET re-executed relocated real Duo wrapper and rendered official game again.'
printf 'QUIT\n' >&7; wait "$job"; job=; echo "PASS exact wrapper reset and quit" >> "$qa/replay.log"
