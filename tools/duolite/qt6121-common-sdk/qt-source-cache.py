#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Curate four verified public Qt archive inputs only; never cache runner outputs."""
import argparse
import hashlib
from pathlib import Path
import shutil
import sys

QT = {
    "base": "cd837bb9fd631e20439a04eaa0c2f252f19ad92fdf5adf10229d0fbc2fab2d53",
    "multimedia": "5a125bc2bede8c6512296e0f3204a9922741fd144fcae7d4a66b3c007bb125e3",
    "shadertools": "f8c5b9c91eca0927198918c537d1b4d515f96dc9a3b178a88a1ff1d2f85c7877",
    "tools": "0d3d1a7eba32d1477f36211fb527c2c75f60cb10f3ddc41fdb804fd94147b640",
}


def checked(path, digest):
    if path.is_symlink() or not path.is_file() or not 0 < path.stat().st_size < 80 * 1024**2:
        return False
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest() == digest


def put(source, dest, root, digest):
    dest.parent.mkdir(parents=True, exist_ok=True)
    if not dest.parent.resolve(strict=True).is_relative_to(root) or dest.is_symlink():
        raise ValueError("cache destination escaped controlled tree")
    if dest.exists():
        if not checked(dest, digest):
            raise ValueError(f"existing source hash mismatch: {dest.name}")
        return
    with source.open("rb") as i, dest.open("xb") as o:
        shutil.copyfileobj(i, o)
    if not checked(dest, digest):
        raise ValueError(f"transferred source hash mismatch: {dest.name}")


def run(mode, cache, dl):
    names = {f"qt{module}-everywhere-src-6.12.1.tar.xz" for module in QT}
    if cache.is_symlink() or dl.is_symlink():
        raise ValueError("unexpected symlink for source cache/download root")
    cache.mkdir(parents=True, exist_ok=True)
    dl.mkdir(parents=True, exist_ok=True)
    cache = cache.resolve(strict=True)
    dl = dl.resolve(strict=True)
    for p in cache.iterdir():
        if p.name not in names or p.is_symlink() or not p.is_file():
            raise ValueError("source cache may contain only the declared Qt archives")
    count = 0
    for module, digest in QT.items():
        name = f"qt{module}-everywhere-src-6.12.1.tar.xz"
        qt_cache = cache / name
        dl_input = dl / f"qt6{module}" / name
        if mode == "restore":
            if not qt_cache.exists():
                continue
            if not checked(qt_cache, digest):
                raise ValueError(f"invalid cached public source: {name}")
            put(qt_cache, dl_input, dl, digest)
        else:
            if not dl_input.parent.resolve(strict=True).is_relative_to(dl) or not checked(dl_input, digest):
                raise ValueError(f"unverified public source: {name}")
            put(dl_input, qt_cache, cache, digest)
        count += 1
    print(f"QT6121_PUBLIC_SOURCE_CACHE {mode} {count}/{len(QT)} exact source archives")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode", choices=("restore", "stage"))
    p.add_argument("cache", type=Path)
    p.add_argument("download", type=Path)
    a = p.parse_args()
    try:
        run(a.mode, a.cache, a.download)
    except (OSError, ValueError) as e:
        sys.exit(str(e))


if __name__ == "__main__":
    main()
