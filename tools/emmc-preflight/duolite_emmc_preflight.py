#!/usr/bin/env python3
"""Offline, read-only planner. Never proves that any live device is safe to install."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import stat
import sys
from pathlib import Path

SCHEMA = "duolite-emmc-layout-v1"
MAX_FILE = 128 * 1024
MAX_PARTITIONS = 256
MODEL = "Retroid Pocket Duo Lite"
BOARD = "duolite"  # normalized board token; not a hardware identity proof
TOP_KEYS = {
    "schema", "model", "board", "capacity_gb", "logical_sector_bytes",
    "total_sectors", "first_usable_lba", "last_usable_lba", "partitions",
}
ENTRY_KEYS = {"name", "first_lba", "last_lba"}
# No live-device layouts are pinned. Only these deliberately fictional profiles
# exercise the entry point. A verified profile will still never yield a go-ahead.
PROFILES = {
    "4af30d30c05463914a7c16f170cf922fe13af8206af954f717a082308ca43be2": ("synthetic-64gb", "synthetic", 64),
    "3f08dde82f7357b62d420e31be8488813db1968ff9a7b970823ee30efe306371": ("synthetic-128gb", "synthetic", 128),
}
RESERVED_PATH = re.compile(
    r"^(CON|PRN|AUX|NUL|CONIN\$|CONOUT\$|COM[0-9¹²³]|LPT[0-9¹²³])(?:[.: ]|$)",
    re.IGNORECASE,
)
PART_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,47}\Z")


class InputError(ValueError):
    pass


def offline_json(path: Path) -> dict:
    path_text = os.fspath(path).replace("\\", "/")
    if (
        path.suffix.lower() != ".json"
        or path_text.startswith("//")
        or any(RESERVED_PATH.match(c) for c in path_text.split("/") if c != "/")
        or ":" in re.sub(r"^[A-Za-z]:/", "", path_text)
    ):
        raise InputError("provide a local regular .json file, not a device, stream, URL or share")
    # Reject final symlinks/reparse points before open. NONBLOCK plus fstat
    # also stop a path substituted with a FIFO/device from being read.
    try:
        before = path.lstat()
        if not stat.S_ISREG(before.st_mode) or (
            getattr(before, "st_file_attributes", 0)
            & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400)
        ):
            raise InputError("the input must be a regular non-symlink JSON file")
        # Parent symlinks are refused as well, including /dev aliases. This
        # tool accepts a regular file only; it has no image/drive-reader mode.
        if path.absolute() != path.resolve(strict=True):
            raise InputError("do not open the input via an alias or symbolic link")
        if not 1 <= before.st_size <= MAX_FILE:
            raise InputError(f"the JSON file must be between 1 and {MAX_FILE} bytes")
        flags = os.O_RDONLY
        for option in ("O_NOFOLLOW", "O_NONBLOCK", "O_BINARY", "O_CLOEXEC"):
            flags |= getattr(os, option, 0)
        with os.fdopen(os.open(path, flags), "rb") as file:
            opened = os.fstat(file.fileno())
            if (
                not stat.S_ISREG(opened.st_mode)
                or (opened.st_dev, opened.st_ino) != (before.st_dev, before.st_ino)
                or not 1 <= opened.st_size <= MAX_FILE
                or (
                    getattr(opened, "st_file_attributes", 0)
                    & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400)
                )
            ):
                raise InputError("input changed or is not a regular JSON file")
            data = file.read(MAX_FILE + 1)
    except OSError:
        raise InputError("could not read the local JSON file") from None
    if len(data) != opened.st_size or len(data) > MAX_FILE:
        raise InputError("input size changed while reading")
    try:
        return json.loads(
            data.decode("utf-8-sig"), object_pairs_hook=unique_fields,
            parse_constant=lambda _: (_ for _ in ()).throw(InputError("invalid numeric value")),
        )
    except (UnicodeError, ValueError, RecursionError) as err:
        if isinstance(err, InputError):
            raise
        raise InputError("invalid UTF-8 JSON") from None


def unique_fields(items: list[tuple]) -> dict:
    fields = {}
    for key, value in items:
        if key in fields:
            raise InputError("duplicate JSON field")
        fields[key] = value
    return fields


def fields(obj: object, expected: set[str], where: str) -> None:
    if type(obj) is not dict or set(obj) != expected:
        raise InputError(f"{where}: missing or unrecognized field (no extra data accepted)")


def integer(value: object, minimum: int, maximum: int, label: str) -> int:
    if type(value) is not int or not minimum <= value <= maximum:
        raise InputError(f"{label}: expected an integer between {minimum} and {maximum}")
    return value


def sanitize(data: dict) -> dict:
    fields(data, TOP_KEYS, "layout")
    if data["schema"] != SCHEMA:
        raise InputError("unknown schema")
    if data["model"] != MODEL or data["board"] != BOARD:
        raise InputError("model/board not recognized; normalizing a label does not identify hardware")
    gb = integer(data["capacity_gb"], 64, 128, "capacity_gb")
    if gb not in (64, 128):
        raise InputError("capacity class must be 64 or 128 GB")
    size = integer(data["logical_sector_bytes"], 512, 4096, "logical_sector_bytes")
    if size not in (512, 4096):
        raise InputError("logical sector size must be 512 or 4096 bytes")
    total = integer(data["total_sectors"], 1, (1 << 48) - 1, "total_sectors")
    capacity = total * size
    # Broad plausibility envelope, not a vendor geometry database.
    if not gb * 900_000_000 <= capacity <= gb * 1_050_000_000:
        raise InputError("total bytes do not match the stated 64/128 GB class")
    first = integer(data["first_usable_lba"], 2, total - 2, "first_usable_lba")
    last = integer(data["last_usable_lba"], first, total - 2, "last_usable_lba")
    partitions = data["partitions"]
    if type(partitions) is not list or not 1 <= len(partitions) <= MAX_PARTITIONS:
        raise InputError(f"expected 1–{MAX_PARTITIONS} partition entries")
    clean = []
    names = set()
    for i, entry in enumerate(partitions, 1):
        label = f"partition {i}"
        fields(entry, ENTRY_KEYS, label)
        name = entry["name"]
        if type(name) is not str or not PART_NAME.fullmatch(name):
            raise InputError(f"{label}: name is not a sanitized ASCII GPT label")
        if name.lower() in names:
            raise InputError(f"{label}: duplicate partition name")
        names.add(name.lower())
        start = integer(entry["first_lba"], first, last, f"{label} first_lba")
        end = integer(entry["last_lba"], start, last, f"{label} last_lba")
        clean.append({"name": name, "first_lba": start, "last_lba": end})
    clean.sort(key=lambda part: part["first_lba"])
    previous = first - 1
    for i, part in enumerate(clean, 1):
        if part["first_lba"] <= previous:
            raise InputError(f"partition {i} in sorted layout overlaps another partition")
        previous = part["last_lba"]
    return {**data, "partitions": clean}


def fingerprint(data: dict) -> str:
    payload = json.dumps(data, separators=(",", ":"), sort_keys=True, ensure_ascii=True)
    return hashlib.sha256(payload.encode("ascii")).hexdigest()


def span(start: int, end: int, sector_bytes: int) -> dict:
    count = end - start + 1
    return {
        "first_lba": start, "last_lba": end, "sector_count": count,
        "first_byte": start * sector_bytes, "end_byte_exclusive": (end + 1) * sector_bytes,
        "bytes": count * sector_bytes,
    }


def report(data: dict, required_mib: int | None) -> dict:
    sector = data["logical_sector_bytes"]
    total = data["total_sectors"]
    first, last = data["first_usable_lba"], data["last_usable_lba"]
    digest = fingerprint(data)
    profile, kind, pin_gb = PROFILES.get(digest, (None, "unverified", None))
    if pin_gb is not None and pin_gb != data["capacity_gb"]:
        raise InputError("profile pin does not match capacity")
    gaps = []
    partitions = []
    at = first
    for entry in data["partitions"]:
        start, end = entry["first_lba"], entry["last_lba"]
        if start > at:
            gaps.append(span(at, start - 1, sector))
        partitions.append({"name": entry["name"], **span(start, end, sector)})
        at = end + 1
    if at <= last:
        gaps.append(span(at, last, sector))
    largest = max((g["bytes"] for g in gaps), default=0)
    blockers = [
        "No independently verified production hardware layout is bundled.",
        "Sanitized JSON cannot prove live hardware identity, raw GPT CRCs, either GPT copy, "
        "correctness/currentness of the export, or any eMMC boot/security state.",
        "Declared gaps are not proven allocatable; reserved areas, firmware ownership and "
        "Android dynamic partitions are outside this schema.",
        "No on-device feasibility, backup/restore validation or factory-reset install is implemented.",
    ]
    if kind == "synthetic":
        blockers.insert(0, "Exact match is a deliberately fictional example, not a real device.")
    else:
        blockers.insert(0, "No trusted profile matches this exact normalized layout.")
    required = None
    if required_mib is not None:
        required_bytes = required_mib * (1 << 20)
        required = {
            "requested_mib": required_mib, "requested_bytes": required_bytes,
            "one_declared_gap_large_enough_arithmetically": largest >= required_bytes,
            "includes_no_alignment_or_install_overhead": True,
        }
    return {
        "status": "BLOCKED_FOR_INSTALL",
        "profile_match": profile, "profile_kind": kind, "layout_sha256": digest,
        "model_declared": data["model"], "board_declared": data["board"],
        "capacity_class_gb": data["capacity_gb"], "raw_capacity_bytes": total * sector,
        "sector_size_bytes": sector, "total_sectors": total,
        "declared_usable_range": span(first, last, sector),
        "outside_declared_usable": [span(0, first - 1, sector), span(last + 1, total - 1, sector)],
        "partitions": partitions, "unlisted_ranges_inside_declared_usable": gaps,
        "planning": {
            "largest_unlisted_range_bytes": largest, "comparison_only": required,
            "verified_installable_bytes": None,
            "existing_partition_bytes_counted_as_reclaimable": False,
            "existing_data_preservation_claimed": False,
        },
        "blockers": blockers,
        "next_gate": "Any future supported factory-reset installation must be a separate, "
        "explicit choice after genuine 64/128 GB devices, measured layouts, hardware recovery "
        "and a tested independent backup/restore path are verified. Assume all device-local "
        "data would be erased. If the device has no supported install/unlock path, stop.",
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("layout", type=Path, help="local sanitized GPT report (.json), not a disk or raw image")
    parser.add_argument("--requested-mib", type=int, help="optional arithmetic comparison only; never a fit guarantee")
    args = parser.parse_args(argv)
    try:
        req = args.requested_mib
        if req is not None:
            req = integer(req, 1, 131072, "requested MiB")
        result = report(sanitize(offline_json(args.layout)), req)
    except InputError as err:
        print(f"Invalid offline report: {err}", file=sys.stderr)
        return 1
    print(json.dumps(result, indent=2, ensure_ascii=True))
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
