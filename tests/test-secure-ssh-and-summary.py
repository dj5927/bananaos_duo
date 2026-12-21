#!/usr/bin/env python3
"""Rehearse the shipped SSH wrapper and redacted report against fixtures."""
import os
from pathlib import Path
import subprocess
import tempfile

PROJECT = Path(__file__).resolve().parents[1]
SOURCE = PROJECT / 'build/source'
BOARD = SOURCE / 'buildroot/board/duolite/rootfs'
SSH = SOURCE / 'system/rootfs/usr/libexec/banana/ssh'
SUMMARY = BOARD / 'usr/libexec/banana/duolite-support-summary'

with tempfile.TemporaryDirectory(prefix='duo-ssh-test-') as td:
    home = Path(td)
    env = dict(os.environ, PATH=f'{home}/bin:{os.environ["PATH"]}',
               DAEMON_LOG=str(home/'calls'))
    for sub in ('bin','data/banana/ssh','run/banana','dev','proc',
                'sys/class/net/wlan0','sys/class/drm/card0-DSI-1',
                'sys/class/drm/card0-DP-1','etc/banana'):
        (home/sub).mkdir(parents=True, exist_ok=True)
    def write(p, s, executable=False):
        dest = home / p
        dest.write_text(s)
        if executable:
            dest.chmod(0o755)

    write('bin/dropbearkey', """#!/bin/sh
printf 'create %s\\n' "$*" >> "$DAEMON_LOG"
test "$3" = -f
printf fixture-host-key > "$4"
""", True)
    write('bin/dropbear', """#!/bin/sh
printf 'daemon %s\\n' "$*" >> "$DAEMON_LOG"
test "$1" = -s
""", True)
    write('bin/pidof', '#!/bin/sh\nexit 1\n', True)
    # The wrapper checks the parent path as well as its SSH subdirectory.
    # Redirect both so a host without /data (CI) uses only the fixture.
    write('ssh.sh', SSH.read_text().replace('/data/banana', str(home/'data/banana'))
          .replace('/run/banana', str(home/'run/banana')))

    def ssh(arg, expected=0):
        result = subprocess.run(['sh', str(home/'ssh.sh'), arg], env=env, capture_output=True, text=True)
        assert result.returncode == expected, (arg, result.returncode, result.stdout, result.stderr)
        return result

    ssh('up', expected=1)
    assert not (home/'calls').exists()
    write('data/banana/ssh/authorized_keys', '# comment only\nssh-ed25519 !!invalid!!\n')
    ssh('up', expected=1)
    assert not (home/'calls').exists()
    # Syntactic key fixture; the Dropbear integration exercises real authentication.
    key = 'ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAICWczgo729k001 pretend-public-key\n'
    write('data/banana/ssh/authorized_keys', key)
    ssh('up')
    lines = (home/'calls').read_text().splitlines()
    assert len(lines) == 2 and lines[1].startswith('daemon -s -G root -T 5 -r ')
    assert (home/'run/banana/ssh/authorized_keys').read_text() == key
    assert (home/'run/banana/ssh/authorized_keys').stat().st_mode & 0o777 == 0o600
    ssh('down')
    assert not (home/'run/banana/dropbear.pid').exists()
    assert (home/'data/banana/ssh/authorized_keys').read_text() == key
    ssh('up')
    assert len((home/'calls').read_text().splitlines()) == 3
    assert not (home/'run/banana/ssh/authorized_keys.XXXXXX').exists()

    write('etc/banana/version','0.1.0-alpha.fixture\n')
    write('run/banana/slot','b\n')
    write('proc/uptime','20.12 81.04\n')
    write('proc/mounts','/dev/fixture /data exfat rw,noatime 0 0\n')
    write('sys/class/net/wlan0/operstate','up\n')
    write('sys/class/drm/card0-DSI-1/status','connected\n')
    write('sys/class/drm/card0-DP-1/status','disconnected\n')
    write('data/banana/wifi.conf','SSID=this-must-not-leak Password=secret\n')
    write('run/banana/messages','secret log 192.0.2.5 mac=02:01:02:03:04:05\n')
    s = SUMMARY.read_text().replace('L=/data/banana/logs', f'L={home}/data/banana/logs')
    for dest in ('/etc/banana/version','/proc/uptime','/run/banana/slot',
                 '/proc/mounts','/sys/class/net/wlan0/operstate','/sys/class/drm/'):
        s = s.replace(dest, str(home) + dest)
    write('summary.sh', s)
    subprocess.run(['sh', str(home/'summary.sh')], check=True, env=env)
    output = (home/'data/banana/logs/support-summary.txt').read_text()
    required = ('firmware_version=0.1.0-alpha.fixture','boot_slot=b','data_filesystem=exfat',
                'data_mode=rw','wifi_link=up','ssh_running=no','display_DSI-1=connected',
                'display_DP-1=disconnected')
    assert all(line in output.splitlines() for line in required), output
    assert not any(s in output for s in ('secret','SSID','192.0.2.5','02:01:02','pretend-public-key')), output

print('PASS: SSH off/no-key safety, private key-file mode, public-key-only args, host identity reuse, redacted report')
