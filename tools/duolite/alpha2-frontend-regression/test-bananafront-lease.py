#!/usr/bin/env python3
"""Real prepared shell route, fixture fd/FIFO and stub libretro programs."""
import os, re, subprocess, sys
from pathlib import Path
from tempfile import TemporaryDirectory

src=Path(sys.argv[1])
mode=sys.argv[2]
assert mode in ('before','after')
with TemporaryDirectory(prefix='bf-lease-', dir=os.environ.get('TMPDIR')) as directory:
    root=Path(directory)
    def put(path,value='',executable=False):
        p=root/path
        p.parent.mkdir(parents=True,exist_ok=True)
        p.write_text(value)
        if executable: p.chmod(0o755)
        return p
    def rewrite(code):
        return re.sub(r'(?<![A-Za-z0-9_}])/(etc|run|sys|data|usr)(?=/|\b)',lambda m:directory+m.group(),code)
    run=put('usr/libexec/banana/run-retroarch',rewrite((src/'run-retroarch').read_text()),True)
    put('usr/libexec/banana/emulator-defaults',rewrite((src/'emulator-defaults').read_text()),True)
    put('etc/banana/board','duolite\n')
    put('etc/banana/settings.conf')
    settings=put('data/banana/settings.conf')
    overrides=put('data/banana/emulator-defaults.conf')
    old=put('data/retroarch/retroarch.cfg','video_monitor_index = "1"\n')
    native=put('data/home/.config/retroarch/retroarch.cfg')
    for core in ('mgba','gambatte','mupen64plus_next','fceumm','snes9x','genesis_plus_gx'):
        put(f'usr/lib/libretro/{core}_libretro.so')
    put('usr/libexec/banana/run-retroarch-duolite','#!/bin/sh\necho RA "$@"\n',True)
    put('usr/libexec/banana/run-bananafront',
        '#!/bin/sh\n[ "$BANANAFRONT_DUOLITE_PORTRAIT" = 1 ] || exit 80\n'
        'printf "BF:%s\\n" "$2"; exit "${GAME_RC:-0}"\n',True)
    put('usr/bin/bananafront','#!/bin/sh\n[ "$1" = --duo-display-probe ] || exit 81\n'
        '[ "$BANANAFRONT_DUOLITE_PORTRAIT" = 1 ] || exit 82\n'
        'printf "probe\\n" >> "$WITNESS"\nexit "${PROBE_RC:-0}"\n',True)
    witness=root/'probe'
    fifo=root/'run/banana/retroarch.cmd'; fifo.parent.mkdir(parents=True); os.mkfifo(fifo)
    fd=os.open(fifo,os.O_RDWR|os.O_NONBLOCK) # fd placeholder only; native mock validates exact lease objects separately
    rom='synthetic fixture with spaces.gba'
    env=os.environ | {'BANANA_TOP':'DSI-1','BANANA_TOP_ROTATION':'270','WITNESS':str(witness),
          'BANANA_DRM_LEASE_FD':str(fd),'BANANA_RA_CMD':str(fifo),'BANANA_SYSTEM':'gba'}
    count=0
    def check(face, output, calls=0, status=0, log='', core='mgba', **options):
        global count
        witness.unlink(missing_ok=True)
        settings.write_text(f'ra_frontend = {face}\n')
        before=[p.read_bytes() for p in (settings,overrides,old,native)]
        r=subprocess.run([run,core,rom],env=env|options,pass_fds=(fd,),capture_output=True,text=True,timeout=4)
        assert r.returncode==status and r.stdout.startswith(output) and log in r.stderr,r
        assert (witness.read_text().splitlines() if witness.exists() else [])==['probe']*calls,r
        assert before==[p.read_bytes() for p in (settings,overrides,old,native)]
        count+=1
    trial='bananafront_duo_test'
    if mode=='before':
        check(trial,'RA',log='preflight did not qualify')
        old.write_text('video_monitor_index = "2"\n')
        check(trial,'BF:',calls=1)
        check(trial,'BF:',calls=1,BANANA_DRM_LEASE_FD='')
    else:
        check(trial,'BF:',calls=1)
        check(trial,'BF:',calls=1,status=69,GAME_RC='69')
        check(trial,'RA',calls=1,log='top-drm-preflight-failed',PROBE_RC='69')
        check('bananafront','RA',log='legacy selection')
        check('retroarch','RA')
        check('auto','RA')
        check(trial,'RA',log='wrong-top-geometry',BANANA_TOP='DP-1')
        check(trial,'RA',log='wrong-top-geometry',BANANA_TOP_ROTATION='0')
        check(trial,'RA',log='missing-top-command-pipe',BANANA_RA_CMD='')
        for invalid in ('','0003','-1','1','ffffffff','99999'):
            check(trial,'RA',log='missing-top-lease',BANANA_DRM_LEASE_FD=invalid)
        check(trial,'RA',log='unsupported-bundled-core',core='mupen64plus_next',BANANA_SYSTEM='n64')
        native.write_text('cheevos_hardcore_mode_enable = "true"\n')
        check(trial,'RA',log='hardcore-needs-retroarch')
        native.write_text('')
        overrides.write_text('gba.ra_frontend = bananafront_duo_test\n')
        check('auto','BF:',calls=1)
        overrides.write_text('gba.ra_frontend = retroarch\n')
        check(trial,'RA')
        overrides.write_text('gba.video_monitor_index = 1\n')
        check(trial,'BF:',calls=1)
    os.close(fd)
    print(f'BF_DUO_ROUTE_{mode.upper()}_OK cases={count} filesystem=fixture probe=stub')
