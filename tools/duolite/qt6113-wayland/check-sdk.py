#!/usr/bin/env python3
"""Fail before compiling a trial if host and target SDKs do not exactly match."""
import argparse,re,subprocess,sys
from pathlib import Path

def run(p,*args):
    return subprocess.check_output([str(p),*args],stderr=subprocess.STDOUT,text=True).strip()
def unique(prefix,subpaths):
    found={p.resolve() for q in subpaths if (p:=prefix/q).is_file()}
    if len(found)!=1 or not next(iter(found)).is_relative_to(prefix.resolve()):
        raise ValueError("missing, ambiguous or foreign SDK tool: "+", ".join(subpaths))
    return next(iter(found))
def vers(text,v):
    return re.search(r"(?<![\d.])"+re.escape(v)+r"(?![\d.])",text) is not None
def check(out,linguist):
    host=out/"host"
    stage=(out/"staging").resolve(strict=True)
    if not stage.is_relative_to(host.resolve()):
        raise ValueError("target staging is outside the dedicated host directory")
    cmake=unique(host,["bin/cmake"])
    v=re.search(r"cmake version (\d+)\.(\d+)\.(\d+)",run(cmake,"--version"))
    if not v or tuple(map(int,v.groups())) < (3,22,0):
        raise ValueError("Qt 6.11.3 needs CMake >=3.22")
    cc=unique(host,["bin/aarch64-buildroot-linux-gnu-g++"])
    if not run(cc,"-dumpmachine").startswith("aarch64-") or not vers(run(cc,"-dumpfullversion"),"14.3.0"):
        raise ValueError("wrong target ABI/compiler; Duo Bootlin GCC 14.3.0 expected")
    for p in (host,stage):
        q=unique(p,["lib/cmake/Qt6/Qt6ConfigVersion.cmake","usr/lib/cmake/Qt6/Qt6ConfigVersion.cmake"])
        if not re.search(r'set\(PACKAGE_VERSION "6\.11\.3"\)',q.read_text()):
            raise ValueError("wrong Qt module version in "+str(q))
    for n in ("moc","rcc","uic")+(("lrelease",) if linguist else ()):
        p=unique(host,["libexec/"+n,"bin/"+n])
        if not vers(run(p,"-version"),"6.11.3"):
            raise ValueError("wrong host tool version for "+n)
    unique(host,["libexec/qtwaylandscanner","bin/qtwaylandscanner"])
    if not (host/"share/buildroot/toolchainfile.cmake").is_file():
        raise ValueError("missing Buildroot toolchain file")
    q=unique(stage,["usr/lib/qt6/plugins/platforms/libqwayland-generic.so","usr/lib/qt6/plugins/platforms/libqwayland.so",
                    "usr/plugins/platforms/libqwayland-generic.so","usr/plugins/platforms/libqwayland.so"])
    with q.open("rb") as f: h=f.read(20)
    if len(h)!=20 or h[:6]!=b"\x7fELF\x02\x01" or int.from_bytes(h[18:20],"little")!=183:
        raise ValueError("QtWayland platform plugin is not little-endian ARM64 ELF")
    return q
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("out",type=Path)
    p.add_argument("--host-linguist",action="store_true")
    a=p.parse_args()
    try: print("DUOLITE_QT6113_SDK_OK metadata only",check(a.out.resolve(),a.host_linguist))
    except (ValueError,OSError,subprocess.CalledProcessError) as e: sys.exit(str(e))
