#!/usr/bin/env python3
"""Exercise the actual opt-in shell policy on the exact .65 files, no devices."""
import hashlib
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
POLICY = REPO / 'overlay/system/rootfs/usr/libexec/banana/retroarch-hotkeys-duolite-trial'
STOCK_SHA = '38d4297451dcbb514adceba1427cac2f605b397efdb14400ddd79efd6b111709'
CORE = '/usr/lib/libretro/pcsx_rearmed_libretro.so'
MAPPING = '/usr/share/banana/portmaster/gamecontrollerdb-duolite.txt'
VALUES = b'input_fps_toggle_axis = "+4"\nvideo_font_enable = "true"\n'
FILES = (
    '/etc/banana/board', '/etc/banana/settings.conf', CORE, MAPPING,
    '/usr/share/banana/duolite/retroarch.cfg',
    '/usr/share/libretro/autoconfig/sdl2/retroid-duolite.cfg',
    '/usr/libexec/banana/retroarch.real', '/usr/lib/libSDL2-2.0.so.0.3200.10',
)


def main(stock, unsquashfs, scratch, verified_append):
    with stock.open('rb') as source:
        assert hashlib.file_digest(source, 'sha256').hexdigest() == STOCK_SHA
    if verified_append.exists():
        raise FileExistsError(verified_append)
    with tempfile.TemporaryDirectory(prefix='duo-ra-policy-', dir=scratch) as ring:
        root = Path(ring)

        def put(path, data):
            p = root.joinpath(path.lstrip('/'))
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(data)
            return p

        for p in FILES:
            put(p, subprocess.check_output((unsquashfs, '-cat', stock, p.lstrip('/'))))

        def pad(number, vendor='2f24', joystick=True):
            prefix = f'/sys/class/input/event{number}'
            for key, val in {
                'dev': f'13:{number + 64}', 'device/name': 'Retroid Pocket Duo Lite Gamepad',
                'device/id/bustype': '0003', 'device/id/vendor': vendor,
                'device/id/product': '0001', 'device/id/version': '0001',
            }.items():
                put(f'{prefix}/{key}', (val + '\n').encode())
            return put(f'/run/udev/data/c13:{number + 64}',
                       b'E:ID_INPUT_JOYSTICK=1\n' if joystick else b'E:ID_INPUT_KEYBOARD=1\n')

        def witnesses():
            return {str(x.relative_to(root)): (x.read_bytes(), x.stat().st_mtime_ns)
                    for x in root.rglob('*') if x.is_file() and not x.is_symlink()}

        tests = 0

        def check(expected=b'', reason=b'', system='psx', core=CORE):
            nonlocal tests
            before = witnesses()
            p = subprocess.run(
                ('/bin/sh', '-eu', '-c', '. "$1"; duolite_ra_hotkeys_trial "$2" "$3" "$4"',
                 'duo-ra-policy', POLICY, core, system, root),
                capture_output=True, check=True, timeout=5,
            )
            assert p.stdout == expected, (tests, p.stdout, p.stderr)
            assert (reason in p.stderr) if reason else (not p.stderr), (tests, p.stderr)
            assert witnesses() == before, 'policy mutated fixture material'
            tests += 1

        card = '/data/banana/settings.conf'
        enabled = b'ra_hotkeys_038_trial.psx = on\n'
        shadow = '/data/home/.config/retroarch/retroarch.cfg'
        pad(2)
        pad(6, vendor='1234', joystick=False)
        check()  # no card setting
        put(card, b'# ra_hotkeys_038_trial.psx = on\nra_hotkeys_038_trial.psx = off\n')
        check()
        put(card, enabled + b'ra_hotkeys_038_trial.psx = off\n')
        check()
        put(card, enabled)
        check(VALUES, b'in-session')
        check(system='gba', core='/usr/lib/libretro/mgba_libretro.so')
        check(core='/data/retroarch/cores/pcsx_rearmed_libretro.so')
        put(card, enabled + b'ra_swap_ab.psx = on\n')
        check(VALUES, b'in-session')
        put(card, enabled + b'ra_btn_l2.psx = none\n')
        check(reason=b'existing trigger action')
        put(card, enabled + b'ra_btn_r2.psx = ff\n')
        check(reason=b'existing trigger action')
        put(card, enabled)
        defaults = root / 'etc/banana/settings.conf'
        default_stock = defaults.read_bytes()
        defaults.write_bytes(default_stock + b'\nra_btn_l2.psx = pause\n')
        check(reason=b'existing trigger action')
        defaults.write_bytes(default_stock)

        for personal in (b'input_fps_toggle_axis = "-4"\n', b'input_fps_toggle_btn = "nul"\n',
                         b'input_rewind_axis = "+4"\n', b'video_font_enable = "false"\n',
                         b'fps_show = "true"\n', b'#include "my-choices.cfg"\n',
                         b'rgui_config_directory = "/data/custom"\n'):
            put(shadow, personal)
            check(reason=b'existing RetroArch overrides')
        put(shadow, b'video_scale_integer = "true"\n')
        check(VALUES, b'in-session')
        put('/data/home/.config/retroarch/config/PCSX-ReARMed/a-folder.cfg',
            b'video_scale_integer = "true"\n')
        check(reason=b'existing RetroArch overrides')
        (root / 'data/home/.config/retroarch/config/PCSX-ReARMed/a-folder.cfg').unlink()

        second = pad(9, vendor='1234')
        check(reason=b'unconfirmed or additional joystick')
        second.unlink()
        vendor = root / 'sys/class/input/event2/device/id/vendor'
        vendor.write_bytes(b'1234\n')
        check(reason=b'unconfirmed or additional joystick')
        vendor.write_bytes(b'2f24\n')
        (root / 'run/udev/data/c13:66').unlink()
        check(reason=b'unconfirmed or additional joystick')
        pad(2)
        board = root / 'etc/banana/board'
        board.write_bytes(b'rgds\n')
        check(reason=b'different board')
        board.write_bytes(b'duolite\n')
        m = root.joinpath(MAPPING.lstrip('/'))
        good = m.read_bytes()
        m.write_bytes(good + b'\n')
        check(reason=b'unqualified RetroArch, core or mapping profile')
        m.write_bytes(good)
        c = put('/usr/share/banana/duolite/cores/pcsx_rearmed_libretro.so.cfg', b'')
        check(reason=b'unqualified OS core override')
        c.unlink()
        check(VALUES, b'in-session')
        with verified_append.open('xb') as out:
            out.write(VALUES)
    print(f'PASS {tests} stock-profile policy fixtures: defaults, precedence and unchanged inputs')


if __name__ == '__main__':
    if len(sys.argv) != 5:
        raise SystemExit('usage: test-policy.py .65-rootfs.squashfs unsquashfs scratch verified-append.cfg')
    s, tool, scratch, append = sys.argv[1:]
    main(Path(s), Path(tool), Path(scratch), Path(append))
