#!/usr/bin/env python3
"""Audit a regular Duo Lite SquashFS file; never mount or run its contents."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess

from verify_board_vectors import regular

BANANA="usr/libexec/banana/"
BLOCK_EXACT={"media-layout","boot-guard","rgds-imu"}
BLOCK_PREFIX=("emmc-","sd-format")
CLASSIFIED_PATHS=("firstboot","data-layout","sd2","update-duolite-boot","duolite-audio","wifi")

def blocked(path):
    if not path.startswith(BANANA):return False
    leaf=path.removeprefix(BANANA).split("/",1)[0]
    return leaf in BLOCK_EXACT or leaf.startswith(BLOCK_PREFIX)

def list_paths(unsquash,path):
    # -ll is a listing only. Known format includes names and symlink targets.
    got=subprocess.run([str(unsquash),"-ll",str(path)],check=True,
                       capture_output=True,timeout=30)
    if len(got.stdout)>16<<20:
        raise ValueError("rootfs listing unexpectedly large")
    out=set()
    for line in got.stdout.decode("utf-8",errors="strict").splitlines():
        if "squashfs-root/" in line:
            tail=line.split("squashfs-root/",1)[1]
            out.add(tail.split(" -> ",1)[0])
    if not out:raise ValueError("No paths in regular rootfs listing")
    return out

def load_hashes(path):
    out={}
    for line in regular(path).read_text().splitlines():
        sha,p=line.split("  ",1)
        if not re.fullmatch(r"[0-9a-f]{64}",sha) or p.startswith("/") or any(
                word in (".","..","") for word in p.split("/")) or p in out:
            raise ValueError("invalid known rootfs hash row")
        out[p]=sha
    return out

def audit(unsquash,image,expected=None):
    image=regular(image)
    paths=list_paths(unsquash,image)
    violations=sorted(f"forbidden:{p}" for p in paths if blocked(p))
    checked=0
    for p,sha in (expected or {}).items():
        checked+=1
        if p not in paths:
            violations.append(f"missing:{p}")
            continue
        data=subprocess.run([str(unsquash),"-cat",str(image),p],check=True,
                            capture_output=True,timeout=30).stdout
        if hashlib.sha256(data).hexdigest()!=sha:
            violations.append(f"hash-drift:{p}")
    return {"contentsReadOnly":True,"passed":not violations,
            "protectedFileCount":checked,"violations":violations}

if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--unsquashfs",type=Path,required=True)
    cli.add_argument("--rootfs",type=Path,required=True)
    cli.add_argument("--expected",type=Path)
    cfg=cli.parse_args()
    result=audit(cfg.unsquashfs.resolve(strict=True),cfg.rootfs,
                 load_hashes(cfg.expected) if cfg.expected else None)
    print(json.dumps(result,indent=2))
    raise SystemExit(0 if result["passed"] else 1)
