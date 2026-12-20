#!/usr/bin/env python3
"""Exercise the prepared Wi-Fi shell at boot, on association and on failure."""
import os
import re
import shlex
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / 'build/source'
WIFI = ROOT / 'system/rootfs/usr/libexec/banana/wifi'
RCS = ROOT / 'buildroot/board/duolite/rootfs/etc/init.d/rcS'
OFF = 'iw dev wlan0 set power_save off'
DHCP = 'udhcpc -b -t 5 -i wlan0'


class Wifi(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix='duo-wifi-fixture-')
        self.addCleanup(self.tmp.cleanup)
        p = self.root = Path(self.tmp.name)
        self.events = p / 'calls'
        for sub in ('bin', 'run/banana', 'run/wpa_supplicant', 'data/banana',
                    'sys/class/net/wlan0', 'etc/banana', 'usr/libexec/banana', 'usr/bin'):
            (p / sub).mkdir(parents=True)
        self.write('etc/banana/board', 'duolite\n')
        for cmd, body in {
            'iw': 'printf "%s\\n" "iw $*" >> "$CALLS"; exit "${IW_FAIL:-0}"',
            'timeout': 'printf "%s\\n" "timeout $1" >> "$CALLS"; shift; "$@"',
            'ip': 'printf "%s\\n" "ip $*" >> "$CALLS"',
            'wpa_supplicant': 'printf "%s\\n" "wpa_supplicant $*" >> "$CALLS"',
            'wpa_cli': '''printf "%s\\n" "wpa_cli $*" >> "$CALLS"
                           case "$*" in *" ping") [ "${ATTACHED:-no}" = yes ] && echo PONG ;; *) : ;; esac''',
            'udhcpc': 'printf "%s\\n" "udhcpc $*" >> "$CALLS"',
            'pidof': 'exit 1',
            'killall': 'exit 0',
            'ntpd': 'exit 1',
            'hwclock': 'exit 1',
            'sleep': 'exit 0',
        }.items():
            self.write('bin/' + cmd, '#!/bin/sh\n' + body + '\n', executable=True)
        stock = WIFI.read_text()
        # All device/state paths must stay inside the file fixture.
        for path in ('/run/banana', '/run/wpa_supplicant', '/data/banana',
                     '/sys/class/net/wlan0', '/etc/banana/board',
                     '/usr/libexec/banana/update', '/usr/libexec/banana/duolite-clock',
                     '/usr/bin/banana-sync'):
            stock = stock.replace(path, str(p) + path)
        w = p / 'usr/libexec/banana/wifi'
        self.write('usr/libexec/banana/wifi', stock, executable=True)
        self.wifi = w
        # Execute exactly rcS's existing settings gate and the actual prepared Wi-Fi
        # command; do not start the rest of rcS or any hardware/network service.
        boot = re.search(r"(?m)^  if ! grep -q .*?/usr/libexec/banana/wifi up\n  fi", RCS.read_text(), re.S)
        assert boot and '^ *wifi *= *off' in boot[0]
        self.write('boot', '#!/bin/sh\n' + boot[0].replace('/data/banana', str(p / 'data/banana'))
                   .replace('/usr/libexec/banana/wifi', shlex.quote(str(w))) + '\n')
        self.env = {**os.environ, 'PATH': str(p / 'bin') + ':/usr/bin:/bin',
                    'CALLS': str(self.events), 'BANANA_WIFI_WAIT_SECONDS': '1'}

    def write(self, path, content, executable=False):
        p = self.root / path
        p.write_text(content)
        if executable:
            p.chmod(0o755)

    def call(self, target, *args, ok=True, **env):
        self.events.unlink(missing_ok=True)
        result = subprocess.run(['sh', str(target), *args], env={**self.env, **env},
                                encoding='utf-8', capture_output=True, timeout=10)
        self.assertEqual(result.returncode == 0, ok, result)
        return self.events.read_text().splitlines() if self.events.exists() else []

    def test_enabled_boot_policy_after_link_before_supplicant(self):
        rows = self.call(self.root / 'boot')
        self.assertEqual(rows.count(OFF), 1, rows)
        self.assertLess(rows.index('ip link set wlan0 up'), rows.index(OFF))
        self.assertLess(rows.index(OFF), next(i for i, v in enumerate(rows) if v.startswith('wpa_supplicant ')))
        self.assertIn('timeout 2', rows)

    def test_already_running_reapplies_without_starting_supplicant(self):
        rows = self.call(self.wifi, 'up', ATTACHED='yes')
        self.assertIn(OFF, rows)
        self.assertFalse(any(x.startswith(('wpa_supplicant ', 'ip link ')) for x in rows))

    def test_connected_and_reconnected_apply_before_dhcp(self):
        for event in ('CONNECTED', 'DISCONNECTED', 'CONNECTED'):
            rows = self.call(self.wifi, 'wlan0', event)
            if event == 'CONNECTED':
                self.assertEqual(rows.count(OFF), 1, rows)
                self.assertLess(rows.index(OFF), next(i for i, v in enumerate(rows) if v.startswith(DHCP)))
            else:
                self.assertNotIn(OFF, rows)

    def test_rejected_or_timed_out_iw_does_not_stop_wifi_or_dhcp(self):
        for rc in (19, 124):
            self.assertTrue(any(x.startswith('wpa_supplicant ') for x in
                                self.call(self.root / 'boot', IW_FAIL=str(rc))))
            self.assertTrue(any(x.startswith(DHCP) for x in
                                self.call(self.wifi, 'wlan0', 'CONNECTED', IW_FAIL=str(rc))))
        self.assertIn(OFF, self.call(self.wifi, 'wlan0', 'CONNECTED'))

    def test_missing_device_and_initial_wifi_switch_are_respected(self):
        self.write('data/banana/settings.conf', 'wifi = off\n')
        self.assertEqual(self.call(self.root / 'boot'), [])
        (self.root / 'sys/class/net/wlan0').rmdir()
        self.assertEqual(self.call(self.wifi, 'up', ok=False), [])

    def test_non_duo_boards_leave_radio_policy_unchanged(self):
        for board in ('rgds', 'rgds-plus', 'unknown'):
            self.write('etc/banana/board', board + '\n')
            self.assertNotIn(OFF, self.call(self.root / 'boot'))
            rows = self.call(self.wifi, 'wlan0', 'CONNECTED')
            self.assertNotIn(OFF, rows)
            self.assertTrue(any(row.startswith(DHCP) for row in rows))


if __name__ == '__main__':
    unittest.main(verbosity=2)
