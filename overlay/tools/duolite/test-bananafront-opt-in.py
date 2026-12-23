#!/usr/bin/env python3
"""Exact prepared shell route with no real card, DRM or games."""
import os
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

source=Path(__file__).resolve().parents[2]/'system/rootfs/usr/libexec/banana'
with TemporaryDirectory(prefix='duo-bf-policy-') as d:
    root=Path(d)
    def put(rel,value='',executable=False):
        p=root/rel
        p.parent.mkdir(parents=True,exist_ok=True)
        p.write_text(value)
        if executable: p.chmod(0o755)
        return p
    def rewrite(code):
        return re.sub(r'(?<![A-Za-z0-9_}])/(etc|run|sys|data|usr)(?=/|\b)',lambda m:d+m.group(),code)
    run=put('usr/libexec/banana/run-retroarch',rewrite((source/'run-retroarch').read_text()),True)
    put('usr/libexec/banana/emulator-defaults',rewrite((source/'emulator-defaults').read_text()),True)
    put('etc/banana/board','duolite\n')
    put('etc/banana/settings.conf','')
    cfg=put('data/banana/settings.conf','')
    card=put('data/banana/emulator-defaults.conf','')
    put('data/retroarch/retroarch.cfg','')
    put('usr/lib/libretro/mgba_libretro.so')
    put('usr/lib/libretro/mupen64plus_next_libretro.so')
    put('usr/lib/libretro/parallel_n64_libretro.so')
    put('usr/lib/libretro/dosbox_pure_libretro.so')
    put('data/retroarch/cores/unverified_libretro.so')
    put('usr/libexec/banana/run-retroarch-duolite','#!/bin/sh\necho RETROARCH "$@"\n',True)
    put('usr/libexec/banana/run-bananafront','#!/bin/sh\nprintf "BF:%s\\n" "$2"; exit "${GAME_RC:-0}"\n',True)
    put('usr/bin/bananafront','#!/bin/sh\n[ "$1" = --duo-display-probe ] || exit 5\n'
                            'printf "%s\\n" "$BANANAFRONT_DUOLITE_PORTRAIT" >> "$WITNESS"\nexit "${PROBE_RC:-0}"\n',True)
    witness=root/'probe.called'
    env=os.environ|{'BANANA_TOP':'DSI-1','BANANA_TOP_ROTATION':'270','WITNESS':str(witness)}
    rom='Fixture game with spaces.gba'
    count=0
    def check(front='auto',output='RETROARCH',calls=0,status=0,core='mgba',system='gba',**over):
        global count
        cfg.write_text(f'ra_frontend = {front}\n')
        witness.unlink(missing_ok=True)
        before=[p.read_bytes() for p in (cfg,card)]
        r=subprocess.run([run,core,rom],env=env|{'BANANA_SYSTEM':system}|over,
                         capture_output=True,text=True,timeout=4)
        assert r.stdout.startswith(output) and r.returncode==status,(r.stdout,r.stderr,r.returncode)
        assert (witness.read_text().splitlines() if witness.exists() else [])==['1']*calls
        assert before==[p.read_bytes() for p in (cfg,card)]
        count+=1
    check()
    # Existing explicit BananaFront selections on Duo Lite use the same narrow, preflighted route.
    check('bananafront',output=f'BF:{rom}',calls=1)
    check('retroarch')
    check('bananafront_duo_test',output=f'BF:{rom}',calls=1)
    check('bananafront_duo_test',output=f'BF:{rom}',calls=1,status=69,GAME_RC='69')
    check('bananafront_duo_test',calls=1,PROBE_RC='69')
    check('bananafront_duo_test',core='mupen64plus_next',system='n64')
    check('bananafront_duo_test',core='parallel_n64',system='n64')
    check('bananafront_duo_test',core='dosbox_pure',system='dos')
    check('bananafront_duo_test',BANANA_TOP_ROTATION='0')
    check('bananafront_duo_test',BANANA_GAME_CORE='unverified')
    put('data/retroarch/retroarch.cfg','video_monitor_index = "1"\n')
    check('bananafront_duo_test')
    put('data/retroarch/retroarch.cfg','cheevos_hardcore_mode_enable = "true"\n')
    check('bananafront_duo_test',output=f'BF:{rom}',calls=1)
    check('auto')
    put('data/retroarch/retroarch.cfg','')
    card.write_text('gba.ra_frontend = bananafront_duo_test\n')
    check('auto',output=f'BF:{rom}',calls=1)
    card.write_text('gba.ra_frontend = retroarch\n')
    check('bananafront_duo_test')
    print(f'PASS {count} Duo frontend choices, per-system inheritance, preflight/fallback and no replay')
