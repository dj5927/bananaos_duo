#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Stage only the official v0.2.11 frontend/input source, never build a core."""
import argparse
import hashlib
import re
from pathlib import Path
import subprocess
import tarfile
import tempfile

ARCHIVE_SHA = "3d5366e3077b9756090c784be836bba435cd497f781e0d3138c16a33516bd3fd"
FILES = {
    "BUILD.md",
    "THIRD_PARTY.md",
    "core/LICENSE.txt",
    "front/peel.c",
    "front/peel_options.h",
    "front/pmenu.h",
    "standalone/play-card/front.patch",
    "standalone/play-card/button-map.h",
    "core/externals/libretro-common/libretro-common/include/libretro.h",
}
SOURCES = {
    "standalone/play-card/button-map.h": "a41db60ec082dc7c170825d083db462416211f0423f16d05fe47588d29fdfab9",
    "core/externals/libretro-common/libretro-common/include/libretro.h": "f53a52406daaa6536fa7490177ca0c4f798485073fc6823c8a7f8bfd9b76988f",
}

def run():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("archive", type=Path)
    p.add_argument("scratch_parent", type=Path)
    a = p.parse_args()
    with a.archive.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != ARCHIVE_SHA:
            p.error("not the pinned official v0.2.11 corresponding source")
    stage = Path(tempfile.mkdtemp(prefix="peel-v0211-input.", dir=a.scratch_parent)).resolve()
    seen = set()
    with tarfile.open(a.archive, "r|gz") as t:
        for m in t:
            name = m.name.removeprefix("./")
            if name not in FILES:
                continue
            if not m.isfile() or m.size > 1 << 20 or name in seen:
                p.error("unexpected pinned archive member")
            data = t.extractfile(m).read()
            if name in SOURCES and hashlib.sha256(data).hexdigest() != SOURCES[name]:
                p.error("official input ABI digest mismatch")
            path = stage / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
            seen.add(name)
    if seen != FILES:
        p.error("missing official source member")

    home = Path(__file__).resolve().parent
    duo = home.parent.parent / "overlay/buildroot/package/peel-duo-display-test/files/patches"
    def patch(path):
        return subprocess.run(["patch", "--batch", "--fuzz=0", "-d", stage/"front", "-p1"],
                              input=path.read_bytes(), capture_output=True, check=True).stdout.decode()
    with (stage/"patch.log").open("w") as log:
        for x in (stage/"standalone/play-card/front.patch", duo/"2-route.patch", home/"duolite-lower-touch.patch"):
            log.write(patch(x))

    # Emit the actual official/adapted callback bodies for the no-device
    # harness, not a second hand-written implementation of its behavior.
    front = (stage/"front/peel.c").read_text()
    names = {
        "duo_game_touch": "int",
        "touch_frame": "int",
        "input_state": "int16_t",
    }
    combined = []
    for name, typ in names.items():
        fn = re.findall(rf"(?ms)^static {typ} {name}\([^;\n]*\) \{{\n.*?^\}}", front)
        if len(fn) != 1:
            p.error(f"ambiguous callback {name}")
        combined.append(fn[0])
    (stage/"exact-frontend-input.h").write_text(
        "/* Extracted from the exact patched GPL-3.0-or-later public frontend. */\n"
        + "\n\n".join(combined) + "\n"
    )
    print(stage)

if __name__ == "__main__":
    run()
