import subprocess, tempfile, sys
from pathlib import Path
script=Path(__file__).with_name("check-sdk.py")
with tempfile.TemporaryDirectory() as td:
    o=Path(td)
    h=o/"host"; target=h/"sysroot"; target.mkdir(parents=True)
    (o/"staging").symlink_to(target)
    def w(p,x,cmd=False):
        p.parent.mkdir(parents=True,exist_ok=True)
        if cmd:
            p.write_text("#!/bin/sh\n"+ x); p.chmod(0o755)
        else:
            if isinstance(x,bytes): p.write_bytes(x)
            else: p.write_text(x)
        return p
    w(h/"bin/cmake","echo cmake version 4.2.3\n",True)
    w(h/"bin/aarch64-buildroot-linux-gnu-g++","case \"$1\" in -dumpmachine) echo aarch64-buildroot-linux-gnu;; *) echo 14.3.0;; esac\n",True)
    for n in ("moc","rcc","uic","qtwaylandscanner"):
        w(h/f"libexec/{n}","echo 'Qt tool 6.11.3'\n",True)
    w(h/"lib/cmake/Qt6/Qt6ConfigVersion.cmake",'set(PACKAGE_VERSION "6.11.3")\n')
    cv=w(target/"usr/lib/cmake/Qt6/Qt6ConfigVersion.cmake",'set(PACKAGE_VERSION "6.11.3")\n')
    w(h/"share/buildroot/toolchainfile.cmake","fixture")
    elf=b"\x7fELF\x02\x01"+b"\0"*12+b"\xb7\0"
    q=w(target/"usr/lib/qt6/plugins/platforms/libqwayland-generic.so",elf)
    def check(ok,*args):
        result=subprocess.run([sys.executable,str(script),str(o),*args],text=True,capture_output=True)
        assert (result.returncode==0)==ok,result
    check(True)
    check(False,"--host-linguist")
    w(h/"bin/lrelease","echo 'lrelease version 6.11.3'\n",True)
    check(True,"--host-linguist")
    cv.write_text('set(PACKAGE_VERSION "6.9.1")\n')
    check(False)
    cv.write_text('set(PACKAGE_VERSION "6.11.3")\n')
    q.write_bytes(elf[:-2]+b"\x3e\0")
    check(False)
    q.write_bytes(elf)
    w(h/"bin/cmake","echo cmake version 3.21.6\n",True)
    check(False)
print("PASS six SDK metadata acceptance/denial cases (fixtures, not Qt runtime)")
