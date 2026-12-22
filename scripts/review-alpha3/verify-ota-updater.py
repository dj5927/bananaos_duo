"""Strict opt-in qualification for the Alpha.3 OTA UI check-only source change."""
import hashlib
import os
from pathlib import Path
import shutil
import subprocess

STOCK_UPDATE = 'c9ca7302b9e47fb0e4aa2b660471819ecdbbdb576d0faa69e4eb6a0e2d72208c'
ALPHA3_UPDATE = 'c602624b4d3b2678005e9296beedc229ac70587fe3612ce80a780196c64c5c5c'
BOOT_HELPER = '617defb053f4ae2f7904e5aaec0900dc9567036b898f23009d4ede5f50402809'


def sha(data):
    return hashlib.sha256(data).hexdigest()


def split_program(data):
    parts = data.split(b'\ncheck)\n')
    if len(parts) != 2:
        raise ValueError('ambiguous OTA check entry')
    check, sep, after = parts[1].partition(b'\ndownload)\n')
    if not sep or not check:
        raise ValueError('ambiguous OTA download entry')
    return parts[0], after


def check_pair(stock, candidate):
    expected = {'update': ALPHA3_UPDATE, 'update-duolite-boot': BOOT_HELPER}
    baseline = {'update': STOCK_UPDATE, 'update-duolite-boot': BOOT_HELPER}
    for programs, pins in ((stock, baseline), (candidate, expected)):
        if set(programs) != set(pins):
            raise ValueError('unexpected update helper inventory')
        for name, digest in pins.items():
            if not 0 < len(programs[name]) < 50000 or sha(programs[name]) != digest:
                raise ValueError(f'{name} does not match its reviewed build')
    if stock['update-duolite-boot'] != candidate['update-duolite-boot']:
        raise ValueError('Duo boot helper must stay byte-identical')
    if split_program(stock['update']) != split_program(candidate['update']):
        raise ValueError('only OTA metadata check may change; apply/download/boot guard must be identical')
    return dict(expected)


def extract_exact_pair(unsquash, stock_root, candidate_root):
    exe = shutil.which(str(unsquash))
    if exe is None:
        raise ValueError('unsquashfs required')
    clean = {'PATH': os.defpath, 'LC_ALL': 'C'}
    bundle = []
    for root in (stock_root, candidate_root):
        programs = {}
        for name in ('update', 'update-duolite-boot'):
            r = subprocess.run([exe, '-cat', str(root), 'usr/libexec/banana/' + name],
                               timeout=60, check=True, capture_output=True, env=clean)
            if len(r.stdout) >= 50000:
                raise ValueError('oversized installed updater or boot helper')
            programs[name] = r.stdout
        bundle.append(programs)
    pins = check_pair(*bundle)
    decoded = [{k: v.decode('utf-8', 'strict') for k, v in x.items()} for x in bundle]
    return decoded[0], decoded[1], pins


def reject_boot_runtime_additions(before, after, allowed):
    """Files that did not exist in Alpha.2 must match the exact scoped set."""
    if set(after) - set(before) != set(allowed):
        raise ValueError('unexpected or missing target runtime additions')
    # Any packaged test/core experiment is rejected even if mistakenly whitelisted.
    prohibited = ('libQt6', 'qt6/', '/mkxp', '/duolite-easyrpg', '/kyuhachi', '/duckstation')
    for path in after:
        # The legacy PC-98 / emu menu may already contain data paths; deny newly added runtimes only.
        if path not in before and any(x.lower() in path.lower() for x in prohibited):
            raise ValueError('unqualified native runtime in scoped Alpha.3')
