#!/usr/bin/env python3
"""Offline image audit only. Never installs, migrates saves, or authorizes activation."""
import argparse
import configparser
import shlex
import subprocess
import sys

FLYCAST = "usr/lib/libretro/flycast_libretro.so"
RA = "usr/libexec/banana/run-retroarch"
RA_DUO = "usr/libexec/banana/run-retroarch-duolite"
RA_REAL = "usr/libexec/banana/retroarch.real"
# Proposed firmware-owned paths. Neither EasyCast artifact is installed by this tool.
EASY_LAUNCHER = "usr/libexec/banana/run-easycast-duolite"
EASY_BIN = "usr/libexec/banana/easycast-duolite"
LEGACY_RUN = ("/" + RA, "flycast", "%ROM%")
CANDIDATE_RUN = ("/" + EASY_LAUNCHER, "%ROM%")
CONTENT = {"chd", "gdi", "cdi", "cue", "m3u"}
PATHS = {"system_directory": "/data/bios", "savefile_directory": "/data/saves",
         "savestate_directory": "/data/states"}


class AuditError(ValueError):
    pass


def require(check, message):
    if not check:
        raise AuditError(message)


def audit(mode, systems_text, ra_text, paths):
    """Validate the frozen legacy route or the final exclusive EasyCast design."""
    require(mode in ("legacy", "candidate"), "unknown audit mode")
    cfg = configparser.ConfigParser(interpolation=None)
    cfg.read_string(systems_text)
    require(cfg.has_section("dreamcast"), "Dreamcast platform missing")
    system = cfg["dreamcast"]
    require(system.get("name") == "Dreamcast", "platform name changed")
    require(system.get("folder", "dreamcast") == "dreamcast", "ROM folder changed")
    require(system.get("always") == "yes" and system.get("perf") == "performance",
            "Dreamcast visibility/performance default changed")
    ext = system.get("ext", "").split()
    require(set(ext) == CONTENT and len(ext) == len(CONTENT),
            "Dreamcast format list changed")
    want = LEGACY_RUN if mode == "legacy" else CANDIDATE_RUN
    require(tuple(shlex.split(system.get("run", ""))) == want,
            "effective Dreamcast launcher does not match " + mode)
    for path in (RA, RA_DUO, RA_REAL):
        require(path in paths, "shared RetroArch component disappeared: " + path)

    if mode == "legacy":
        require(FLYCAST in paths, "frozen image no longer ships Flycast")
        require(not ({EASY_BIN, EASY_LAUNCHER} & paths),
                "frozen image unexpectedly contains the proposed EasyCast runtime")
    else:
        require({EASY_BIN, EASY_LAUNCHER} <= paths, "EasyCast binary or launcher missing")
        require(not any(path.rsplit("/", 1)[-1] == "flycast_libretro.so"
                        for path in paths), "legacy Flycast core is still packaged")
        for section in cfg.sections():
            argv = shlex.split(cfg[section].get("run", ""))
            require(not any(w.rsplit("/", 1)[-1] in ("flycast", "flycast_libretro.so")
                            for w in argv), "dangling Flycast launch reference: " + section)
            if section != "dreamcast":
                require("/" + EASY_LAUNCHER not in argv,
                        "a second platform launches EasyCast: " + section)

    retro = configparser.ConfigParser(interpolation=None)
    # RetroArch accepts repeated assignments, but the shipping profile must be
    # unambiguous. User overrides are not read or edited by this audit.
    retro.read_string("[retroarch]\n" + ra_text)
    for key, value in PATHS.items():
        require(retro["retroarch"].get(key) == '"' + value + '"',
                "shared RetroArch data path changed: " + key)


def paths_from_listing(listing):
    prefix = "squashfs-root/"
    return {line[len(prefix):] for line in listing.splitlines() if line.startswith(prefix)}


def aarch64_elf(data):
    return (len(data) >= 64 and data[:7] == b"\x7fELF\x02\x01\x01"
            and int.from_bytes(data[18:20], "little") == 183)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("legacy", "candidate"))
    parser.add_argument("image", help="a local SquashFS image, not a device")
    parser.add_argument("--unsquashfs", default="unsquashfs")
    args = parser.parse_args(argv)
    # The offline checker reads only a regular image file; it never opens a
    # block device, /dev/dri, SSH session, or mounted user-data partition.
    from pathlib import Path
    image = Path(args.image)
    if not image.is_file():
        parser.error("supply an offline regular image file")
    def read(method, path=None):
        cmd = [args.unsquashfs, method, str(image.resolve())]
        if path is not None:
            cmd.append(path)
        return subprocess.run(cmd, check=True, capture_output=True, timeout=60).stdout
    try:
        paths = paths_from_listing(read("-ls").decode())
        audit(args.mode, read("-cat", "etc/banana/systems.conf").decode(),
              read("-cat", "usr/share/banana/duolite/retroarch.cfg").decode(), paths)
        path = FLYCAST if args.mode == "legacy" else EASY_BIN
        require(aarch64_elf(read("-cat", path)), "Dreamcast runtime is not an AArch64 ELF64")
    except (ValueError, configparser.Error, OSError, subprocess.SubprocessError) as exc:
        print("FAIL:", exc, file=sys.stderr)
        return 1
    print("PASS: " + args.mode + " Dreamcast package/layout only; no hardware or save portability verified")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
