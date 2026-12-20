#!/usr/bin/env python3
"""Firmware manager policy and non-destructive first-run bootstrap."""
import hashlib
import importlib.machinery
import importlib.util
import json
import os
import subprocess
from pathlib import Path
import tempfile
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[1]
HELPER = ROOT/'overlay/system/rootfs/usr/libexec/banana/slopetanium-portmaster-bootstrap'
loader = importlib.machinery.SourceFileLoader('pm_bootstrap', str(HELPER))
spec = importlib.util.spec_from_loader(loader.name, loader)
bootstrap = importlib.util.module_from_spec(spec)
loader.exec_module(bootstrap)

class Integration(unittest.TestCase):
    def test_bootstrap_preserves_upstream_payload_and_existing_install(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp); ports=p/'ports'; ports.mkdir(); archive=p/'pm.zip'
            payload={'PortMaster/harbourmaster': b'upstream installer', 'PortMaster/PortMaster.sh': b'#!/bin/bash\necho upstream\n', 'PortMaster/control.txt': b'upstream environment'}
            with zipfile.ZipFile(archive, 'w') as z:
                for name, data in payload.items(): z.writestr(name, data)
            bootstrap.install(archive, ports)
            for name, data in payload.items(): self.assertEqual((ports/name).read_bytes(), data)
            self.assertEqual((ports/'PortMaster.sh').read_bytes(), payload['PortMaster/PortMaster.sh'])
            (ports/'PortMaster/harbourmaster').write_bytes(b'user updated this')
            with self.assertRaises(RuntimeError): bootstrap.install(archive, ports)
            self.assertEqual((ports/'PortMaster/harbourmaster').read_bytes(), b'user updated this')

    def test_bootstrap_rejects_path_escape(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp); ports=p/'ports'; ports.mkdir(); archive=p/'bad.zip'
            with zipfile.ZipFile(archive,'w') as z: z.writestr('PortMaster/../../escape', b'no')
            with self.assertRaises(ValueError): bootstrap.install(archive, ports)
            self.assertFalse((p/'escape').exists())
            self.assertFalse((ports/'PortMaster').exists())

    def test_firmware_uses_one_pinned_manager_and_separate_destinations(self):
        pin=json.loads((ROOT/'sources.json').read_text())['Slopetanium']['commit']
        self.assertIn(pin, (ROOT/'overlay/buildroot/package/slopetanium/slopetanium.mk').read_text())
        helper=(ROOT/'overlay/system/rootfs/usr/libexec/banana/run-slopetanium').read_text()
        self.assertIn('P=/data/roms/ports',helper)
        self.assertIn('SLOP_APPS_DIR=/data/store/apps SLOP_APP_SHORTCUTS_DIR=/data/store/tiles',helper)
        self.assertIn('SLOP_SELF_APPS_DIR=',helper)
        self.assertNotIn('ln -s',helper)
        self.assertIn('slopetanium-seed',helper)
        conf=Path(os.environ.get('DUO_TEST_SYSTEMS_CONF', str(ROOT/'build/source/system/rootfs/etc/banana/systems.conf'))).read_text()
        self.assertIn('[slopetanium]',conf)
        self.assertNotIn('[rocknixdsstore]',conf)

    def test_locale_helper_uses_last_card_language_then_firmware_default(self):
        helper = HELPER.with_name('duolite-app-language')
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            card, defaults = p/'card', p/'defaults'
            defaults.write_text('language = KO_KR\n')
            cases = [
                ('# language = en\nnot_language = en\n', True),
                ('language = en\nlanguage = ko # inline\r\n', True),
                ('language = ko\nlanguage = en\n', False),
                ('language = zh-cn\n', False),
                ('language = $(touch ' + str(p/'would-run') + ')\n', False),
            ]
            for conf, expected in cases:
                card.write_text(conf)
                result = subprocess.run(['bash', '-c',
                    '. "$1"; duolite_app_uses_korean "$2" "$3"',
                    'locale-test', str(helper), str(card), str(defaults)])
                self.assertEqual(result.returncode, 0 if expected else 1)
                self.assertEqual(card.read_text(), conf.replace('\r\n', '\n'))
            self.assertFalse((p/'would-run').exists())

    def test_pugwash_wrapper_sets_korean_for_the_gui_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = Path(tmp)
            helper = HELPER.with_name('duolite-app-language')
            mock = r/'python-entry'
            mock.write_text('#!/bin/sh\nprintf "%s|%s\\n" "$LANG" "$1"\n')
            mock.chmod(0o755)
            cfg = r/'banana-settings'
            cfg.write_text('language = ko\n')
            wrapper = (ROOT/'overlay/system/rootfs/usr/share/banana/portmaster/bin/python3').read_text()
            wrapper = wrapper.replace('/usr/libexec/banana/duolite-app-language', str(helper))
            wrapper = wrapper.replace('if duolite_app_uses_korean;', 'if duolite_app_uses_korean ' + str(cfg) + ' /dev/null;')
            wrapper = wrapper.replace('exec /usr/bin/python3', 'exec ' + str(mock))
            path = r/'launcher'
            path.write_text(wrapper)
            env = os.environ | {'LANG':'C.UTF-8'}
            for program, lang in [('pugwash','ko_KR.UTF-8'),('other-script.py','C.UTF-8')]:
                answer = subprocess.check_output(['bash',str(path),program], env=env, text=True)
                self.assertEqual(answer.strip(), lang + '|' + program)
            cfg.write_text('language = en\n')
            self.assertEqual(subprocess.check_output(['bash',str(path),'pugwash'], env=env, text=True).strip(), 'C.UTF-8|pugwash')
            self.assertEqual(cfg.read_text(), 'language = en\n')

if __name__=='__main__': unittest.main()
