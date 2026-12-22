#!/usr/bin/env python3
"""Generate Duo's shipped registry from common metadata and proven Duo routes."""
import argparse
import re
import shlex
from pathlib import Path

# These are deliberately not boot/compatibility claims for the donor runtimes.
# Substituting an unqualified RG DS runner must never make a Duo tile look playable.
HOLD = {
    "saturn", "easyrpg", "mkxp", "easycast033",
    "n3ds", "3ds_native", "scummvm",
}
BOARD_REPLACEMENTS = {"psp", "dreamcast"}
# Buildroot populates these with exact paired ELF/library dependencies. The
# registry is also generated on stock-extracted fixtures for regression checks.
CORE_DIRS = ("usr/lib/libretro", "usr/lib/retroarch/cores", "usr/share/libretro/cores")


def parse(path):
    prelude, sections = [], {}
    cur = prelude
    for line in path.read_text(encoding="utf-8").splitlines():
        match = re.fullmatch(r"\s*\[([a-zA-Z0-9_.-]+)\]\s*", line)
        if match:
            key = match.group(1).lower()
            if key in sections:
                raise ValueError(f"{path}: duplicate section {key}")
            cur = sections[key] = []
        else:
            cur.append(line)
    return prelude, sections


def registry(common, board, target=None):
    prelude, sections = parse(common)
    _, overrides = parse(board)
    clashes = sections.keys() & overrides.keys()
    if clashes - BOARD_REPLACEMENTS:
        raise ValueError("unexpected board override: " + ", ".join(sorted(clashes - BOARD_REPLACEMENTS)))
    if HOLD & overrides.keys():
        raise ValueError("unqualified runtime in board registry")
    # Keep the common order. Replace each explicit legacy route for the
    # integration image, preserving its ID and the user's card configuration.
    pilot = target is not None and (
        target / "usr/share/banana/duolite/easyrpg-kms-pilot"
    ).is_file()
    held = HOLD - {"easyrpg"} if pilot else HOLD
    active = {k: overrides.get(k, v) for k, v in sections.items() if k not in held}
    if pilot:
        if not (target / "usr/lib/banana/duolite-easyrpg/easyrpg/easyrpg-player").is_file():
            raise ValueError("EasyRPG pilot has no packaged executable")
        original = "run = /usr/libexec/banana/run-rpg easyrpg %ROM%"
        if active["easyrpg"].count(original) != 1:
            raise ValueError("Unexpected donor EasyRPG command")
        active["easyrpg"] = [
            "run = /usr/libexec/banana/run-rpg-duolite easyrpg %ROM%" if line == original else line
            for line in active["easyrpg"]
        ]
    active.update((k, v) for k, v in overrides.items() if k not in active)
    # Restore the exact donor FBNeo route without introducing a second Neo Geo/CPS shelf.
    if "fbneo" in active:
        active["fbneo"] = [*active["fbneo"], "always = yes"]
    if target is not None:
        for key, lines in active.items():
            runners = [m.group(1) for ln in lines if (m := re.match(r"^\s*run\s*=\s*(.*)$", ln))]
            if len(runners) != 1:
                raise ValueError(f"{key}: expected one launch command")
            argv = shlex.split(runners[0])
            if not argv:
                raise ValueError(f"{key}: empty launch command")
            if argv[0] in ("banana:files", "banana:bshare"):
                continue
            if not argv[0].startswith("/usr/libexec/banana/") or not (target / argv[0].lstrip("/")).is_file():
                raise ValueError(f"{key}: missing packaged launcher {argv[0]}")
            if argv[0] == "/usr/libexec/banana/run-retroarch":
                core = argv[1] if len(argv) > 1 else ""
                if not re.fullmatch(r"[A-Za-z0-9_]+", core) or not any(
                    (target / d / f"{core}_libretro.so").is_file() for d in CORE_DIRS
                ):
                    raise ValueError(f"{key}: missing packaged RetroArch core {core}")
    lines = prelude + ["# Board routes selected for the Duo target; /data overrides are left alone.", ""]
    for key, block in active.items():
        lines += [f"[{key}]", *block, ""]
    return "\n".join(lines).rstrip() + "\n"


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--common", type=Path, required=True)
    p.add_argument("--board", type=Path, required=True)
    p.add_argument("--target", type=Path, required=True)
    args = p.parse_args()
    (args.target / "etc/banana/systems.conf").write_text(
        registry(args.common, args.board, args.target), encoding="utf-8"
    )


if __name__ == "__main__":
    main()
