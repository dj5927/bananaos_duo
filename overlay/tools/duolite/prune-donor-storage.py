#!/usr/bin/env python3
"""Remove only inherited RG DS helpers from the staging tree of a Duo build."""
from pathlib import Path
import stat
import sys


def forbidden(name):
    return (
        name.startswith(("emmc-", "sd-format", "userdata-backup"))
        or name in {"media-layout", "boot-guard", "rgds-imu"}
    )


def prune(root):
    # Refuse the host filesystem, absent images, and ancestor links under staging.
    # Buildroot's absolute TARGET_DIR already exists when the post-build hook runs.
    root = Path(root)
    if not root.is_absolute() or root == Path("/") or root.resolve(strict=True) != root:
        raise ValueError("expected a canonical, absolute Buildroot target directory")
    if not root.is_dir():
        raise ValueError("expected a real staging directory")
    directory = root
    for part in ("usr", "libexec", "banana"):
        directory = directory / part
        if not stat.S_ISDIR(directory.lstat().st_mode):
            raise ValueError(f"refusing non-directory storage-helper path: {directory}")
    update = directory / "update"
    if not stat.S_ISREG(update.lstat().st_mode):
        raise ValueError("target missing the normal Banana update helper")
    # Validate all candidate entries first; never follow a link or recurse.
    targets = sorted(path for path in directory.iterdir() if forbidden(path.name))
    for path in targets:
        mode = path.lstat().st_mode
        if not (stat.S_ISREG(mode) or stat.S_ISLNK(mode)):
            raise ValueError(f"refusing non-file storage-helper entry: {path}")
    for path in targets:
        path.unlink()


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: prune-donor-storage.py TARGET_DIR")
    try:
        prune(sys.argv[1])
    except (OSError, ValueError) as exc:
        sys.exit(str(exc))
