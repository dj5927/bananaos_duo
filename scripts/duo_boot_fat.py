#!/usr/bin/env python3
"""Validate the tested Duo Lite FAT16 profile before packaging a full image."""
from pathlib import Path
import argparse
import struct

BOOT_OFFSET = 16 << 20

def assert_duo_boot_fat(path, offset=BOOT_OFFSET):
    path = Path(path)
    if not path.is_file():
        raise ValueError('Expected a regular Duo Lite image file')
    with path.open('rb') as f:
        f.seek(offset)
        sector = f.read(512)
    bad = 'Duo Lite requires the tested FAT16 SD boot profile'
    if len(sector) != 512 or sector[510:] != bytes((85, 170)):
        raise ValueError(bad)
    bps, spc, reserved, tables, entries, total16, _, fat16 = struct.unpack_from('<HBHBHHBH', sector, 11)
    total = total16 or struct.unpack_from('<I', sector, 32)[0]
    if (bps, spc, reserved, tables, entries) != (512, 8, 8, 2, 512) or not fat16:
        raise ValueError(bad)
    root_sectors = (32 * entries + bps - 1) // bps
    clusters = (total - reserved - tables * fat16 - root_sectors) // spc
    if total != 524288 or not 4085 <= clusters < 65525 or 2 * (clusters + 2) > fat16 * bps:
        raise ValueError(bad)

if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('image', type=Path)
    args = ap.parse_args()
    try:
        assert_duo_boot_fat(args.image)
    except ValueError as e:
        ap.exit(1, str(e) + '\n')
    print('Duo Lite FAT16 boot profile verified')
