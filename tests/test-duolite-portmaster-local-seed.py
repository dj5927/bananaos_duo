#!/usr/bin/env python3
"""Synthetic offline pack -> real bootstrap CLI -> Bash launch; no devices or network."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zipfile


ROOT = Path(__file__).resolve().parents[1]
REL_BOOT = Path('overlay/system/rootfs/usr/libexec/banana/portmaster-bootstrap')
REL_PACK = Path('tools/duolite-portmaster-seed/pack-local-seed.py')
REL_SEED = Path('usr/share/banana/portmaster-seed/PortMaster.zip')
FIXTURE_ENTRY = '#!/bin/bash\nprintf "%s\\n" SYNTHETIC_PORTMASTER\n'


class OfflineSeed(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix='duolite-pm-seed-test-')
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.archive = self.root / 'PortMaster.zip'
        self.image = self.root / 'minimal.squashfs'
        self.image.write_bytes(b'hsqs' + b'\0' * 96)
        with zipfile.ZipFile(self.archive, 'w') as z:
            z.writestr('PortMaster/harbourmaster', 'synthetic')
            z.writestr('PortMaster/PortMaster.sh', FIXTURE_ENTRY)
            z.writestr('PortMaster/control.txt', 'synthetic')
        self.sha = hashlib.sha256(self.archive.read_bytes()).hexdigest()
        self.output = self.root / 'pack output'
        self.seed = self.output / 'overlay' / REL_SEED
        self.ports = self.root / 'data/roms/ports'
        self.pack = self.root / REL_PACK
        self.boot = self.root / REL_BOOT
        for rel in (REL_PACK, REL_BOOT):
            target = self.root / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes((ROOT / rel).read_bytes())
        source = self.boot.read_text()
        # Only inject runtime edges in the disposable fixture. The real port install
        # validates, extracts, renames and execs Bash as normal.
        for old, new in (("SHA256 = '6e4fa938c39efdb9237aa9973b3ce3f318242ada171f26cd72511b09e393fdf2'",
                          f"SHA256 = {self.sha!r}"),
                         ('OFFICIAL_ZIP_BYTES = 24_131_471', f'OFFICIAL_ZIP_BYTES = {self.archive.stat().st_size}'),
                         ("DATA = Path('/data')", f'DATA = Path({str(self.root / "data")!r})'),
                         ("LOCK = Path('/run/banana/portmaster-bootstrap.lock')",
                          f'LOCK = Path({str(self.root / "ports.lock")!r})'),
                         ("Path('/dev/tty0')", f"Path({str(self.root / 'synthetic-tty')!r})"),
                         ("if not DATA.is_mount():", "if not DATA.is_dir():"),
                         ("    with tempfile.TemporaryDirectory(prefix='.pm-download-', dir=ports) as tmp:",
                          "    raise AssertionError('unexpected networking')\n"
                          "    with tempfile.TemporaryDirectory(prefix='.pm-download-', dir=ports) as tmp:")):
            self.assertIn(old, source)
            source = source.replace(old, new)
        self.boot.write_text(source)
        (self.root / 'data').mkdir()

    def pack_cli(self):
        return subprocess.run([sys.executable, str(self.pack),
                               '--zip', str(self.archive), '--baseline-rootfs', str(self.image),
                               '--output', str(self.output)], capture_output=True, text=True)

    def boot_cli(self, option):
        # Rewrite only the fixture's rootfs mount prefix, keeping the immutable
        # path for the builder's relative overlay computation.
        original = self.boot.read_text()
        old = "PACKED_SEED = Path('/usr/share/banana/portmaster-seed/PortMaster.zip')"
        self.assertIn(old, original)
        self.boot.write_text(original.replace(old, f'PACKED_SEED = Path({str(self.seed)!r})'))
        try:
            return subprocess.run([sys.executable, str(self.boot), option],
                                  capture_output=True, text=True)
        finally:
            self.boot.write_text(original)

    def stage(self):
        result = self.pack_cli()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.seed.read_bytes(), self.archive.read_bytes())
        self.assertEqual(sorted(p.relative_to(self.output).as_posix() for p in self.output.rglob('*') if p.is_file()),
                         ['LOCAL-SEED.json', 'overlay/' + REL_SEED.as_posix()])
        return json.loads((self.output / 'LOCAL-SEED.json').read_text())

    def register(self):
        result = self.boot_cli('--register')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue((self.ports / 'PortMaster.sh').is_file())
        self.assertFalse((self.ports / 'PortMaster').exists())

    def test_pack_fresh_boot_first_launch_entirely_offline(self):
        plan = self.stage()
        self.assertEqual(plan['sha256'], self.sha)
        self.assertFalse(plan['default_enabled'])
        self.assertGreater(plan['min_data_staging_file_bytes'], self.archive.stat().st_size)
        self.register()
        self.assertFalse((self.ports / 'PortMaster.zip').exists())
        self.archive.unlink()
        launched = self.boot_cli('--launch')
        self.assertEqual(launched.returncode, 0, launched.stderr)
        self.assertIn('local image seed', launched.stdout)
        self.assertIn('SYNTHETIC_PORTMASTER', launched.stdout)
        self.assertFalse(list(self.ports.glob('.pm-extract-*')))

    def test_existing_working_install_shortcut_and_saves_untouched(self):
        self.stage()
        self.register()
        self.assertEqual(self.boot_cli('--launch').returncode, 0)
        app = self.ports / 'PortMaster'
        (app / 'PortMaster.sh').write_text('#!/bin/bash\necho NEWER_USER_VERSION\n')
        (app / 'settings.json').write_text('preserved')
        (self.ports / 'PortMaster.sh').write_text('user shortcut')
        (self.ports / 'test-game.sav').write_text('save')
        next_boot = self.boot_cli('--register')
        self.assertEqual(next_boot.returncode, 0, next_boot.stderr)
        launched = self.boot_cli('--launch')
        self.assertEqual(launched.returncode, 0, launched.stderr)
        self.assertEqual(launched.stdout.strip(), 'NEWER_USER_VERSION')
        for path, value in ((app / 'settings.json', 'preserved'),
                            (self.ports / 'PortMaster.sh', 'user shortcut'),
                            (self.ports / 'test-game.sav', 'save')):
            self.assertEqual(path.read_text(), value)

    def test_incomplete_install_is_never_repaired_implicitly(self):
        self.stage()
        self.register()
        path = self.ports / 'PortMaster'
        path.mkdir()
        (path / 'keep').write_text('existing data')
        result = self.boot_cli('--launch')
        self.assertEqual(result.returncode, 1)
        self.assertIn('Existing incomplete PortMaster preserved', result.stdout)
        self.assertEqual((path / 'keep').read_text(), 'existing data')
        self.assertFalse((path / 'PortMaster.sh').exists())

    def test_user_zip_keeps_priority_over_bad_seed(self):
        self.stage()
        self.register()
        self.seed.write_bytes(b'wrong')
        zip_path = self.ports / 'PortMaster.zip'
        zip_path.write_bytes(self.archive.read_bytes())
        result = self.boot_cli('--launch')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('local official ZIP', result.stdout)
        self.assertEqual(zip_path.read_bytes(), self.archive.read_bytes())

    def test_corrupt_image_seed_fails_closed_without_network_or_install(self):
        self.stage()
        self.register()
        self.seed.write_bytes(b'wrong')
        result = self.boot_cli('--launch')
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn('checksum mismatch', result.stdout)
        self.assertFalse((self.ports / 'PortMaster').exists())
        self.assertFalse(list(self.ports.glob('.pm-extract-*')))

    def test_pack_rejects_wrong_release_and_leaves_no_output(self):
        content = self.archive.read_bytes()
        self.archive.write_bytes(b'Z' + content[1:])
        result = self.pack_cli()
        self.assertEqual(result.returncode, 1)
        self.assertIn('checksum mismatch', result.stderr)
        self.assertFalse(self.output.exists())

    def test_pack_refuses_insufficient_slot_and_existing_output(self):
        with self.image.open('r+b') as f:
            f.truncate((1 << 30) - 1)
        result = self.pack_cli()
        self.assertEqual(result.returncode, 1)
        self.assertIn('slot', result.stderr)
        self.assertFalse(self.output.exists())
        with self.image.open('r+b') as f:
            f.truncate(100)
        self.output.mkdir()
        (self.output / 'keep').write_text('preserve')
        result = self.pack_cli()
        self.assertEqual(result.returncode, 1)
        self.assertEqual((self.output / 'keep').read_text(), 'preserve')


if __name__ == '__main__':
    unittest.main(verbosity=2)
