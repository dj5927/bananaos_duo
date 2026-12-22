"""Duo launch integration smoke; only absolute system paths are remapped."""
from pathlib import Path
import os
import subprocess
import tempfile
import unittest

SOURCE = Path(__file__).resolve().parents[1]
LAUNCH = SOURCE / 'overlay/system/rootfs/usr/libexec/banana/run-retroarch-duolite'
BASE = SOURCE / 'overlay/buildroot/board/duolite/retroarch.cfg'
CONTROLS = SOURCE / 'overlay/system/rootfs/usr/libexec/banana/retroarch-controls-duolite'


class PC98Evdev(unittest.TestCase):
    def test_duo_entrypoint(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            for path in ('bin','run/banana','data','etc/banana','usr/share/banana/duolite/cores','usr/libexec/banana'):
                (root / path).mkdir(parents=True, exist_ok=True)
            launcher = root / 'bin/launch'
            script = LAUNCH.read_text()
            # Mount-like prefix substitution; preserve exactly the shell decisions.
            for old in ('/run/banana','/data','/etc/banana','/usr/share/banana','/usr/libexec/banana'):
                script=script.replace(old,str(root)+old)
            launcher.write_text(script)
            probe = root / 'bin/retroarch'
            probe.write_text('#!/bin/sh\ncat "$BANANA_RA_APPEND_CONFIG" > "$TRACE"\nprintf "%s\\n" "$@" >> "$TRACE"\n')
            probe.chmod(0o755)
            (root / 'usr/libexec/banana/retroarch-controls-duolite').write_text(CONTROLS.read_text())
            self.assertIn('input_driver = "sdl2"',BASE.read_text())
            for system,core,lease,mode,expected in (
                ('pc98','np2kai',True,False,True), ('pc98','kairo98',True,False,True),
                ('pc98','np2kai',False,False,False), ('dos','dosbox_pure',True,False,False),
                ('snes','snes9x',True,False,False), ('pc98','',False,True,False),
            ):
                with self.subTest(system=system,core=core,lease=lease,mode=mode):
                    trace=root/'trace'
                    env=dict(os.environ,BANANA_SYSTEM=system,TRACE=str(trace),PATH=str(root/'bin')+':'+os.environ['PATH'])
                    for key in ('BANANA_DRM_LEASE_FD','BANANA_RA_OUT','BANANA_RA_CMD'):
                        env.pop(key,None)
                    fifo=root/'run/banana/test.cmd'
                    if lease:
                        if not fifo.exists():
                            os.mkfifo(fifo,0o600)
                        env.update(BANANA_DRM_LEASE_FD='12',BANANA_RA_CMD=str(fifo))
                    args=['--menu'] if mode else ['/usr/lib/libretro/'+core+'_libretro.so','/test/rom.hdi']
                    proc=subprocess.run(['sh',str(launcher),*args],env=env,check=True,capture_output=True,timeout=5)
                    result=trace.read_text()
                    self.assertEqual('input_driver = "udev"' in result,expected,proc.stderr)
                    self.assertEqual('input_joypad_driver = "sdl2"' in result,expected,proc.stderr)
                    self.assertIn('stdin_cmd_enable = "true"',result)
                    self.assertIn(args[0],result)


if __name__ == '__main__':
    unittest.main()
