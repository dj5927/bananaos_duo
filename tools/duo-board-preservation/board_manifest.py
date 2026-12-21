#!/usr/bin/env python3
"""Compare committed source trees; never opens a device or changes a repository."""
import argparse
import json
from pathlib import Path

DUO = "4e1a00505dc23f505001aeccf03e8934ed9e9840"
DONOR = "760dc2ac87b16a6bfc1c7bbf57b1f8f165b02a32"
COMMON = "54123092f4cb8195d01b82ad12c880d35de059d0"

DUO_BOARD = "overlay/buildroot/board/duolite/"
CORE_HARDWARE = (
    "overlay/buildroot/package/qcom-",
    "overlay/buildroot/package/mesa3d-adreno/",
    "overlay/buildroot/package/alsa-ucm-conf/",
    "overlay/buildroot/patches/sdl2/",
)
FROZEN_PATHS = {
    "overlay/buildroot/configs/banana_duolite_defconfig",
    "overlay/ui/src/scanout.h",
    "overlay/ui/src/touch_geometry.h",
    "overlay/ui/src/plane-selection.h",
    "scripts/duo_boot_fat.py",
    "overlay/system/rootfs/usr/libexec/banana/update-duolite-boot",
    "overlay/system/rootfs/usr/libexec/banana/duolite-audio",
    "overlay/system/rootfs/usr/libexec/banana/volume-duolite",
    "overlay/system/rootfs/usr/libexec/banana/retroarch-controls-duolite",
}
VERSION_ONLY = {"BUILD", "RELEASE"}
HYBRID_EXACT = {
    "Makefile", "buildroot/Config.in", "buildroot/external.mk",
    "system/rootfs/etc/modprobe.d/rtw88.conf", "ui/src/board.h",
    "system/bananad/bananad.c", "system/rootfs/usr/bin/banana-perf",
    "system/rootfs/usr/bin/banana-ui-session", "ui/Makefile",
    "ui/src/kms.cpp", "ui/src/kms.h", "ui/src/layout.cpp", "ui/src/layout.h",
    "ui/src/main.cpp", "ui/src/sound.cpp", "ui/src/sound.h",
    "ui/src/soft.cpp", "ui/src/soft.h", "ui/src/splash.cpp", "ui/src/splash.h",
    "ui/src/touch_slots.h", "ui/src/settings.cpp", "ui/src/settings.h",
    "ui/rnds/RndsUI.cpp", "ui/rnds/RndsUI.h",
    "system/rootfs/usr/libexec/banana/wifi", "system/rootfs/usr/libexec/banana/bluetooth",
    "system/rootfs/usr/libexec/banana/one-panel", "system/rootfs/usr/libexec/banana/update",
    "system/rootfs/usr/libexec/banana/volume",
}
# These donors can be retained in an upstream source history, never shipped as
# unadapted enabled Duo runtime. Device/destructive actions aren't run in QA.
RG_PREFIX = (
    "buildroot/board/rgds/", "buildroot/configs/banana_rgds",
    "buildroot/configs/banana_universal_", "system/rootfs/usr/libexec/banana/emmc-",
    "system/rootfs/usr/libexec/banana/sd-format",
)
RG_EXACT = {
    "buildroot/configs/banana_universal_defconfig",
    "system/rootfs/usr/libexec/banana/media-layout",
    "system/rootfs/usr/libexec/banana/data-layout",
    "system/rootfs/usr/libexec/banana/firstboot",
    "system/rootfs/usr/libexec/banana/boot-guard",
    "system/rootfs/usr/libexec/banana/rgds-imu",
}

def read_tree(path):
    entries = {}
    for record in Path(path).read_bytes().split(b"\0"):
        if not record:
            continue
        prefix, name = record.split(b"\t", 1)
        mode, kind, oid = prefix.decode("ascii").split(" ")
        entries[name.decode("utf-8")] = {"mode": mode, "type": kind, "oid": oid}
    return entries

def duo_class(path):
    if path == "upstream/BananaLinux":
        return "review-expected-source-repin"
    if path == "upstream/buildroot":
        return "keep-duo-exact"
    if path.startswith(DUO_BOARD):
        leaf = path.removeprefix(DUO_BOARD)
        return "expected-release-number-only" if leaf in VERSION_ONLY else "keep-duo-exact"
    if path in FROZEN_PATHS or path.startswith(CORE_HARDWARE):
        return "keep-duo-exact"
    if (path.startswith(("patches/", "overlay/system/", "overlay/ui/")) or
        path in {"scripts/prepare.py", "scripts/package.py", "scripts/build.sh",
                 "scripts/repack-stock-image.py", "scripts/repack-rootfs.py"}):
        return "review-duo-semantic-adapters"
    return "other-recipient"

def incoming_class(path):
    if path in RG_EXACT or path.startswith(RG_PREFIX):
        return "do-not-ship-rgds-device-path"
    if (path in HYBRID_EXACT or path.startswith((
        "system/rootfs/etc/init.d/", "system/rootfs/etc/banana/sleep.d/",
        "system/rootfs/etc/udev/", "system/rootfs/usr/libexec/banana/run-",
        "buildroot/package/", "buildroot/patches/",
        "ui/src/settings", "system/rootfs/usr/libexec/banana/sa-",
        "system/rootfs/usr/libexec/banana/stage-",
    ))):
        return "manual-board-dependency-review"
    if (path.startswith(("docs/", "ui/assets/lang/", "ui/tests/", "system/tests/"))
        and not path.endswith((".so", ".zip", ".gz", ".elf", ".bin"))):
        return "portable-review-candidate"
    return "unclassified-no-blanket-copy"

def build(recipient, stock, donor):
    os_paths = sorted(set(stock) | set(donor))
    return {
        "pins": {"recipient": DUO, "donor": DONOR, "stock": COMMON},
        "recipient": {p: {"class": duo_class(p), **v} for p,v in sorted(recipient.items())
                      if duo_class(p)!="other-recipient"},
        "donorChanges": {p: {"class": incoming_class(p), "stock": stock.get(p), "donor": donor.get(p)}
                         for p in os_paths if stock.get(p) != donor.get(p)},
    }

def gate(manifest, candidate, *, prepared=False):
    required = {p: {k:v[k] for k in ("mode","type","oid")}
                for p,v in manifest["recipient"].items() if v["class"]=="keep-duo-exact"}
    if prepared:
        # Project top-level overlay paths into their effective generated tree.
        # scripts and the wrapper gitlink are separately checked in wrapper mode.
        required={p.removeprefix("overlay/"):v for p,v in required.items()
                  if p.startswith("overlay/")}
    return [p for p,v in required.items() if candidate.get(p)!=v]

def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--recipient",type=Path)
    cli.add_argument("--stock",type=Path)
    cli.add_argument("--donor",type=Path)
    cli.add_argument("--manifest",type=Path)
    cli.add_argument("--candidate", type=Path)
    cli.add_argument("--prepared",action="store_true")
    cfg=cli.parse_args()
    if cfg.candidate:
        if not cfg.manifest:
            cli.error("--candidate requires --manifest")
        mismatches=gate(json.loads(cfg.manifest.read_text()),read_tree(cfg.candidate),prepared=cfg.prepared)
        print(json.dumps({"mismatches":mismatches,"passed":not mismatches},ensure_ascii=False))
        return int(bool(mismatches))
    if not all((cfg.recipient,cfg.stock,cfg.donor)):
        cli.error("supply all three tracked trees")
    print(json.dumps(build(*(read_tree(v) for v in (cfg.recipient,cfg.stock,cfg.donor))),
                     ensure_ascii=False,indent=2))
    return 0

if __name__=="__main__":
    raise SystemExit(main())
