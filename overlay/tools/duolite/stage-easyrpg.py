#!/usr/bin/env python3
"""Shape a scratch Buildroot target for the explicit, non-default Duo KMS pilot."""
import argparse
import os
from pathlib import Path
import shutil
import tempfile

PILOT = "usr/share/banana/duolite/easyrpg-kms-pilot"
SIGNATURE = "duolite-easyrpg-kms-pilot-v1"
CONTROL = "usr/share/banana/duolite/easyrpg-compact-control"
CONTROL_VERSION = "easyrpg-compact-control-v1"
RUNTIME = "usr/lib/banana/duolite-easyrpg"
LICENSES = "usr/share/licenses/duolite-easyrpg"
WRAPPER = "usr/libexec/banana/run-rpg-duolite"
OPTION = "BR2_PACKAGE_DUO_EASYRPG_PLAYER=y"


def arm_shared(path):
    if path.is_symlink() or not path.is_file():
        return False
    with path.open("rb") as handle:
        h = handle.read(20)
    return (len(h) == 20 and h[:6] == b"\x7fELF\x02\x01" and
            h[16:20] == b"\x03\x00\xb7\x00")


def write_receipt(path, version):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(prefix="." + path.name + ".", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as handle:
            os.fchmod(handle.fileno(), 0o644)
            handle.write((version + "\n").encode("ascii"))
        os.replace(name, path)
    finally:
        Path(name).unlink(missing_ok=True)


def stage(target, config=None):
    # Fresh disabled configuration also scrubs stale pilot files from incremental output.
    marker = target / PILOT
    control = target / CONTROL
    marker.unlink(missing_ok=True)
    control.unlink(missing_ok=True)
    enabled = config is not None and OPTION in config.read_text().splitlines()
    if not enabled:
        for relative in (RUNTIME, LICENSES):
            path = target / relative
            if path.is_symlink():
                path.unlink()
            elif path.is_dir():
                shutil.rmtree(path)
        return False
    if (target / "etc/banana/board").read_text().strip() != "duolite":
        raise ValueError("EasyRPG KMS pilot requires a Duo Lite target")
    exe = target / RUNTIME / "easyrpg/easyrpg-player"
    sdl = target / RUNTIME / "common/lib/libSDL2-2.0.so.0"
    if not (arm_shared(exe) and os.access(exe, os.X_OK) and arm_shared(sdl)):
        raise ValueError("EasyRPG KMS pilot requires the fresh ARM64 engine and private SDL")
    if not os.access(target / WRAPPER, os.X_OK):
        raise ValueError("EasyRPG KMS pilot wrapper missing")
    for name in ("PLAYER-COPYING", "LIBLCF-COPYING", "SDL2-LICENSE.txt"):
        if not (target / LICENSES / name).read_bytes():
            raise ValueError(f"Missing EasyRPG KMS pilot notice: {name}")
    engine = exe.read_bytes()
    required = (CONTROL_VERSION.encode("ascii") + b"\0", b"BANANA_SA_DUO_MENU\0")
    if any(witness not in engine for witness in required):
        raise ValueError("EasyRPG KMS pilot refuses an engine without compact control capability")
    write_receipt(control, CONTROL_VERSION)
    try:
        write_receipt(marker, SIGNATURE)
    except BaseException:
        control.unlink(missing_ok=True)
        raise
    return True


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--target", type=Path, required=True)
    p.add_argument("--config", type=Path)
    a = p.parse_args()
    stage(a.target, a.config)


if __name__ == "__main__":
    main()
