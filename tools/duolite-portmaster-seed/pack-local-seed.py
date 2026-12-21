#!/usr/bin/env python3
"""Build a private, opt-in filesystem overlay from a locally held official GUI ZIP.

No downloads, firmware writes, publication, or game data. Output must not exist.
Use with the optional portmaster-bootstrap fallback on the matching source tree.
"""
import argparse
import json
from pathlib import Path
import runpy
import shutil
import sys
import tempfile
import zipfile


ROOT = Path(__file__).resolve().parents[2]
BOOTSTRAP = ROOT / 'overlay/system/rootfs/usr/libexec/banana/portmaster-bootstrap'
SLOT_BYTES = 1 << 30
# Allows metadata/alignment and rejects a profile with only nominal headroom.
HEADROOM_BYTES = 2 << 20


def stage(archive, output, rootfs, profile):
    if not archive.is_file():
        raise ValueError('provide a local copy of the exact official PortMaster.zip')
    if not rootfs.is_file():
        raise ValueError('provide the baseline Duo Lite rootfs.squashfs')
    with rootfs.open('rb') as f:
        if f.read(4) != b'hsqs':
            raise ValueError('expected a SquashFS root filesystem file')
    size = rootfs.stat().st_size
    if size <= 0 or size + profile['OFFICIAL_ZIP_BYTES'] + HEADROOM_BYTES > SLOT_BYTES:
        raise ValueError('rootfs + archive + minimum reserve exceeds the 1 GiB Duo Lite slot')
    if archive.stat().st_size != profile['OFFICIAL_ZIP_BYTES']:
        raise ValueError('ZIP byte length does not match the pinned official GUI archive')
    output.mkdir()
    try:
        with tempfile.TemporaryDirectory(prefix='.validate-', dir=output) as tmp:
            verified = Path(tmp) / 'verified.zip'
            profile['verified_copy'](archive, verified)
            # Validate the same structural and required-file checks as first launch.
            empty_ports = Path(tmp) / 'fresh-ports'
            empty_ports.mkdir()
            profile['install'](verified, empty_ports)
            with zipfile.ZipFile(verified) as z:
                expanded_bytes = sum(entry.file_size for entry in z.infolist())
            relative = profile['PACKED_SEED'].relative_to('/')
            target = output / 'overlay' / relative
            target.parent.mkdir(parents=True)
            verified.replace(target)
            target.chmod(0o644)
        manifest = {
            'profile': 'duolite-private-portmaster-gui-seed',
            'default_enabled': False,
            'redistribution_review': 'not_verified',
            'board': 'duolite',
            'overlay_path': str(relative),
            'upstream_url': profile['URL'],
            'sha256': profile['SHA256'],
            'archive_bytes': profile['OFFICIAL_ZIP_BYTES'],
            'expanded_file_bytes': expanded_bytes,
            'min_data_staging_file_bytes': expanded_bytes + profile['OFFICIAL_ZIP_BYTES'],
            'baseline_rootfs_bytes': size,
            'rootfs_slot_bytes': SLOT_BYTES,
            'min_rootfs_reserve_bytes': HEADROOM_BYTES,
            'peak_rootfs_budget_bytes': size + profile['OFFICIAL_ZIP_BYTES'] + HEADROOM_BYTES,
        }
        (output / 'LOCAL-SEED.json').write_text(json.dumps(manifest, indent=2) + '\n')
        return manifest
    except BaseException:
        shutil.rmtree(output)
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--zip', type=Path, required=True, help='previously obtained official GUI ZIP')
    parser.add_argument('--baseline-rootfs', type=Path, required=True, help='read-only baseline for slot size check')
    parser.add_argument('--output', type=Path, required=True, help='new private overlay directory with existing parent')
    ns = parser.parse_args()
    try:
        manifest = stage(ns.zip, ns.output, ns.baseline_rootfs, runpy.run_path(str(BOOTSTRAP)))
    except (OSError, RuntimeError, ValueError, zipfile.BadZipFile) as exc:
        parser.exit(1, f'PortMaster local seed: {exc}\n')
    print(f'Staged private seed: {ns.output}; {manifest["archive_bytes"]} bytes; nothing published.')


if __name__ == '__main__':
    main()
