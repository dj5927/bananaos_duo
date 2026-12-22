#!/usr/bin/env python3
"""Optional ROM-free software-only probe of exact donor's public guest test."""
import os
from pathlib import Path
import re
import subprocess
import sys
import time
root,binary,asm,scratch=map(lambda x:Path(x).resolve(),sys.argv[1:5])
scratch.mkdir()
(scratch/"home").mkdir(); (scratch/"saves").mkdir()
sector=scratch/"boot.bin"
subprocess.run(["nasm","-f","bin","-o",sector,asm],check=True)
boot=sector.read_bytes()
assert len(boot)==512 and boot[-2:]==b"\x55\xaa"
assert int.from_bytes(boot[11:13],"little")==512 and int.from_bytes(boot[19:21],"little")==2880
disk=scratch/"guest.hdm"
with disk.open("wb") as f:
    f.write(boot); f.truncate(512*2880)
fifo=scratch/"command"; os.mkfifo(fifo,0o600)
fd=os.open(fifo,os.O_RDWR|os.O_NONBLOCK); fake=os.open(os.devnull,os.O_RDONLY)
try:
    # Only the documented mock direct-input fixture uses this fd; SDL dummy never claims a display.
    env=dict(PATH=os.environ["PATH"], HOME=str(scratch/"home"), SDL_VIDEODRIVER="dummy",
             SDL_AUDIODRIVER="dummy", SDL_RENDER_DRIVER="software", BANANA_KYUHACHI_DIRECT="1",
             BANANA_KYUHACHI_PANEL="1", BANANA_DRM_LEASE_FD=str(fake), BANANA_RA_CMD=str(fifo),
             BANANA_KYUHACHI_HOME=str(scratch/"home"), LD_BIND_NOW="1")
    argv=["qemu-aarch64-static","-cpu","cortex-a72","-L",root,root/"lib/ld-linux-aarch64.so.1",
          "--inhibit-cache","--library-path",f"{root}/usr/lib:{root}/lib",binary,
          "--gamefile",disk,"--out",scratch,"--savedir",scratch/"saves","--winsize","640x480",
          "--windowed","--sec","24","--trace21","--watch","777","--kbbtn","0","--ovbtn","0","--vpad","0"]
    log=scratch/"kyuhachi_log.txt"
    with (scratch/"console.log").open("w") as output:
        child=subprocess.Popen(argv,cwd=scratch,env=env,pass_fds=(fake,),stdout=output,stderr=subprocess.STDOUT)
        def require(check,secs):
            deadline=time.monotonic()+secs
            while time.monotonic()<deadline and child.poll() is None:
                if check(log.read_text(errors="replace") if log.exists() else ""): return
                time.sleep(.05)
            raise RuntimeError("Public guest test did not show expected trace; no playability claim")
        try:
            require(lambda s:"boot: CS:IP=" in s,16)
            os.write(fd,b"PANEL_INPUT 1 30 1\nPANEL_INPUT 2 0 7\nPANEL_INPUT 1 272 1\n")
            time.sleep(.25)
            os.write(fd,b"PANEL_INPUT 1 30 0\nPANEL_INPUT 1 272 0\n")
            require(lambda s:any(int(m,16)&15==15 for m in re.findall(
                r"tr21 watch: .* DS:0777=([0-9a-f]{2})",s)),7)
            os.write(fd,b"QUIT\n"); assert child.wait(timeout=8)==0
            print("PASS public synthetic guest: keyboard press/release, mouse motion/left click, clean Quit")
        finally:
            if child.poll() is None:
                child.terminate()
                try: child.wait(timeout=2)
                except subprocess.TimeoutExpired: child.kill(); child.wait()
finally:
    os.close(fd); os.close(fake)
