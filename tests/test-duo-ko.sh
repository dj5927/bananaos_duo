#!/usr/bin/env bash
set -euo pipefail
root=$(cd "$(dirname "$0")/.." && pwd)
src=$(realpath "${1:?exact prepared BananaLinux ui directory}")
out=$(realpath -m "${2:?scratch output directory}")
mkdir -p "$out"
export TMPDIR="$out"
ko="$root/overlay/ui/assets/lang"
font="$src/assets/rnds/fonts/fusion-pixel-12px-proportional-zh_hans.ttf"
g++ -std=c++17 -O2 -Wall -Wextra -pthread -I"$src/src" "$root/tests/duo-ko-test.cpp" "$src/src/lang.cpp" -o "$out/duo-ko-test"
"$out/duo-ko-test" "$ko"
python3 - "$ko/ko.tsv" "$font" <<'PYTHON'
from pathlib import Path
from collections import Counter
import subprocess,sys
ts=Path(sys.argv[1]).read_text(encoding='utf-8')
assert '\ufffd' not in ts and not ts.startswith('\ufeff')
rows=[l.split('\t') for l in ts.splitlines() if l and not l.startswith('#')]
assert all(len(r)==4 and r[0] and r[2] and r[3] for r in rows)
dups=[k for k,n in Counter(tuple(r[:3]) for r in rows).items() if n>1]
assert not dups, dups[:20]
charset=subprocess.check_output(['fc-query','--format','%{charset}',sys.argv[2]],text=True)
ranges=[tuple(int(x,16) for x in segment.split('-')) for segment in charset.split()]
chars={ord(c) for r in rows for c in r[3] if '\uac00'<=c<='\ud7a3'}
missing={chr(c) for c in chars if not any(seg[0]<=c<=seg[-1] for seg in ranges)}
assert not missing, sorted(missing)
print(f'{len(rows)} TSV rows, {len(chars)} used Hangul syllables covered by stock font')
PYTHON
