#!/usr/bin/env python3
"""Validate the actual prepared registry merged by the Duo image builder."""
import importlib.util
from pathlib import Path
import subprocess
import sys
import tempfile

p = Path(sys.argv[1] if len(sys.argv) > 1 else 'build/source').resolve()
patch = Path(__file__).resolve().parents[1] / 'patches/0018-duolite-pce-cd-iso-scan.patch'
rel = Path('system/rootfs/etc/banana/systems.conf')
spec = importlib.util.spec_from_file_location('registry', p / 'tools/duolite/merge-systems.py')
registry = importlib.util.module_from_spec(spec)
spec.loader.exec_module(registry)
board = p / 'buildroot/board/duolite/systems-extra.conf'
orig = 'ext = cue ccd chd toc m3u'
new = orig + ' iso'
with tempfile.TemporaryDirectory() as path:
    tmp = Path(path)
    common = tmp / rel
    common.parent.mkdir(parents=True)
    data = (p / rel).read_bytes()
    if (new+'\n').encode() not in data:
        common.write_bytes(data)
        subprocess.run(['git','apply','--check',str(patch)],cwd=tmp,check=True)
        subprocess.run(['git','apply',str(patch)],cwd=tmp,check=True)
    else:
        common.write_bytes(data)
    output = tmp / 'merged'
    rendered = registry.registry(common, board)
    output.write_text(rendered)
    _, rows = registry.parse(output)
    assert new in rows['pcenginecd']
    assert 'run = /usr/libexec/banana/run-retroarch mednafen_pce_fast %ROM%' in rows['pcenginecd']
    assert 'iso' not in next(x for x in rows['pcengine'] if x.startswith('ext = ')).split()
    # For the exact lane only this one existing section changes; other
    # disc/standalone handlers and board-specific routes are unmodified.
    _, base = registry.parse(common)
    base['pcenginecd'] = [orig if x == new else x for x in base['pcenginecd']]
    baseline = tmp / 'baseline.conf'
    original = common.read_text()
    start = original.index('[pcenginecd]\n')
    end = original.index('\n[', start+1)
    chunk = original[start:end]
    assert chunk.count(new) == 1
    baseline.write_text(original[:start] + chunk.replace(new, orig) + original[end:])
    output.write_text(registry.registry(baseline, board))
    _, before = registry.parse(output)
    assert set(before) == set(rows)
    assert [key for key in rows if rows[key] != before[key]] == ['pcenginecd']
    assert [x for x in rows['pcenginecd'] if x not in before['pcenginecd']] == [new]
print('Duo PCE-CD registry launch unchanged; only ISO extension added.')
