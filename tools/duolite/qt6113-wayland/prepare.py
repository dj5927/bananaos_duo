#!/usr/bin/env python3
"""Stage a private Qt 6.11.3 overlay; no package build or source download."""
import argparse, hashlib, os, re, shutil, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
QT = "6.11.3"
OLD = "6.9.1"
PINNED = {
    "qt6.mk": "f47b14d8d43b78e83e4b17a9277c8f816c054ecdd6f8d2c68ba4414b78bf371b",
    "qt6base/qt6base.hash": "b3f0277a04da00eec0a12dbd184720a2f8c83aef4ebf8f478e4d331b9a8a20d9",
    "qt6wayland/qt6wayland.hash": "5c834ba7d65a912b640495bcc7445e5bfdcf95b4ffe953f5030496bd81623f97",
    "qt6base/qt6base.mk": "a15b06d218dec6cf02e0ea8cca6f77a7ddba9aec3e09fd1f87971e0f027a729f",
    "qt6wayland/qt6wayland.mk": "4e69a642a57e7975f24b058124691f24f09d9b67baf80f0b2e71dbc16fe2195e",
}
MODULES = {"qtbase": "qt6base", "qtwayland": "qt6wayland", "qttools": "qt6tools"}

def readhashes():
    rows = (HERE/"qt-6.11.3.hashes").read_text().splitlines()
    x = {}
    for line in rows:
        if not line or line.startswith("#"): continue
        v, name = line.split()
        module = name.removesuffix(f"-everywhere-src-{QT}.tar.xz")
        if module not in MODULES or module in x or not re.fullmatch("[a-f0-9]{64}",v):
            raise ValueError("invalid module hash manifest")
        x[module] = v
    if x.keys()!=MODULES.keys(): raise ValueError("incomplete module hashes")
    return x

def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("prepared",type=Path)
    cli.add_argument("work",type=Path)
    cli.add_argument("--host-linguist",action="store_true")
    a = cli.parse_args()
    prepared = a.prepared.resolve(strict=True)
    work = a.work.resolve()
    br = prepared/".buildroot"
    external = prepared/"buildroot"
    q = br/"package/qt6"
    if work.exists() or prepared in work.parents or work == prepared:
        raise ValueError("use a fresh QA directory outside the prepared tree")
    if "export BR2_VERSION := 2026.02.3" not in (br/"Makefile").read_text():
        raise ValueError("expected exact Buildroot 2026.02.3")
    for n,d in PINNED.items():
        if hashlib.sha256((q/n).read_bytes()).hexdigest()!=d:
            raise ValueError("Buildroot recipe digest mismatch: "+n)
    hashes = readhashes()
    work.mkdir(parents=False)
    copy = work/"br"
    # Prefer CoW when supported; source and output always remain independent.
    subprocess.run(["cp","-a","--reflink=auto","--",str(br),str(copy)],check=True)
    cq = copy/"package/qt6"
    p = cq/"qt6.mk"
    p.write_text(p.read_text().replace("QT6_VERSION_MAJOR = 6.9","QT6_VERSION_MAJOR = 6.11")
                              .replace("QT6_VERSION = $(QT6_VERSION_MAJOR).1","QT6_VERSION = $(QT6_VERSION_MAJOR).3"))
    for mod, pkg in MODULES.items():
        name = f"{mod}-everywhere-src-{QT}.tar.xz"
        p = cq/pkg/(pkg+".hash")
        old = p.read_text().splitlines()
        src = [i for i,x in enumerate(old) if x.endswith(f"{mod}-everywhere-src-{OLD}.tar.xz")]
        if src!=[1] or not old[0].startswith("# Hash from:"):
            raise ValueError("cannot update source row in "+pkg)
        old[:2] = [f"# Hash from: https://download.qt.io/archive/qt/6.11/{QT}/submodules/{name}.sha256",
                   f"sha256  {hashes[mod]}  {name}"]
        p.write_text("\n".join(old)+"\n")  # existing license checks retained
    cfg = work/"duolite-qt6113.defconfig"
    cfg.write_bytes((external/"configs/banana_duolite_defconfig").read_bytes()+b"\n"+
                    (HERE/"duolite-qt6-wayland.fragment").read_bytes())
    if a.host_linguist:
        with cfg.open("a") as f:
            f.write("BR2_PACKAGE_HOST_QT6TOOLS=y\nBR2_PACKAGE_HOST_QT6TOOLS_LINGUIST_TOOLS=y\n")
    # No inherited MAKEFLAGS can turn defconfig/show-info into work on another tree.
    env = {k:v for k,v in os.environ.items() if k not in ("MAKEFLAGS","MFLAGS","GNUMAKEFLAGS")}
    b = ["make","-C",str(copy),"BR2_EXTERNAL="+str(external),"O="+str(work/"out")]
    subprocess.run(b+["BR2_DEFCONFIG="+str(cfg),"defconfig"],env=env,check=True)
    def grab(args):
        return subprocess.check_output(b+["--no-print-directory","-s"]+args,env=env,text=True)
    cfgtext = (work/"out"/".config").read_text().splitlines()
    flags = ["QT6BASE","QT6BASE_OPENGL_ES2","QT6WAYLAND","MESA3D_ADRENO","WESTON_DEFAULT_HEADLESS","WESTON_SHELL_KIOSK"]
    if a.host_linguist: flags += ["HOST_QT6TOOLS","HOST_QT6TOOLS_LINGUIST_TOOLS"]
    if any("BR2_PACKAGE_"+x+"=y" not in cfgtext for x in flags):
        raise ValueError("expected Wayland/Adreno/host tool Kconfig selection missing")
    forbidden = ["QT6BASE_SQL","QT6BASE_EGLFS","QT6BASE_XCB","QT6WAYLAND_COMPOSITOR",
                 "QT6MULTIMEDIA","QT6DECLARATIVE","QT6TOOLS","WESTON_DRM","WESTON_XWAYLAND"]
    if any("BR2_PACKAGE_"+x+"=y" in cfgtext for x in forbidden):
        raise ValueError("unexpected Qt or compositor runtime selected")
    selected = ["QT6BASE","HOST_QT6BASE","QT6WAYLAND","HOST_QT6WAYLAND"]
    if a.host_linguist: selected.append("HOST_QT6TOOLS")
    meta=[p+suffix for p in selected for suffix in ("_VERSION","_DEPENDENCIES","_CONF_OPTS")]
    meta+=["QT6BASE_SOURCE","QT6BASE_SITE","QT6WAYLAND_SOURCE","QT6WAYLAND_SITE","QT6TOOLS_SOURCE","CMAKE_VERSION"]
    flagsout=grab(["printvars","VARS="+" ".join(meta)])
    flagsd=dict(line.split("=",1) for line in flagsout.splitlines() if "=" in line)
    notes=[]
    for p in selected:
        if flagsd.get(p+"_VERSION")!=QT: raise ValueError("version mismatch: "+p)
        notes.append(p+" "+QT+" deps="+flagsd.get(p+"_DEPENDENCIES",""))
    if any(not {dep}.issubset(set(flagsd[package+"_DEPENDENCIES"].split())) for package,dep in
           [("QT6BASE","host-qt6base"),("QT6WAYLAND","host-qt6wayland"),("HOST_QT6WAYLAND","host-qt6base")]):
        raise ValueError("matching host tooling missing")
    for name, module in (("QT6BASE","qtbase"),("QT6WAYLAND","qtwayland")):
        if flagsd.get(name+"_SOURCE")!=f"{module}-everywhere-src-{QT}.tar.xz" or flagsd.get(name+"_SITE")!=f"https://download.qt.io/archive/qt/6.11/{QT}/submodules":
            raise ValueError("wrong official source recipe")
        if "-DQT_HOST_PATH=" not in flagsd.get(name+"_CONF_OPTS",""):
            raise ValueError("missing build-specific host tool prefix")
    if tuple(map(int,flagsd["CMAKE_VERSION"].split("."))) < (3,22,0):
        raise ValueError("Buildroot host CMake <3.22")
    (work/"RECIPE.txt").write_text("\n".join(notes)+"\n"+flagsout)
    print("DUOLITE_QT6113_METADATA_OK (Kconfig and package metadata only)")
    print("\n".join(notes))

if __name__=="__main__":
    try: main()
    except (ValueError,OSError,subprocess.CalledProcessError) as e:
        sys.exit(str(e))
