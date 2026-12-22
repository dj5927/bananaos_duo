#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."
pilot=ed73856baf109d320370a62574f3c6bba4d87716
base=2cabe0cdd7d4c7372960a8542e97284b9feccabb
test "${EASYRPG_PACKAGE_QA:-}" = "$pilot"
git merge-base --is-ancestor "$pilot" HEAD
test "$(git rev-parse "$pilot^{tree}")" = db8058439369ab497f457cd3ea8c14394c7d1502
test "$(git show -s --format=%P "$pilot")" = "$base"
git diff --quiet HEAD
while IFS= read -r path; do
  case "$path" in .github/workflows/easyrpg-package-qa.yml|scripts/review-easyrpg/*) ;; *) exit 79;; esac
done < <(git diff --name-only "$pilot" HEAD)
git diff --quiet "$base" "$pilot" -- VERSION sources.json .gitmodules .github overlay/buildroot/configs/banana_duolite_defconfig
make prepare
src="$PWD/build/source"
qa="$PWD/build/work/easyrpg-qa"
test ! -e "$qa"; test ! -e "$PWD/build/work/native"
mkdir -p "$qa/evidence" build/work/native-dl build/work/native-ccache
df -h "$qa"
test "$(df -PB1 "$qa" | awk 'NR==2{print $4}')" -ge 8500000000
python3 -B "$src/tools/duolite/test-easyrpg-pilot.py"
docker build -t banana-duolite-builder:bookworm -f "$src/tools/duolite/Dockerfile" "$src"
docker build -t banana-duolite-native-builder:bookworm -f "$src/tools/duolite/Dockerfile.native" "$src"
docker run --rm --user "$(id -u):$(id -g)" -e CCACHE_MAXSIZE=2G \
  -v "$src:/source:ro" -v "$PWD/build/work:/work" banana-duolite-native-builder:bookworm \
  sh -euc '
    export HOME=/tmp; o=/work/easyrpg-qa/arm
    mkdir "$o"
    make -C /source/.buildroot O="$o" BR2_EXTERNAL=/source/buildroot BR2_DL_DIR=/work/native-dl banana_duolite_defconfig
    cp "$o/.config" /work/easyrpg-qa/evidence/board-default.config
    grep -Fx "# BR2_PACKAGE_DUO_EASYRPG_PLAYER is not set" "$o/.config"
    sed -i "/^# BR2_PACKAGE_DUO_EASYRPG_PLAYER is not set$/d" "$o/.config"
    echo BR2_PACKAGE_DUO_EASYRPG_PLAYER=y >> "$o/.config"
    make -C "$o" olddefconfig
    grep -Fx "BR2_PACKAGE_DUO_EASYRPG_PLAYER=y" "$o/.config"
    # Qt6 architecture/GL capability helpers may be true when no Qt package is selected.
    if grep -E "^BR2_PACKAGE_(QT6[A-Z0-9]*|[A-Z0-9_]*(MKXP|DUCKSTATION)[A-Z0-9_]*)=[ym]$" "$o/.config"; then exit 81; fi
    # No all, target-finalize, filesystem image, package.py, publish or native-output reuse.
    make -C "$o" BR2_DL_DIR=/work/native-dl BR2_CCACHE_DIR=/work/native-ccache BR2_JLEVEL=4 \
        duo-easyrpg-player duo-easyrpg-player-all-legal-info
    make -s -C "$o" duo-easyrpg-player-show-info > /work/easyrpg-qa/evidence/package-info.json
  '
arm="$qa/arm"
target="$arm/target"
mkdir -p "$target/etc/banana" "$target/usr/libexec/banana"
printf 'duolite\n' > "$target/etc/banana/board" # scratch package fixture, NOT booted firmware
install -m755 "$src/system/rootfs/usr/libexec/banana/run-rpg-duolite" "$target/usr/libexec/banana/run-rpg-duolite"
python3 -B "$src/tools/duolite/stage-easyrpg.py" --target "$target" --config "$arm/.config"
python3 -B scripts/review-easyrpg/verify-package.py "$qa" "$pilot"
bash scripts/review-easyrpg/qemu-replay.sh "$qa"
python3 - "$qa" <<'PY'
import json, pathlib, sys
d=pathlib.Path(sys.argv[1]); p=d/'inventory.json'; r=json.loads(p.read_text())
e=(d/'replay.log').read_text().splitlines()
assert e==['PASS 2000 disabled legacy and quit','PASS 2000 armed pause/resume and quit','PASS 2003 armed pause/resume and quit','PASS exact wrapper reset and quit']
r['qemu']=e; r['actualHardware']=False; r['factoryImageBuilt']=False; r['publication']=False
(d/'receipt.json').write_text(json.dumps(r,sort_keys=True,indent=2)+'\n')
PY
