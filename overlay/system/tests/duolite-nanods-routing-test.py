#!/usr/bin/env python3
"""Duo Nano DS launcher, storage, and settings contract; no hardware access."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import zipfile

FW = Path(__file__).resolve().parents[2]
LIB = FW/'system/rootfs/usr/libexec/banana'
SHARE = FW/'system/rootfs/usr/share/banana/nanods'
with tempfile.TemporaryDirectory(prefix='duo-nanods-routing-') as td:
    t = Path(td)
    for directory in ('launch', 'data', 'roms', 'old-dscore-save', 'old-dscore-state'):
        (t/directory).mkdir()
    launch, data = t/'launch', t/'data'
    for name in ('run-nds', 'run-nanods', 'nanods-runtime', 'nanods-gpu.py', 'nds-zip.py',
                 'nds-unpack', 'port_gpu.py', 'sa-settings-nanods.py'):
        shutil.copy2(LIB/name, launch/name)
    pad = t/'gamepad.txt'
    pad.write_text('preserved native map\n')
    board = t/'board'
    board.write_text('duolite\n')
    dscore_save, dscore_state = (t/'old-dscore-save/slot.sav', t/'old-dscore-state/slot.dss')
    dscore_save.write_bytes(b'\x01original\xfe')
    dscore_state.write_bytes(b'\x02original\xfd')
    for name in ('bananads','drastic','dscore'):
        p = launch/f'run-{name}'
        p.write_text(f'#!/bin/sh\nprintf "%s\\n" "{name}"\n')
        p.chmod(0o755)
    engine = t/'nanods'
    engine.write_text('''#!/usr/bin/env python3
import json, os, pathlib, sys
p=pathlib.Path(os.environ["TEST_ENGINE_LOG"])
with p.open("a") as out:
    out.write(json.dumps(dict(env={k:os.environ.get(k) for k in (
        "SDL_KMSDRM_FIRST","SDL_GAMECONTROLLERCONFIG","SDL_VIDEODRIVER",
        "DS_DUAL_SCREENS","BANANA_DSCORE_TOUCH_DEVICE","BANANA_NANODS_DUOLITE_ROTATION",
        "DS_GPU3D","BANANA_DSCORE_RGA","BANANA_DSCORE_VK_READY","BANANA_DSCORE_GPU_ACTIVE",
        "BANANA_NANODS_PROFILE","DS_ROTATE")}, args=sys.argv[1:]))+"\\n")
if os.environ.get("TEST_RESTART")=="1" and len(p.read_text().splitlines())==1: sys.exit(75)
sys.exit(int(os.environ.get("TEST_EXIT","0")))
''')
    engine.chmod(0o755)
    log = t/'entry.log'
    env = {**os.environ, 'BANANA_NDS_BOARD_FILE':str(board), 'BANANA_NDS_CONFIG_DIR':str(data),
           'BANANA_NANODS_BIN':str(engine), 'BANANA_NANODS_SHARE':str(SHARE),
           'BANANA_NANODS_LAUNCHERS':str(launch), 'BANANA_NDS_LAUNCHERS':str(launch),
           'BANANA_NDS_ZIP_HELPER':str(launch/'nds-zip.py'), 'BANANA_NANODS_DUO_PAD':str(pad),
           'BANANA_NANODS_SAVE_ROOT':str(t/'nanods-saves'), 'BANANA_NANODS_STATE_ROOT':str(t/'nanods-states'),
           'BANANA_DSCORE_RUN':str(t/'run-dir'), 'TEST_ENGINE_LOG':str(log),
           'BANANA_TOP':'DSI-1', 'BANANA_TOP_ROTATION':'270', 'BANANA_TOUCH':'4c80000.i2c',
           'BANANA_DSCORE_RGA':'1', 'BANANA_DSCORE_VK_READY':'/wrong', 'DS_ROTATE':'180',
           'PYTHONDONTWRITEBYTECODE':'1'}
    game = t/'roms/한글.nds'
    game_data = bytearray(512)
    game_data[12:16] = b'ABCD'
    game.write_bytes(game_data)
    dsi = game.with_name('dsi.nds')
    game_data[18] = 3
    dsi.write_bytes(game_data)
    dsiware = game.with_name('sample.dsi')
    dsiware.write_bytes(b'fake DSiWare')
    normal_zip, dsi_zip = game.with_suffix('.zip'), dsi.with_suffix('.zip')
    for arc, entry in ((normal_zip,game), (dsi_zip,dsi)):
        with zipfile.ZipFile(arc, 'w') as zf: zf.write(entry, f'nested/{entry.name}')
    settings, per_game = data/'settings.conf', data/'nds-per-game.conf'
    def choose(global_choice, own=None):
        settings.write_text(f'nds_emulator = {global_choice}\n')
        per_game.write_text(f'{game.name} = {own}\n' if own else '')
    def start(rom=game, **e):
        return subprocess.run([launch/'run-nds',rom], env={**env, **e}, check=False,
                              encoding='utf-8', capture_output=True, timeout=15)
    def fresh_log():
        frames = [json.loads(l) for l in log.read_text().splitlines()]
        log.unlink()
        return frames
    choose('dscorelatest')
    assert start().stdout == 'bananads\n' and not log.exists()
    choose('superdrastic')
    assert start().stdout == 'bananads\n' and not log.exists()
    choose('nanods', 'dscorelatest')
    for rom in (dsi,dsiware,dsi_zip):
        got = start(rom)
        assert got.returncode == 0 and got.stdout == 'bananads\n' and not log.exists(), got
    assert start(TEST_RESTART='1').returncode == 0
    entries = fresh_log()
    assert len(entries) == 2 and entries[0] == entries[1]
    fields = entries[0]['env']
    assert fields == {
        'SDL_KMSDRM_FIRST':'DSI-1', 'SDL_GAMECONTROLLERCONFIG':'preserved native map',
        'SDL_VIDEODRIVER':'kmsdrm', 'DS_DUAL_SCREENS':'upper=0,lower=1', 'BANANA_DSCORE_TOUCH_DEVICE':'/dev/null',
        'BANANA_NANODS_DUOLITE_ROTATION':'270', 'DS_GPU3D':'0', 'BANANA_DSCORE_RGA':None,
        'BANANA_DSCORE_VK_READY':None, 'BANANA_DSCORE_GPU_ACTIVE':'adreno',
        'BANANA_NANODS_PROFILE':str(data/'emulators/nanods/config/dsperate/games'/
                                  (hashlib.sha256(os.fsencode(game)).hexdigest()+'.ini')), 'DS_ROTATE':None}
    args = entries[0]['args']
    assert args[0] == str(game) and args[args.index('--sink')+1] == 'surface'
    assert all(flag in args for flag in ('--dual-window','--fullscreen','--no-gpu-present'))
    key = hashlib.sha256(os.fsencode(game)).hexdigest()
    assert args[args.index('--save')+1] == str(t/'nanods-saves'/key/'game.sav')
    assert args[args.index('--states-dir')+1] == str(t/'nanods-states'/key)
    assert start(normal_zip).returncode == 0
    zip_args = fresh_log()[0]['args']
    assert Path(zip_args[0]).parent == data/'emulators/nanods/cache/unpacked'
    assert Path(zip_args[0]).read_bytes() == game.read_bytes()
    assert zip_args[zip_args.index('--save')+1] != args[args.index('--save')+1]
    assert start(TEST_EXIT='76').returncode == 76 and len(fresh_log()) == 1
    assert start(BANANA_NANODS_BIN='/nonexistent').stdout == 'bananads\n' and not log.exists()
    assert settings.read_text() == 'nds_emulator = nanods\n'
    assert per_game.read_text() == f'{game.name} = dscorelatest\n'
    assert dscore_save.read_bytes() == b'\x01original\xfe' and dscore_state.read_bytes() == b'\x02original\xfd'
    for profile in ([], ['--game',str(game)]):
        settings_output = subprocess.check_output([launch/'sa-settings-nanods.py','view','--data',data,*profile], env=env)
        options = {r['key'] for r in json.loads(settings_output)['options']}
        assert {'video.fps_overlay','emu.ff_speed','audio.ff_pitch_lock'} <= options
        assert not {'video.gpu3d','video.rga_scaling','video.render_scale','video.adaptive','video.aa',
                    'video.screen_composition'} & options
print('Duo NanoDS: launcher, dual panels with safe software policy, launch retry, DSi fallback, Unicode archive, retired choices/saves, and settings PASS')
