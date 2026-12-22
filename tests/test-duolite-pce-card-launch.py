#!/usr/bin/env python3
"""Duo launch → actual helper → real AArch64 core; synthetic fixtures only."""
import hashlib
import json
import os
import pathlib
import re
import subprocess as p
import sys
import tempfile

repo=pathlib.Path(__file__).resolve().parents[1]
prepared=pathlib.Path(sys.argv[1]).resolve()
a73=sys.argv[2:]
assert a73
rel=pathlib.Path('system/rootfs/usr/libexec/banana')
base=prepared/rel
over=repo/'overlay'/rel
resolve=re.compile(r"(?<![A-Za-z0-9_])/(data|etc|run|usr|sys|proc)(?=/|\b)")
with tempfile.TemporaryDirectory(prefix='duo-pce-card-smoke-') as temp:
    t=pathlib.Path(temp)
    def put(name, content, executable=False):
        dest=t/name
        dest.parent.mkdir(parents=True,exist_ok=True)
        dest.write_bytes(content if isinstance(content,(bytes,bytearray)) else content.encode())
        if executable: dest.chmod(0o755)
        return dest
    for filename in ('run-retroarch','run-retroarch-duolite','retroarch-controls-duolite','emulator-defaults','retroarch-duolite'):
        source=(over if (over/filename).exists() else base)/filename
        put(rel.relative_to('system/rootfs')/filename,resolve.sub(lambda m:temp+m[0],source.read_text()),True)
    helper=put(rel/'ra-settings.py',(base/'ra-settings.py').read_text())
    # Patch the actual baseline helper exactly; root prefix is supplied by its documented test env.
    p.run(['git','apply',str(repo/'patches/0023-duolite-pce-system-card-picker.patch')],cwd=t,check=True)
    dest=put(rel.relative_to('system/rootfs')/'ra-settings.py',helper.read_text())
    py=put('usr/bin/python3','#'+ '!/bin/sh\nexec '+sys.executable+' "$@"\n',True)
    put('usr/bin/retroarch','#'+ '!/bin/sh\nexec '+str(t/'usr/libexec/banana/retroarch-duolite')+' "$@"\n',True)
    put('usr/libexec/banana/retroarch.real','#'+ '!'+sys.executable+'\n'+'''import json, os, pathlib, subprocess, sys
run=pathlib.Path(os.environ['FIXTURE'])
card=os.environ.get('BANANA_DUO_PCE_CARD','')
mode=os.environ.get('BANANA_DUO_PCE_CARD_MODE','')
result=dict(rom=sys.argv[-1],mode=mode,card=pathlib.Path(card).read_bytes()[0] if card else None)
(run/'seen.json').write_text(json.dumps(result))
if sys.argv[-1]=='--menu' or os.environ['BANANA_SYSTEM']!='pcenginecd':
    sys.exit(0)
sys.exit(subprocess.run(json.loads(os.environ['A73'])+[sys.argv[-1],
   str(run/'data/bios'),os.environ['CARD_VERSION'],os.environ['EXPECTED'],os.environ['TRACK_TYPE']]).returncode)
''',True)
    put('etc/banana/board','duolite\n')
    put('etc/banana/settings.conf','face_layout = nintendo\n')
    put('usr/share/banana/portmaster/gamecontrollerdb-duolite.txt','')
    put('usr/share/banana/duolite/retroarch.cfg',f'system_directory = "{t}/data/bios"\n')
    put('usr/lib/libretro/mednafen_pce_fast_libretro.so',b'placeholder used only for launcher file check')
    iso=bytearray(24*2048); iso[2080:2103]=b'PC Engine CD-ROM SYSTEM'
    game=put('data/roms/pcenginecd/한글 공백.ISO',iso)
    unmatched=put('data/roms/pcenginecd/plain.iso',iso)
    cue=put('data/roms/pcenginecd/한글 공백.CUE','FILE "한글 공백.ISO" BINARY\n  TRACK 01 MODE1/2048\n    INDEX 01 00:00:00\nFILE "audio.bin" BINARY\n  TRACK 02 AUDIO\n    INDEX 01 00:00:00\n')
    put('data/roms/pcenginecd/audio.bin',bytes(2352*10))
    shared=t/'data/bios/syscard3.pce'
    cards=t/'data/bios/pcenginecd'
    game_card=put('data/bios/pcenginecd/한글 공백.PCE',bytes([11])+bytes(8191))
    folder_card=put('data/bios/pcenginecd/SysCard3.PCE',bytes([22])+bytes(8191))
    alternate=put('data/bios/pcenginecd/Manual.pce',bytes([44])+bytes(8191))
    alternate_native=put('data/bios/syscard2.pce',bytes([55])+bytes(8191))
    no_profile=t/'data/banana/ra-settings'
    env=dict(os.environ,FIXTURE=temp,PATH=str(t/'usr/bin')+':'+os.environ['PATH'],
             BANANA_RA_ROOT=temp,A73=json.dumps(a73),BANANA_SYSTEM='pcenginecd')
    launch=t/'usr/libexec/banana/run-retroarch'
    def boot(rom,expected,mode='',marker=None,version='System Card 3',group='pcenginecd',menu=False):
        (t/'seen.json').unlink(missing_ok=True)
        runenv=env|dict(BANANA_SYSTEM=group,EXPECTED=str(expected),CARD_VERSION=version,
                        TRACK_TYPE='mixed' if rom==cue else 'plain')
        if group!='pcenginecd' or menu: # the rescue route clears stale card hints
            runenv|=dict(BANANA_DUO_PCE_CARD=str(alternate),BANANA_DUO_PCE_CARD_MODE='preferred')
        args=[str(launch),'--menu'] if menu else [str(launch),'mednafen_pce_fast',str(rom)]
        proc=p.run(args,env=runenv,capture_output=True,text=True,timeout=20)
        assert proc.returncode==0,(proc.stdout,proc.stderr)
        assert json.loads((t/'seen.json').read_text())==dict(rom='--menu' if menu else str(rom),mode=mode,card=marker)
        assert not list((t/'run/banana').glob('ra-pce-card-*'))
    boot(game,11,'preferred',11)
    boot(cue,11,'preferred',11)
    boot(unmatched,22,'fallback',22)
    assert not no_profile.exists()
    shared.write_bytes(bytes([33])+bytes(8191))
    boot(unmatched,33)
    boot(game,11,'preferred',11)
    shared.unlink()
    boot(unmatched,55,'fallback',22,version='System Card 2')
    boot(unmatched,-1,'fallback',22,version='Games Express')
    def profile(rom,selection):
        token=hashlib.sha256(os.fsencode(rom)).hexdigest()
        put(f'data/banana/ra-settings/games/pcenginecd/mednafen_pce_fast/{token}.json',
            json.dumps(dict(version=1,system='pcenginecd',core='mednafen_pce_fast',game=str(rom),values={'pcecd.system_card':selection})))
    profile(game,'shared')
    boot(game,-1)
    shared.write_bytes(bytes([33])+bytes(8191))
    boot(game,33)
    profile(game,'card:'+hashlib.sha256(b'0/Manual.pce').hexdigest())
    boot(game,44,'preferred',44)
    boot(cue,11,'preferred',11)
    boot(game,0,group='pcengine')
    boot(game,0,menu=True)
    assert game_card.read_bytes()[0]==11 and folder_card.read_bytes()[0]==22
    assert alternate.read_bytes()[0]==44 and alternate_native.read_bytes()[0]==55
    assert shared.read_bytes()[0]==33
print('Duo PCE-CD System Card: 13 real wrapper launches and AArch64 fixture paths passed.')
