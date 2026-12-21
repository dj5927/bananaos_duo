#!/usr/bin/env python3
import hashlib
import importlib.machinery
import importlib.util
from pathlib import Path
import os
import subprocess
import sys
import tempfile
from unittest import mock
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'build/source'
HELPER = SOURCE / 'system/rootfs/usr/libexec/banana/portmaster-bootstrap'
loader = importlib.machinery.SourceFileLoader('pm_bootstrap', str(HELPER))
spec = importlib.util.spec_from_loader(loader.name, loader)
pm = importlib.util.module_from_spec(spec)
loader.exec_module(pm)


def archive(path, extra=None, banner=b'upstream'):
    with zipfile.ZipFile(path, 'w') as z:
        z.writestr('PortMaster/harbourmaster', b'fixture')
        z.writestr('PortMaster/PortMaster.sh', b'#!/bin/bash\nprintf "%s\\n" ' + banner + b'\n')
        z.writestr('PortMaster/control.txt', b'fixture')
        if extra: z.writestr(extra, b'fixture')
    return hashlib.sha256(path.read_bytes()).hexdigest()


class PortMaster(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='duolite-pm-test-')
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.ports = self.root / 'data/roms/ports'
        self.lock = self.root / 'portmaster.lock'

    def test_fresh_registration_is_offline_and_existing_shortcut_preserved(self):
        with mock.patch.object(pm.urllib.request, 'urlopen', side_effect=AssertionError('no networking')):
            self.assertTrue(pm.register(self.ports))
            self.assertEqual((self.ports/'PortMaster.sh').read_text(), pm.SHORTCUT)
            self.assertFalse((self.ports/'PortMaster').exists())
            test_slope = self.root/'data/slopetanium/conf'
            test_slope.mkdir(parents=True)
            (test_slope/'settings').write_text('untouched')
            (self.ports/'PortMaster.sh').write_text('modified launcher')
            self.assertFalse(pm.register(self.ports))
            self.assertEqual((self.ports/'PortMaster.sh').read_text(), 'modified launcher')
            self.assertEqual((test_slope/'settings').read_text(), 'untouched')

    def test_first_open_local_archive_ignores_network_and_keeps_user_zip(self):
        pm.register(self.ports)
        source = self.ports/'PortMaster.zip'
        sha = archive(source)
        with mock.patch.object(pm, 'SHA256', sha), mock.patch.object(pm.urllib.request, 'urlopen', side_effect=AssertionError('no networking')):
            path = pm.prepare(self.ports, self.lock, lambda _: None)
        self.assertTrue(pm.usable(path.parent))
        self.assertEqual(subprocess.check_output(['bash', str(path)], text=True).strip(), 'upstream')
        self.assertTrue(source.exists())
        self.assertEqual((self.ports/'PortMaster.sh').read_text(), pm.SHORTCUT)

    def test_ota_existing_self_update_and_other_ports_unchanged(self):
        pm.register(self.ports)
        upstream_dir = self.ports/'PortMaster'
        upstream_dir.mkdir()
        for f in ('harbourmaster','PortMaster.sh','control.txt'):
            (upstream_dir/f).write_text('self-updated ' + f)
        (self.ports/'game.sh').write_text('other port')
        (self.ports/'PortMaster.sh').write_text('user shortcut')
        with mock.patch.object(pm, 'download_and_install', side_effect=AssertionError('no installations')):
            self.assertFalse(pm.register(self.ports))
            self.assertEqual(pm.prepare(self.ports, self.lock, lambda _: None), upstream_dir/'PortMaster.sh')
        self.assertEqual((upstream_dir/'PortMaster.sh').read_text(), 'self-updated PortMaster.sh')
        self.assertEqual((self.ports/'game.sh').read_text(), 'other port')
        self.assertEqual((self.ports/'PortMaster.sh').read_text(), 'user shortcut')

    def test_existing_partial_directory_preserved_with_clear_error(self):
        pm.register(self.ports)
        target = self.ports/'PortMaster'
        target.mkdir()
        (target/'keep').write_text('be careful')
        with mock.patch.object(pm, 'download_and_install', side_effect=AssertionError('no networking')):
            with self.assertRaisesRegex(RuntimeError, 'incomplete PortMaster preserved'):
                pm.prepare(self.ports, self.lock, lambda _: None)
        self.assertEqual((target/'keep').read_text(), 'be careful')

    def test_zip_validation_and_timeout_leave_no_install(self):
        pm.register(self.ports)
        source = self.ports/'PortMaster.zip'
        sha = archive(source, 'PortMaster/../escape')
        with self.assertRaisesRegex(ValueError,'checksum mismatch'):
            pm.prepare(self.ports, self.lock, lambda _: None)
        with mock.patch.object(pm, 'SHA256', sha):
            with self.assertRaisesRegex(ValueError,'Unexpected path'):
                pm.prepare(self.ports, self.lock, lambda _: None)
        self.assertFalse((self.ports/'PortMaster').exists())
        self.assertFalse((self.ports/'escape').exists())
        self.assertFalse(list(self.ports.glob('.pm-extract-*')))

    def test_concurrent_preparation_is_refused(self):
        pm.register(self.ports)
        with self.lock.open('a') as old:
            pm.fcntl.flock(old, pm.fcntl.LOCK_EX)
            with self.assertRaisesRegex(RuntimeError, 'setup is already running'):
                pm.prepare(self.ports, self.lock, lambda _: None)

    def test_mount_delay_does_not_touch_storage(self):
        with mock.patch.object(pm, 'DATA', self.root/'not-a-mounted-volume'), \
             mock.patch.object(pm, 'PORTS', self.ports), \
             mock.patch.object(sys, 'argv', ['portmaster-bootstrap', '--register']):
            self.assertEqual(pm.main(), 1)
        self.assertFalse(self.ports.exists())

    def test_firmware_entry_path_and_no_slopetanium_side_effect(self):
        boot = (SOURCE/'buildroot/board/duolite/rootfs/etc/init.d/rcS').read_text()
        self.assertLess(boot.index('/usr/libexec/banana/data-layout'), boot.index('/usr/libexec/banana/portmaster-bootstrap'))
        self.assertIn('/usr/libexec/banana/portmaster-bootstrap --register', boot)
        self.assertNotIn('slopetanium', boot.lower())
        self.assertNotIn('BR2_PACKAGE_SLOPETANIUM', (SOURCE/'buildroot/configs/banana_duolite_defconfig').read_text())
        launcher = (SOURCE/'system/rootfs/usr/libexec/banana/run-port').read_text()
        self.assertIn('P/PortMaster.sh', launcher)
        self.assertIn('port-supervisor.py', launcher)
        self.assertIn('portmaster-bootstrap --launch', pm.SHORTCUT)
        library = (SOURCE/'ui/src/library.cpp').read_text()
        self.assertIn('appTile', library)
        self.assertIn('PortMaster.sh', library)
        systems = (SOURCE/'system/rootfs/etc/banana/systems.conf').read_text()
        for entry in ('[ports]', '[storeapps]'):
            self.assertIn(entry, systems)
        self.assertNotIn('[slopetanium]', systems)


if __name__ == '__main__':
    unittest.main(verbosity=2)
