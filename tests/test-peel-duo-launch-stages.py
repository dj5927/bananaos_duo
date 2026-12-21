#!/usr/bin/env python3
"""Run the real launcher shell with isolated paths and a synthetic timeout fixture."""
import os
import subprocess
import tempfile
from pathlib import Path

base = Path(__file__).resolve().parents[1]
launcher = (base / 'overlay/buildroot/package/peel-duo-display-test/files/run-peel-duo-display').read_text()
def run(probe_rc, top, bottom, front_rc, want_rc, want_log, *, scratch_ok=True):
    with tempfile.TemporaryDirectory(prefix='duo-launch-stage-') as tmp:
        root = Path(tmp)
        (root / 'board').write_text('duolite\n')
        # No route to real /dev/dri, /data, /run, or a core. Only fixed synthetic inputs.
        s = launcher
        for old, new in [('/etc/banana/board', 'board'), ('/usr/libexec/banana', 'helpers'),
                         ('/data/banana/peel-display-test', 'logs'),
                         ('/run/peel-duo-display.', 'scratch.' if scratch_ok else 'missing/scratch.'), ('/dev/dri/card0', 'card')]:
            assert old in s
            s = s.replace(old, str(root / new))
        assert '/data/' not in s and '/dev/dri/' not in s
        (root / 'launch').write_text(s)
        t = root / 'timeout'
        t.write_text("""#!/bin/sh
case "$1" in
  12) printf '%s\\n' "DSI-1: scanout row order=$TOP" "DP-1: scanout row order=$BOTTOM"; exit "$PROBE";;
  -k) test "$6" = "/usr/share/banana/apps/Peel 3DS Display Test.peelqa" || exit 99; exit "$FRONT";;
  *) exit 99;;
esac
""")
        t.chmod(0o755)
        env = dict(os.environ, TOP=top, BOTTOM=bottom, FRONT=str(front_rc), PROBE=str(probe_rc),
                   PATH=str(root)+os.pathsep+os.environ['PATH'])
        r = subprocess.run(['sh', root / 'launch'], env=env, check=False)
        assert r.returncode == want_rc, (r.returncode, want_rc)
        log, = (root / 'logs').glob('run.*/result.log')
        contents = log.read_text()
        assert all(mark in contents for mark in want_log), contents
        if want_rc in (3, 4) or not scratch_ok:
            assert 'stage=display-frontend start' not in contents
        assert not list(root.glob('scratch.*'))

ok, rev = 'logical-top-first', 'logical-bottom-first'
for code in (1, 124, 127, 139):
    run(code, ok, rev, 0, 3, [f'stage=display-probe exit={code}'])
for top, bottom, panel in [('bad', rev, 'DSI-1'), (ok, '', 'DP-1')]:
    run(0, top, bottom, 0, 4, [f'stage=row-order invalid={panel}'])
for code in (0, 42, 124):
    run(0, rev, ok, code, code, ['panel row order 10', 'stage=display-frontend start', f'frontend exit={code}'])
run(0, ok, rev, 0, 1, ['stage=scratch start', 'stage=scratch exit=1'], scratch_ok=False)
print('PASS: 10 isolated launch paths (probe, row-order, frontend, cleanup)')

