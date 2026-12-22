#!/usr/bin/env python3
"""Host-only entrypoint tests. Fake files/processes; never touch a real device."""
import os, re, subprocess as sp, sys, tempfile
from pathlib import Path

repo = Path(__file__).resolve().parents[2]
src = repo/'system/rootfs/usr/libexec/banana'
runner = src/'run-retroarch-duolite'
assert runner.stat().st_mode & 0o111, f'{runner} must be installed executable'
root_re = re.compile(r'(?<![A-Za-z0-9_}])/(data|etc|run|usr|sys|proc)(?=/|\b)')
with tempfile.TemporaryDirectory(prefix='duo-runtime-mocked-') as ring:
    root = Path(ring)
    mockbin = root/'mockbin'
    mockbin.mkdir()
    env = dict(os.environ, PATH=f'{mockbin}:'+os.environ['PATH'], FIXTURE=ring)
    def put(path, body='', script=False):
        p = root / path.lstrip('/')
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(body)
        if script:
            p.chmod(0o755)
        return p
    def execute(*args, **extra):
        return sp.run(args, env=env|extra, check=True, capture_output=True, text=True, timeout=5)
    def relocate(src_text):
        return root_re.sub(lambda m: f'{ring}{m.group()}', src_text)
    for name in ['run-ra-menu', 'run-retroarch', 'run-retroarch-duolite','retroarch-controls-duolite',
                 'emulator-defaults', 'one-panel', 'run-store', 'run-port', 'port_gpu.py', 'port-supervisor.py']:
        content = relocate((src/name).read_text())
        if name == 'port_gpu.py':
            # Permit the real supervisor to enumerate/clean only its own spawned child.
            content = content.replace(f"Path('{ring}/proc')", "Path('/proc')")
        put(f'usr/libexec/banana/{name}', content, True)

    put('etc/banana/board', 'duolite\n')
    put('etc/banana/settings.conf', '')
    config = put('data/retroarch/retroarch.cfg', 'video_driver = "test-user"\n')
    put('data/banana/settings.conf', 'language = ko  \n')
    tests = 0
    recorder = '''#!/bin/sh
printf '%s\\n' "$@" > "$FIXTURE/argv"
cat "$BANANA_RA_APPEND_CONFIG" > "$FIXTURE/append-captured"
exit "${FIXTURE_EXIT:-0}"
'''
    put('mockbin/retroarch', recorder, True)
    run_menu = root/'usr/libexec/banana/run-ra-menu'
    run_core = root/'usr/libexec/banana/run-retroarch'
    rom = str(put('data/roms/psx/game with spaces.chd'))
    put('usr/lib/libretro/pcsx_rearmed_libretro.so')
    put('usr/lib/libretro/mupen64plus_next_libretro.so')
    put('usr/lib/libretro/fbneo_libretro.so')
    put('run/banana/ra-buttons', 'old game command\n')
    resume = put('run/banana/resume-once', rom+'\n')
    output = root/'argv'
    append = root/'append-captured'
    execute(run_menu, BANANA_SYSTEM='psx', BANANA_ROM=rom,
            BANANA_DRM_LEASE_FD='99', BANANA_RA_CMD='/invalid-fixture-fifo',
            BANANA_RA_APPEND_CONFIG='/old-user-session-path')
    assert output.read_text().splitlines()[-1:] == ['--menu'], output.read_text()
    assert append.read_text() == ('stdin_cmd_enable = "true"\n'
                                'config_save_on_exit = "true"\n')
    assert resume.is_file(), 'The separate menu must not consume an existing resume file'
    assert not (root/'run/banana/ra-buttons').exists()
    tests += 1
    execute(run_core, 'pcsx_rearmed', rom, BANANA_SYSTEM='psx', BANANA_ROM=rom)
    assert output.read_text().splitlines()[-3:] == ['-L', ring+'/usr/lib/libretro/pcsx_rearmed_libretro.so', rom]
    assert 'config_save_on_exit' not in append.read_text()
    board_profile = (repo/'buildroot/board/duolite/retroarch.cfg').read_text()
    assert not re.search(r'^\s*menu_driver\s*=', board_profile, re.M)
    assert 'config_save_on_exit = "false"' in board_profile
    assert 'savestate_auto_load = "true"' in append.read_text() and not resume.exists()
    assert not (root/'run/banana/retroarch.cmd').exists()
    assert not (root/'run/banana/retroarch-native.cfg').exists()
    assert config.read_text() == 'video_driver = "test-user"\n'
    tests += 1
    put('usr/libexec/banana/run-n64-bananafront', '#!/bin/sh\necho unexpected; exit 91\n', True)
    execute(run_core, 'mupen64plus_next', rom, BANANA_SYSTEM='n64')
    assert output.read_text().splitlines()[-2].endswith('/mupen64plus_next_libretro.so')
    tests += 1
    put('usr/bin/bananafront', '#!/bin/sh\necho unexpected; exit 92\n', True)
    put('usr/libexec/banana/run-bananafront', '#!/bin/sh\necho unexpected; exit 93\n', True)
    execute(run_core, 'fbneo', rom, BANANA_SYSTEM='fbneo')
    assert output.read_text().splitlines()[-2].endswith('/fbneo_libretro.so')
    tests += 1
    (root/'usr/bin/python3').symlink_to(sys.executable)
    config_card = root/'data/banana/settings.conf'
    config_card.write_text('language = ko  \n')
    shared_bios = put('usr/share/libretro/bluemsx/Machines/MSX/keep.rom','original-image')
    own_bios = put('data/bios/Machines/MSX/keep.rom','existing-user')
    put('usr/share/libretro/bluemsx/Machines/MSX/new.rom','new-image')
    allowed = {'dos','pc98','pcengine','pcenginecd','wonderswan','wonderswancolor','msx','ngp','ngpc'}
    default_cfg = repo/'system/rootfs/etc/banana/systems.conf'
    actual_routes = {}
    system = ''
    for line in default_cfg.read_text().splitlines():
        if line.startswith('['):
            system = line.strip('[]')
        elif system in allowed and line.startswith('run = '):
            launcher, core, content = line.removeprefix('run = ').split()
            assert launcher == '/usr/libexec/banana/run-retroarch' and content == '%ROM%'
            actual_routes[system] = core
    assert actual_routes.keys() == allowed
    for system, core in actual_routes.items():
        installed = put(f'usr/lib/libretro/{core}_libretro.so')
        execute(run_core, core, rom, BANANA_SYSTEM=system)
        assert output.read_text().splitlines()[-3:] == ['-L',str(installed),rom]
        assert config.read_text() == 'video_driver = "test-user"\n'
        tests += 1
    assert own_bios.read_text() == 'existing-user' and shared_bios.read_text() == 'original-image'
    assert (root/'data/bios/Machines/MSX/new.rom').read_text() == 'new-image'
    tests += 1
    p = sp.run([run_core,'absent_core',rom], env=env, capture_output=True, text=True)
    assert p.returncode == 1 and 'no core absent_core' in p.stderr
    tests += 1

    curses = str(root/'usr/libexec/banana/run-store')
    p = sp.run([curses], env=env)
    assert p.returncode == 69 and not (root/'data/store').exists()
    tests += 1
    catalog = put('usr/share/banana/apps/store/catalog-duolite.json', '{"test":true}\n')
    put('usr/bin/rocknixds-store-ui', '''#!/bin/sh
printf '%s\\n' "$BANANA_UI_LANG" "$RNDS_STORE_DEVICE" "$DK_TOP_ROTATION" "$RNDS_STORE_CATALOG"
''', True)
    arc = execute(curses)
    assert arc.stdout.splitlines() == ['ko','duolite','270','file://'+str(catalog)]
    assert (root/'data/store/data/catalog.json').read_bytes() == catalog.read_bytes()
    tests += 1

    off = root/'run/banana/panel-off'
    panel = root/'usr/libexec/banana/one-panel'
    for name, lit in [('serial0-0','top'),('backlight','bottom')]:
        bl = put(f'sys/class/backlight/{name}/bl_power','0\n')
        p = execute('sh','-c','. "$1"; one_panel_dark "$2" follow; cat "$3"; cat "$4"; one_panel_restore',
                    'fixture',panel,lit,off,bl)
        assert p.stdout.splitlines() == [str(bl.parent), '4']
        assert bl.read_text() == '0\n' and not off.exists()
        tests += 1
    child = put('data/roms/ports/synthetic test.sh', "printf '%s\\n' \"$BANANA_PORT_GPU_DRIVER|$SDL_VIDEODRIVER|$SDL_BANANA_TOP|$SDL_BANANA_TOP_ROTATION\" > \"$FIXTURE/port-child-env\"\n")
    put('data/banana/emulator-defaults.conf', 'ports.gpu_driver=mali\n')
    put('data/banana/rpg-per-game.conf', child.name.encode().hex()+'.gpu_driver=mali\n')
    fake_gpu = root/'sys/module/mali_kbase'
    fake_gpu.mkdir(parents=True)
    before = {p.relative_to(root) for p in fake_gpu.parent.rglob('*')}
    try:
        execute(root/'usr/libexec/banana/run-port',child, BANANA_GAME_KEY=child.name)
    except sp.CalledProcessError as exc:
        raise AssertionError(exc.stderr + '\n' + '\n'.join(
            p.read_text() for p in (root/'data/banana/logs/ports').glob('*.log'))) from exc
    assert (root/'port-child-env').read_text() == 'freedreno|offscreen|DSI-1|270\n'
    assert not (root/'run/banana/easyemu-gpu.lock').exists()
    assert {p.relative_to(root) for p in fake_gpu.parent.rglob('*')} == before
    assert not off.exists() and (root/'sys/class/backlight/serial0-0/bl_power').read_text() == '0\n'
    tests += 1

    p = execute('sh','-eu','-c','. "$1"; one_panel_dark top; cat "$2"; one_panel_restore', 'fixture',panel,off)
    assert p.stdout.splitlines() == [str(root/'sys/class/backlight/serial0-0')]
    assert not off.exists()
    tests += 1
    put('etc/banana/board', 'rgds\n')
    ph = put('proc/device-tree/dsi@fe060000/panel@0/backlight')
    ph.write_bytes(bytes((0, 0, 0, 5)))
    ph = put('proc/device-tree/backlight-other/phandle')
    ph.write_bytes(bytes((0, 0, 0, 5)))
    bl = put('sys/class/backlight/backlight-other/bl_power','0\n')
    p = execute('sh','-eu','-c','. "$1"; one_panel_dark top follow; cat "$2"; one_panel_restore', 'fixture',panel,off)
    assert p.stdout.splitlines() == [str(bl.parent), 'DSI-1']
    assert bl.read_text() == '0\n' and not off.exists()
    tests += 1

print(f'PASS {tests} LAN/HW-isolated launcher entrypoint fixtures')
