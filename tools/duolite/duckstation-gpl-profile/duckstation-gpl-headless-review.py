#!/usr/bin/env python3
"""DuckStation GPL trial launcher (review only, not registered in BananaOS)."""
import argparse
from dataclasses import dataclass
from hashlib import sha256
import os
from pathlib import Path
import stat
import subprocess
import tempfile
import time

SOURCE = "aa955b8ae28314ae061613f0ddf13183a98aca03"
BANANA_BASE = "2cabe0cdd7d4c7372960a8542e97284b9feccabb"
ALLOWED_QT = ("6.9.1", "6.11.3") # candidate versions; not binary support claims
PROFILE = "duckstation-gpl-" + SOURCE[:7]
SOCKET = "wayland-duo-smoke"
# Intentionally unapproved until native Qt + Weston + executable hashes and
# hermetic review workspace have been reviewed together. Do not accept JSON,
# env, untrusted executable, SHA string, or --force as an authorization.
REVIEWED = None

class Blocked(ValueError):
    pass

@dataclass(frozen=True)
class Seal:
    source: str
    qt: str
    executable_sha: str
    sandbox_sha: str
    weston_sha: str
    permit_headless_only: bool

def require(ok, msg):
    if not ok:
        raise Blocked(msg)

def path(path, mode, owner=None):
    p=Path(path)
    require(p.is_absolute() and p.resolve(strict=True)==p, "Non-canonical path or symlink")
    st=p.lstat()
    require(mode(st.st_mode), "Incorrect input file type")
    require(owner is None or owner==st.st_uid, "Incorrect input owner")
    return p

def checked_profile(root, uid):
    """Reject preexisting links, special files, foreign owners and alternate devices."""
    device=root.lstat().st_dev
    pending=[(root,0)]
    total=0
    while pending:
        directory, depth=pending.pop()
        require(depth<12,"Profile nesting cap")
        with os.scandir(directory) as entries:
            for entry in entries:
                total+=1
                require(total<=8192,"Profile entry cap")
                st=entry.stat(follow_symlinks=False)
                require(st.st_dev==device and st.st_uid==uid and not st.st_mode & 0o022,
                        "Profile contains foreign or shared entries")
                if stat.S_ISDIR(st.st_mode):
                    pending.append((entry.path,depth+1))
                else:
                    require(stat.S_ISREG(st.st_mode) and st.st_nlink==1,
                            "Profile contains links or special files")


def digest(p):
    with p.open("rb") as f:
        first=f.read(20)
        h=sha256(first)
        for b in iter(lambda:f.read(1024**2),b""):
            h.update(b)
        return first,h.hexdigest()

def preflight(seal, sandbox, app, weston, private, rom, bios, environ):
    require(seal is not None and seal.source==SOURCE and seal.qt in ALLOWED_QT
            and seal.permit_headless_only is True,"GPL runtime / Qt / sandbox qualification unavailable")
    require(not {"BANANA_DRM_LEASE_FD","WAYLAND_SOCKET","DISPLAY","WAYLAND_DISPLAY"} & environ.keys(),
            "Refuse live display session or inherited lease/socket")
    uid=os.getuid()
    require(uid!=0,"Use a dedicated non-root QA account")
    private=path(private, stat.S_ISDIR,uid)
    require((private.stat().st_mode & 0o777)==0o700, "QA directory must be private")
    profile=path(private/PROFILE,stat.S_ISDIR,uid)
    require((profile.stat().st_mode & 0o777)==0o700, "Profile must be private")
    checked_profile(profile,uid)
    app=path(app,stat.S_ISREG)
    require(not private.is_relative_to(app.parent) and not app.is_relative_to(private),
            "Profile and app payload must reside in separate QA trees")
    rom=path(rom,stat.S_ISREG)
    require(rom.suffix.lower() in {".chd",".iso",".pbp"}, "Use one self-contained QA disc image")
    bios=path(bios,stat.S_ISREG)
    require(bios.stat().st_size==524288,"Expected a single 512 KiB retail BIOS supplied by owner")
    sandbox=path(sandbox,stat.S_ISREG)
    weston=path(weston,stat.S_ISREG)
    for p,sig in ((app,seal.executable_sha),(sandbox,seal.sandbox_sha),(weston,seal.weston_sha)):
        header, check=digest(p)
        require(check==sig and header[:6]==b"\x7fELF\x02\x01" and header[18:20]==b"\xb7\x00"
                and os.access(p,os.X_OK), "Pinned AArch64 executable required")
    for f in ("settings.ini","portable.txt"):
        require(not (app.parent/f).exists() and not (app.parent/f).is_symlink(), "Foreign portable profile")
    resources=path(app.parent/"resources",stat.S_ISDIR)
    translations=path(app.parent/"translations",stat.S_ISDIR)
    return sandbox,app,weston,profile,rom,bios,resources,translations

def jail(sandbox):
    argv=[str(sandbox),"--unshare-all","--die-with-parent","--new-session",
          "--clearenv","--cap-drop","ALL","--ro-bind","/usr","/usr","--proc","/proc","--dev","/dev",
          "--tmpfs","/tmp"]
    for p in (Path("/lib"),Path("/lib64")):
        if p.is_symlink():
            target=os.readlink(p)
            require(target in {"usr/lib","usr/lib64","/usr/lib","/usr/lib64"}, "Unexpected linker topology")
            argv.extend(("--symlink",target,str(p)))
        elif p.exists():
            argv.extend(("--ro-bind",str(p),str(p)))
    return argv

def launch(seal, sandbox, app, weston, private, rom, bios, environ):
    sandbox,app,weston,profile,rom,bios,resources,translations=preflight(
        seal,sandbox,app,weston,private,rom,bios,environ)
    # No external Wayland endpoint can be passed; this launcher starts and
    # owns Weston in its own sandbox on a newly allocated private socket.
    with tempfile.TemporaryDirectory(prefix="duo-duckstation-headless-",dir=private) as name:
        runtime=Path(name)
        host_env={"PATH":"/usr/bin:/bin","LC_ALL":"C"}
        common=["--setenv","HOME","/tmp","--setenv","XDG_RUNTIME_DIR","/run/duck"]
        seat=jail(sandbox)+["--bind",str(runtime),"/run/duck",
             "--ro-bind",str(weston),"/qa-weston"]+common+[
             "--","/qa-weston","--backend=headless","--renderer=pixman",
             "--shell=kiosk-shell.so","--no-config","--socket="+SOCKET]
        compositor=subprocess.Popen(seat,env=host_env,stdin=subprocess.DEVNULL)
        try:
            deadline=time.monotonic()+5
            while not (runtime/SOCKET).exists():
                require(compositor.poll() is None and time.monotonic()<deadline,
                        "Pinned headless compositor did not start")
                time.sleep(0.05)
            wayland=path(runtime/SOCKET,stat.S_ISSOCK,os.getuid())
            require(compositor.poll() is None,"Headless compositor exited")
            game=jail(sandbox)+["--dir","/run/duck","--dir","/app",
          "--dir","/home","--dir","/media","--dir","/profile",
          "--ro-bind",str(app),"/app/duckstation-qt",
          "--ro-bind",str(resources),"/app/resources",
          "--ro-bind",str(translations),"/app/translations",
          "--ro-bind",str(wayland),"/run/duck/"+SOCKET,
          "--ro-bind",str(rom),"/media/test"+rom.suffix.lower(),
          "--bind",str(profile),"/profile/duckstation",
          "--ro-bind",str(bios),"/profile/duckstation/bios/owner-test.bin",
          "--setenv","PATH","/usr/bin",
          "--setenv","HOME","/home",
          "--setenv","XDG_CONFIG_HOME","/profile",
          "--setenv","XDG_RUNTIME_DIR","/run/duck",
          "--setenv","XDG_CACHE_HOME","/tmp",
          "--setenv","WAYLAND_DISPLAY",SOCKET,
          "--setenv","QT_QPA_PLATFORM","wayland",
          "--","/app/duckstation-qt","-nogui","-batch","--","/media/test"+rom.suffix.lower()]
            # The real stdout/stderr remain visible, unlike the donor script.
            return subprocess.run(game,env=host_env,stdin=subprocess.DEVNULL,
                                  timeout=30,check=False).returncode
        finally:
            if compositor.poll() is None:
                compositor.terminate()
                try:
                    compositor.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    compositor.kill()
                    compositor.wait()

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("sandbox","app","weston","private","rom","bios"):
        p.add_argument("--"+name,required=True,type=Path)
    a=p.parse_args()
    try:
        raise SystemExit(launch(REVIEWED,**vars(a),environ=os.environ))
    except (Blocked,OSError,subprocess.TimeoutExpired) as e:
        p.exit(78,"DuckStation trial blocked:\x20"+(str(e) if isinstance(e,Blocked) else "invalid review inputs")+"\n")

if __name__=="__main__":
    main()
