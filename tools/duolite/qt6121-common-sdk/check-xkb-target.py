#!/usr/bin/env python3
"""Check that Weston can use the intended target's installed XKB data."""
from pathlib import Path
import sys

REQUIRED = ("rules/evdev", "keycodes/evdev", "symbols/us", "symbols/kr",
            "types/complete", "compat/complete")


def verify(root):
    root = root.resolve(strict=True)
    if not root.is_dir() or root == Path("/"):
        raise ValueError("expected a staged target root, not the host")
    base = root / "usr/share/X11/xkb"
    if not base.is_dir() or base.resolve(strict=True) != base:
        raise ValueError("expected the target-local /usr/share/X11/xkb directory")
    for name in REQUIRED:
        f = base / name
        try:
            resolved = f.resolve(strict=True)
        except FileNotFoundError as error:
            raise ValueError(f"missing required XKB input: {name}") from error
        if not resolved.is_relative_to(base) or not resolved.is_file():
            raise ValueError(f"XKB input must be a file within the target database: {name}")
        if resolved.stat().st_size == 0:
            raise ValueError(f"empty XKB input: {name}")
        with resolved.open("rb") as inp:
            if not inp.read(1):
                raise ValueError(f"unreadable XKB input: {name}")


def main():
    if len(sys.argv) != 2:
        raise SystemExit("usage: check-xkb-target.py <staged target directory>")
    try:
        verify(Path(sys.argv[1]))
    except (ValueError, OSError, RuntimeError) as error:
        raise SystemExit(f"Qt 6.12.1 XKB target gate: {error}")
    print("DUOLITE_QT6121_TARGET_XKB_DATA_OK (staged target only; before Weston)")


if __name__ == "__main__":
    main()
