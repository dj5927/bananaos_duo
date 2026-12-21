#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Print a separate, pinned cache namespace; do not create or alter files."""
import argparse
import hashlib
from pathlib import Path

PIN = {
    "freedreno-gles": {
        "usr/lib/dri/msm_dri.so": "958ff56c1dc46928783b4a76b94baaf0c8edb0b02d0e0dac8f161a93bece7366",
        "usr/lib/libgallium-26.3.1.so": "017327508da16820ffc8126d10cc8f39a4dace2ceb6992672f71fcb93b029911",
        "usr/lib/libEGL.so.1": "0e20fd1971be7345ab21a97343f503e24d129089bc75602f0862842c2539f14a",
        "usr/lib/libGLESv2.so.2": "a8999b6ae7744b1f75f269f157bd4c5e68ae721e4d2a5c02c7736f57132fb71f",
    },
    "turnip-vulkan": {
        "usr/lib/libvulkan.so.1": "ef3a79e298284f105e41e242013f07db1bee4fd66a1aa3b49e360bf0e7176329",
        "usr/lib/libvulkan_freedreno.so": "bc33e470e15fbd7fcd207c37748665ad326c1528bc54bb2c03e0b3dc6d70c0e4",
        "usr/share/vulkan/icd.d/freedreno_icd.cortex-a73.json": "e3fb2da22eb2ab3910f328e8b706194be6d08ed87df23c1ca05d5c8f59a1ebfa",
    },
}

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("backend", choices=PIN)
    p.add_argument("verified_unpacked_alpha65", type=Path)
    a = p.parse_args()
    root = a.verified_unpacked_alpha65.resolve(strict=True)
    if root == Path("/") or (root/"etc/banana/board").read_text().strip() != "duolite" or \
                           (root/"etc/banana/release").read_text().strip() != "0.1.0-alpha.65":
        p.error("run on exact unpacked Duo Lite alpha.65 only")
    identity = hashlib.sha256()
    for name, sha in sorted(PIN[a.backend].items()):
        dst = (root/name).resolve(strict=True)
        if not dst.is_relative_to(root):
            p.error("renderer entry outside the supplied image")
        with dst.open("rb") as opened:
            actual = hashlib.file_digest(opened, "sha256").hexdigest()
        if actual != sha:
            p.error("different stock renderer: " + name)
        identity.update((name + ":" + actual + "\n").encode())
    print(f"peel-duolite/v0.2.11/{a.backend}/{identity.hexdigest()}/mesa")

if __name__ == "__main__":
    main()
