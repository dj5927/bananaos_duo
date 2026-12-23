#!/usr/bin/env python3
"""Duo game menu session dispatch and optional real BananaFront FIFO smoke."""
import argparse
import os
from pathlib import Path
import select
import subprocess
import tempfile
import time

ROOT = Path(__file__).resolve().parent.parent
ROUTES = r'''
#include "duo-game-menu.h"
#include <cassert>
#include <cstring>
using banana::DuoGameMenu;
int main() {
    DuoGameMenu bf(true);
    // Physical X is owned by BananaFront before and after its handshake.
    assert(!bf.physical());
    bf.request(10);  // lower-screen touch can precede frontend readiness
    bf.request(11);  // repeated touch must coalesce, not extend the deadline
    assert(bf.take(20) == DuoGameMenu::Wait);
    assert(bf.route("BANANA_DUO_MENU_ROUTE BANANAFRONT"));
    assert(!bf.physical());
    assert(!bf.frontendRequest("BANANA_DUO_MENU_REQUEST"));
    assert(bf.take(30) == DuoGameMenu::OpenBananaFront);
    assert(bf.take(40) == DuoGameMenu::Wait);
    assert(!strcmp(DuoGameMenu::openCommand, "BANANA_DUO_MENU_OPEN\n"));

    // New session: no saved preference or previous frontend can choose it.
    DuoGameMenu ra(true);
    assert(ra.take(50) == DuoGameMenu::Wait && !ra.physical());
    assert(!ra.route("fake BANANA_DUO_MENU_ROUTE RETROARCH"));
    assert(ra.route("BANANA_DUO_MENU_ROUTE RETROARCH"));
    assert(ra.physical() && ra.frontendRequest("BANANA_DUO_MENU_REQUEST"));
    ra.request(50);  // physical F + X (or touch)
    ra.request(51);  // any duplicate in the same dispatch loop is ignored
    assert(ra.take(52) == DuoGameMenu::OpenRetroArchHost);
    assert(ra.take(53) == DuoGameMenu::Wait);
    ra.request(54);  // remapped shoulder button's RA pipe reply uses same host
    assert(ra.take(55) == DuoGameMenu::OpenRetroArchHost);
    assert(ra.route("BANANA_DUO_MENU_ROUTE BANANAFRONT"));
    assert(!ra.physical());
    ra.request(56);
    assert(ra.take(57) == DuoGameMenu::Unavailable);

    DuoGameMenu starting(true);
    starting.request(0);
    starting.request(999);
    assert(starting.take(999) == DuoGameMenu::Wait);
    assert(starting.take(1001) == DuoGameMenu::Unavailable);
    assert(starting.take(1002) == DuoGameMenu::Wait);

    DuoGameMenu native(false);
    assert(!native.route("BANANA_DUO_MENU_ROUTE BANANAFRONT"));
    native.request(0);
    assert(!native.physical() && native.take(1005) == DuoGameMenu::Wait);
}
'''

def run_route(t):
    source=t/'routes.cpp'; source.write_text(ROUTES)
    executable=t/'routes'
    subprocess.run([os.environ.get("CXX", "c++"), "-std=c++17", "-Wall", "-Wextra", "-Werror",
        "-I"+str(ROOT/"overlay/ui/src"), str(source), "-o", str(executable)], check=True)
    subprocess.run([str(executable)], check=True)
    print("PASS: per-launch route, physical ownership, touch coalescing, timeout/no fallback, standalone")


def run_bf(t, checkout, fonts):
    binary=checkout/'build/host/bananafront'
    core=checkout/'build/host/testcore.so'
    assert binary.is_file() and core.is_file()
    command=t/'command.fifo'; reply=t/'reply.fifo'; canvas=t/'canvas.ppm'
    rom=t/'menu-test.tst'; rom.write_bytes(b'test core only')
    os.mkfifo(command); os.mkfifo(reply)
    fdin=os.open(command, os.O_RDWR | os.O_NONBLOCK)
    fdout=os.open(reply, os.O_RDWR | os.O_NONBLOCK)
    env={**os.environ,"HOME":str(t),"ASAN_OPTIONS":"detect_leaks=0","BANANA_DUO_MENU_HOST":"1",
        "BANANAFRONT_MENU_FONT":str(fonts/'PixelifySans-Medium.ttf'),
        "BANANAFRONT_MENU_FONT_REG":str(fonts/'PixelifySans-Regular.ttf'),
        "BANANAFRONT_NULL_CANVAS":str(canvas),"BANANAFRONT_FLOOR":"0","BANANAFRONT_CPUGOV":"0"}
    err=t/'bf.log'
    fdargs=[str(binary),"--system","megadrive","--saves",str(t/'saves'),"--states",str(t/'states'),
       "--shots",str(t/'shots'),"--bios",str(t/'bios'),"--config",str(t/'config'),str(core),str(rom)]
    with err.open("wb") as report:
        p=subprocess.Popen(fdargs, stdin=fdin, stdout=fdout, stderr=report, cwd=t, env=env)
        def until(test,timeout=5):
            limit=time.monotonic()+timeout
            while time.monotonic()<limit and p.poll() is None:
                if test(): return
                time.sleep(0.01)
            raise AssertionError(err.read_text(errors="replace")[-4000:])
        def send(*commands):
            os.write(fdin, ("".join(x+"\n" for x in commands)).encode())
        try:
            received=bytearray()
            def announce():
                if select.select([fdout],[],[],0)[0]:
                    received.extend(os.read(fdout,4096))
                return b"BANANA_DUO_MENU_ROUTE BANANAFRONT\n" in received
            until(announce)
            send("BANANA_DUO_MENU_OPEN","BANANA_DUO_MENU_OPEN")
            until(lambda: canvas.exists() and canvas.stat().st_size >= 640*480*3)
            canvas.unlink()
            # If it was toggled shut by the duplicate, this first deliberate
            # MENU_TOGGLE opens it and creates a canvas instead of closing it.
            send("BANANA_DUO_MENU_OPEN")
            time.sleep(.55)
            assert not canvas.exists(), "idempotent open redrew/reopened an already-open menu"
            send("MENU_TOGGLE")
            time.sleep(.45)
            assert not canvas.exists(), "native closing toggle toggled in the wrong direction"
            send("BANANA_DUO_MENU_OPEN")
            until(lambda: canvas.exists() and canvas.stat().st_size >= 640*480*3)
            send("QUIT")
            assert p.wait(5)==0
            log=err.read_text(errors="replace")
            assert "command not known: BANANA_DUO_MENU_OPEN" not in log
            assert "[menu]" in log and "frames shown" in log
            print("PASS: patched BananaFront real command FIFO -> native menu render -> duplicate ignored -> close -> reopen -> quit")
        finally:
            if p.poll() is None:
                p.kill()
                p.wait()
            os.close(fdin); os.close(fdout)


if __name__ == "__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument('--bananafront',type=Path,help="optional exact patched host build with testcore.so")
    parser.add_argument('--fonts',type=Path,default=(ROOT/'build/source/ui/assets/rnds/fonts').resolve())
    args=parser.parse_args()
    with tempfile.TemporaryDirectory(prefix='duo-game-menu-') as td:
        t=Path(td)
        run_route(t)
        if args.bananafront:
            run_bf(t,args.bananafront.resolve(),args.fonts.resolve())

