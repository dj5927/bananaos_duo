#!/usr/bin/env python3
"""Read-only preflight for a complete, board-specific Duo 0.8 trial OTA."""
import argparse
import hashlib
import json
import re
import shutil
import subprocess
import tarfile
import tempfile
from pathlib import Path

DONOR = "760dc2ac87b16a6bfc1c7bbf57b1f8f165b02a32"
STOCK_OTA = "818b9fcfe4cbb999a95619fcc7eacefedf7b09431e51c622042f462aaa248f8a"
STOCK_UI = "2ec45990f2f4b2c6cfb87b615475f2062f5f811267051516bffc4370e38cfb3d"
PAYLOAD = {"Image", "sm6125-retroid-pocket-duo-lite.dtb", "rootfs.squashfs"}
META = {"board", "VERSION", "sha256sums"}
HEX = re.compile(r"[0-9a-f]{64}\Z")
VERSION = re.compile(r"0\.8\.\d+(?:-alpha\.\d+)?\Z")


def require(value, message):
    if not value:
        raise ValueError(message)


def digest(fp):
    return hashlib.file_digest(fp, "sha256").hexdigest()


def manifest(obj, version, commit):
    require(obj.get("board") == "duolite" and obj.get("device") == "Retroid Pocket Duo Lite", "wrong target device")
    require(obj.get("repository") == "dj5927/bananaos_duo" and obj.get("port_commit") == commit, "wrong port source")
    require(obj.get("version") == version and obj.get("includes_user_data") is False, "wrong release or user data not ruled out")
    require(obj.get("upstream", {}).get("BananaLinux", {}).get("commit") == DONOR, "not based on exact RG DS 0.8.0.38")
    hashes = obj.get("components", {})
    require(set(hashes) == PAYLOAD and all(HEX.fullmatch(hashes[k]) for k in PAYLOAD), "bad manifest component inventory")
    return hashes


def package(archive, version, root_output=None):
    prefix = "banana-duolite-" + version + ".update/"
    out = {}
    with tarfile.open(archive, "r:") as t:
        for m in t:
            require(m.name.startswith(prefix), "member outside exact release prefix")
            name = m.name[len(prefix):]
            require(name in PAYLOAD | META and name not in out and m.isreg() and not m.issparse(),
                    "unexpected, duplicate or nonregular member: " + name)
            require(0 < m.size <= ((1 << 30) if name in PAYLOAD else 4096), "invalid member size: " + name)
            with t.extractfile(m) as fp:
                if name == "rootfs.squashfs" and root_output is not None:
                    with root_output.open("xb") as output:
                        shutil.copyfileobj(fp, output, length=1 << 20)
                    with root_output.open("rb") as f:
                        out[name] = digest(f)
                else:
                    out[name] = fp.read() if name in META else digest(fp)
    require(set(out) == PAYLOAD | META, "missing release member")
    require(out["VERSION"] == (version + "\n").encode() and out["board"] == b"duolite\n",
            "incorrect embedded target or version")
    expected = {k: out[k] for k in PAYLOAD}
    expected.update({k: hashlib.sha256(out[k]).hexdigest() for k in ("VERSION", "board")})
    seen = {}
    for line in out["sha256sums"].decode("ascii").splitlines():
        h, sep, name = line.partition("  ")
        require(sep and name in expected and name not in seen and HEX.fullmatch(h), "invalid checksum control file")
        seen[name] = h
    require(seen == expected, "member hash mismatch")
    return {k: expected[k] for k in PAYLOAD}


def preflight(stock, candidate, meta, version, commit, frontend_sha, unsquashfs):
    require(VERSION.fullmatch(version) and re.fullmatch("[0-9a-f]{40}", commit), "expected a pinned 0.8.x candidate")
    require(HEX.fullmatch(frontend_sha) and frontend_sha != STOCK_UI, "candidate frontend hash is missing or stock")
    with stock.open("rb") as f:
        require(digest(f) == STOCK_OTA, "stock comparison archive is not published alpha.65")
    with meta.open() as f:
        expected = manifest(json.load(f), version, commit)
    old = package(stock, "0.1.0-alpha.65")
    with tempfile.TemporaryDirectory(prefix="duo08-preflight-") as tmp:
        root = Path(tmp) / "rootfs.squashfs"
        new = package(candidate, version, root)
        require(new == expected, "release metadata and OTA component hashes differ")
        require(all(new[k] == old[k] for k in PAYLOAD - {"rootfs.squashfs"}),
                "kernel or DTB differs from the preserved stock baseline")
        require(new["rootfs.squashfs"] != old["rootfs.squashfs"], "rootfs is identical to stock")

        def read(path):
            return subprocess.run([str(unsquashfs), "-cat", str(root), path], check=True, capture_output=True,
                                  timeout=45).stdout

        require(read("etc/banana/board") == b"duolite\n" and read("etc/banana/release") == (version + "\n").encode(),
                "rootfs build disagrees with archive metadata")
        osrel = read("usr/lib/os-release")
        require(b'HW_DEVICE="Retroid Pocket Duo Lite"\n' in osrel, "incorrect rootfs hardware")
        ui = read("usr/bin/banana-ui")
        require(ui.startswith(b"\x7fELF\x02\x01") and ui[18:20] == b"\xb7\x00", "frontend is not ELF64 AArch64")
        require(hashlib.sha256(ui).hexdigest() == frontend_sha, "frontend differs from reviewed build")
        require(b"libasound.so.2\0" in ui and b"BANANA_SERIAL_MODESET" in ui, "required Duo ALSA/modeset missing")
    print("Duo 0.8 archive identity, exact source pin, boot invariants and candidate rootfs pass.")
    print("Not signoff: require full image/permissions checks, offline A/B rollback and real-device acceptance.")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("stock", "candidate", "manifest", "unsquashfs"):
        p.add_argument("--" + name, required=True, type=Path)
    p.add_argument("--version", required=True)
    p.add_argument("--port-commit", required=True)
    p.add_argument("--frontend-sha256", required=True, help="digest from independently accepted product build, not extracted from candidate")
    a = p.parse_args()
    try:
        preflight(a.stock, a.candidate, a.manifest, a.version, a.port_commit, a.frontend_sha256, a.unsquashfs)
    except (ValueError, OSError, tarfile.TarError, subprocess.SubprocessError) as error:
        p.exit(1, f"FAILED: {error}\n")


if __name__ == "__main__":
    main()
