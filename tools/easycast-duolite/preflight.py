#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Read-only applicability report for a future isolated EasyCast Duo Lite build."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import platform
import re
import stat
import sys

BASE = "8276fb0caf3f8e19a5aa7bccd4183f92339c6db0"
VERSION = "0.3.3"
ICD = "usr/share/vulkan/icd.d/freedreno_icd.cortex-a73.json"
LIBS = ("libSDL2-2.0.so.0", "libEGL.so.1", "libgbm.so.1", "libdrm.so.2",
        "libvulkan.so.1", "libvulkan_freedreno.so")
DRIVERS = {"msm", "msm_drm", "msm-drm"}
PANELS = {"top": ("DSI-1", "1080x1920", 270), "bottom": ("DP-1", "1280x960", 0)}
CANDIDATE = re.compile(r"card(?:[0-9]|[1-5][0-9]|6[0-3])")


class ProfileBlocked(Exception):
    pass


def _small(path: Path, max_bytes=8192):
    with path.open("rb") as f:
        value = f.read(max_bytes + 1)
    if len(value) > max_bytes:
        raise ProfileBlocked("oversized-system-property")
    return value


def _required_file(path: Path):
    return path.is_file() and path.stat().st_size > 0


def _driver(card: Path):
    try:
        return Path(os.readlink(card / "device/driver")).name
    except OSError:
        return ""


def _arm_library(root: Path, filename: str):
    path = root / "usr/lib" / filename
    if not _required_file(path):
        return False
    with path.open("rb") as handle:
        header = handle.read(20)
    # Check the native 64-bit LE ELF identity, not just a potentially stale name.
    return (len(header) == 20 and header[:6] == b"\x7fELF\x02\x01"
            and int.from_bytes(header[18:20], "little") == 183)


def verify(root: Path, *, live: bool):
    if live and (root != Path("/") or platform.machine() not in ("aarch64", "arm64")):
        raise ProfileBlocked("not-native-aarch64")
    if _small(root / "etc/banana/board", 32).strip() != b"duolite":
        raise ProfileBlocked("not-banana-duolite")
    compatible = _small(root / "proc/device-tree/compatible", 1024).split(b"\x00")
    if b"retroidpocket,duolite" not in compatible or b"qcom,sm6125" not in compatible:
        raise ProfileBlocked("not-retroid-sm6125")
    meta = json.loads(_small(root / ICD))
    native = meta.get("ICD", {}) if isinstance(meta, dict) else {}
    if (not isinstance(native, dict) or native.get("library_arch") != "64"
            or native.get("library_path") != "/usr/lib/libvulkan_freedreno.so"):
        raise ProfileBlocked("unexpected-freedreno-icd")
    for lib in LIBS:
        if not _arm_library(root, lib):
            raise ProfileBlocked("not-stock-arm64:" + lib)
    cls = root / "sys/class/drm"
    cards = []
    for card in sorted(cls.iterdir()):
        if not CANDIDATE.fullmatch(card.name) or _driver(card) not in DRIVERS:
            continue
        device = root / "dev/dri" / card.name
        if live and not stat.S_ISCHR(device.stat().st_mode):
            continue
        screen = {}
        for role, (connector, mode, rotation) in PANELS.items():
            entry = cls / (card.name + "-" + connector)
            if not entry.is_dir():
                break
            if _small(entry / "status", 32).strip() != b"connected":
                break
            if mode.encode("ascii") not in _small(entry / "modes").splitlines():
                break
            screen[role] = dict(connector=connector, native_mode=mode, transform_cw=rotation)
        if len(screen) == len(PANELS):
            cards.append((card, screen))
    if len(cards) != 1:
        raise ProfileBlocked("no-unique-msm-dual-panel-card")
    card, screen = cards[0]
    return dict(result="profile-verified-only", board="retroid-pocket-duo-lite",
                firmware_baseline=BASE, easycast_source=VERSION,
                graphics="mesa-freedreno-turnip", drm_device="/dev/dri/" + card.name,
                icd_manifest="/" + ICD, connectors=screen,
                intended_handoff="stock-native-ui-release-and-restore",
                screen_row_order="unverified", launch_ready=False,
                unverified=["drm-fd-ownership","vulkan-adreno-queue",
                            "modifier-and-sync-interop","physical-vmu-and-touch",
                            "exit-resume-and-lid"])


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--fixture-root", type=Path, help="Read a fixture sysroot; never launches.")
    args = ap.parse_args(argv)
    real = args.fixture_root is None
    root = Path("/") if real else args.fixture_root.resolve()
    try:
        info = verify(root, live=real)
    except ProfileBlocked as exc:
        info = dict(result="blocked", reason=str(exc), launch_ready=False)
    except (OSError, UnicodeError, ValueError, TypeError):
        info = dict(result="blocked", reason="incomplete-or-invalid-runtime-evidence",
                    launch_ready=False)
    print(json.dumps(info, sort_keys=True))
    return int(info["result"] != "profile-verified-only")


if __name__ == "__main__":
    sys.exit(main())
