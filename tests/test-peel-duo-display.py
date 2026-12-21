#!/usr/bin/env python3
"""Offline checks on the isolated synthetic test package and entry point."""
import configparser
import re
import subprocess
from pathlib import Path

root = Path(__file__).resolve().parents[1]
pkg = root / 'build/source/buildroot/package/peel-duo-display-test'
files = pkg / 'files'
sources = root / 'build/source'
test = 'BR2_PACKAGE_PEEL_DUO_DISPLAY_TEST'
config = sources / 'buildroot/configs/banana_duolite_defconfig'
assert f'{test}=y' in config.read_text().splitlines()
assert 'peel-duo-display-test/Config.in' in (sources / 'buildroot/Config.in').read_text()
for script in ('build-display-only.sh', 'run-peel-duo-display'):
    subprocess.run(['sh', '-n', files / script], check=True)
opts = configparser.ConfigParser(interpolation=None)
opts.read(sources / 'buildroot/board/duolite/systems-extra.conf')
assert opts['peeldisplay']['name'] == 'Peel 3DS Display Test'
assert opts['peeldisplay']['run'] == '/usr/libexec/banana/run-peel-duo-display %ROM%'
launcher = (files / 'run-peel-duo-display').read_text()
assert '/data/banana/peel-display-test' in launcher
assert 'timeout -k 3 85 "$run/peel-duo-display" "$run/peel-duo-display-pattern.so"' in launcher
assert '"/usr/share/banana/apps/Peel 3DS Display Test.peelqa"' in launcher
assert '.3dsx' not in launcher and 'azahar' not in launcher.lower()
assert launcher.count('$1') == 1 and '^$1: scanout row order=' in launcher
assert not re.search(r'\$\{?(?:[2-9@*]|1[0-9])', launcher), "runtime must not accept a content argument"
assert 'Peel-3DS-v0.2.10-source.tar.gz' in (pkg / 'peel-duo-display-test.hash').read_text()
assert '5a3d09b866f3db5ff977f45cba433994964ba39c40b3e7e1dc040b5208bad4e7' in (pkg / 'peel-duo-display-test.hash').read_text()
# The pinned upstream slot helper includes <xxhash.h> using XXH_INLINE_ALL.
# Keep its include source explicit and its compiled license/source tracked.
assert '-I"$src/core/externals/xxHash"' in (files / 'build-display-only.sh').read_text()
for license_path in ('core/LICENSE.txt', 'core/externals/xxHash/LICENSE'):
    assert license_path in (pkg / 'peel-duo-display-test.mk').read_text()
    assert license_path in (pkg / 'peel-duo-display-test.hash').read_text()
assert all(not p.read_bytes().startswith(b'\x7fELF') for p in pkg.rglob('*') if p.is_file())
print('PASS Duo display test source-only packaging, fixed synthetic entry, prepared Buildroot configuration')
