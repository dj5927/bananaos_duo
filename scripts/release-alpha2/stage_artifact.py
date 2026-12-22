#!/usr/bin/env python3
"""Unpack only the exact CI artifact; derive and print two trustworthy pins."""
import argparse
import json
from pathlib import Path
import re
import shutil
import stat
import zipfile

import acceptance as a

ZIP_BYTES = 2755131507
ZIP_SHA = "12e8f8370123c1dfe4e01145f57a5bb67d3747923d211ad8ccf0a2cd71052ada"
ALLOWED = re.compile(
    re.escape(a.PFX) + r"(?:\.img\.gz|\.update\.tar|-sources\.tar\.gz(?:\.part[0-9]{3})?)"
    r"|release-manifest\.json|SHA256SUMS-duolite\.txt"
)


def extract(transport, dest, zip_size, zip_sha):
    a.need(a.o.checked_regular(transport, zip_size).stat().st_size == zip_size
           and a.o.digest(transport) == zip_sha, "exact original GitHub ZIP digest/size mismatch")
    dest.mkdir(mode=0o700)
    seen = set()
    total = 0
    with zipfile.ZipFile(transport) as archive:
        entries = archive.infolist()
        a.need(5 <= len(entries) <= 25, "unexpected ZIP entry count")
        for entry in entries:
            name = entry.filename
            a.need(name not in seen and name == entry.orig_filename, "duplicate/truncated ZIP member")
            seen.add(name)
            if name == "dist/" and entry.is_dir() and not entry.file_size:
                continue
            clean = name.removeprefix("dist/")
            mode = (entry.external_attr >> 16) & 0xFFFF
            a.need(ALLOWED.fullmatch(clean) and 0 < entry.file_size < 2 << 30
                   and stat.S_IFMT(mode) in (0, stat.S_IFREG)
                   and not (entry.flag_bits & 1), "unexpected ZIP entry " + name)
            total += entry.file_size
            a.need(total <= 4 << 30, "unexpected expanded ZIP size")
            with archive.open(entry) as src, (dest / clean).open("xb") as dst:
                shutil.copyfileobj(src, dst, 4 << 20)
            a.need((dest / clean).stat().st_size == entry.file_size, "short ZIP member")


def pins(dest, repo):
    components, _ = a.assets(dest)
    ota_name = a.o.archive_name(a.V2)
    # Hash stream independently of both nested manifests, then require equality.
    verified = a.o.verify_archive(dest / ota_name, a.V2)
    a.manifest(a.decode((dest / "release-manifest.json").read_bytes()), verified,
               a.decode(a.blob(repo, a.C2, "sources.json")),
               a.decode(a.blob(repo, a.C2, a.BOARD + "openabl-source.json")))
    a.need(verified["Image"][0] != a.KERNEL1, "CI artifact contains alpha.1 Image")
    return {"otaSha256": components[ota_name], "imageSha256": verified["Image"][0]}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("transport", type=Path)
    cli.add_argument("stage", type=Path)
    args = cli.parse_args()
    extract(args.transport, args.stage, ZIP_BYTES, ZIP_SHA)
    print(json.dumps(pins(args.stage, a.REPO), sort_keys=True))


if __name__ == "__main__":
    main()
