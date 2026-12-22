#!/usr/bin/env python3
"""Read-only qualification of locally built alpha.3 against published alpha.2."""
import argparse
import gzip
import importlib.util
import json
import os
from pathlib import Path
import re
import struct
import subprocess
import sys
import tarfile
import tempfile
import zlib

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
HARNESS = HERE / "check-file-backed-ota.py"
sp = importlib.util.spec_from_file_location("fileota", HARNESS)
o = importlib.util.module_from_spec(sp)
sys.modules[sp.name] = o
sp.loader.exec_module(o)
vp = importlib.util.spec_from_file_location("ota_updater", HERE / "verify-ota-updater.py")
u = importlib.util.module_from_spec(vp)
vp.loader.exec_module(u)
PARENT = "2cabe0cdd7d4c7372960a8542e97284b9feccabb"
SCOPE_LOCK = "scripts/review-alpha3/approved-nonqt-scope.json"
V2, V3 = "0.8.0-alpha.2", "0.8.0-alpha.3"
STOCK_OTA = "fa8965665b6d8e409967b59dba42e1fc514d0c5deeb6701839aa7f6bab2faf36"
STOCK_IMAGE = "3fa03356c9aba291b034a1c5c40cc5a3a9e583ec665f4303b9a5a8dd120bb36f"
DTB = "edb658582997d6c7ed0c8af5e3602436607fee6f448a162fc724d553cf0d6eb4"
CONFIG = "1ec02850e10d4df0aa58872d0df574da03a6638fc23db0d0d8b5b49a4cb77fe4"
NATIVE = "0.8.0-alpha.3 file-backed OTA qualification; not a publication"
ALLOWED_CHANGED = {"VERSION", "overlay/buildroot/board/duolite/RELEASE",
                   "overlay/buildroot/board/duolite/BUILD",
                   ".github/workflows/firmware-alpha3-review.yml",
                   "docs/DUO-ALPHA3-ARTIFACT.ko.md"}


def git(*args):
    return subprocess.check_output(["git", "-C", str(ROOT), *args], text=True).strip()


def source_gate():
    subprocess.run(["git", "-C", ROOT, "merge-base", "--is-ancestor", PARENT, "HEAD"], check=True)
    changed = git("diff", "--no-renames", "--name-only", PARENT, "HEAD", "--").splitlines()
    scope = json.loads((ROOT / SCOPE_LOCK).read_bytes())
    o.need(isinstance(scope, dict) and set(scope) == {"baseline", "paths"} and scope["baseline"] == PARENT
           and isinstance(scope["paths"], dict), "missing exact reviewed non-Qt source scope")
    o.need(set(changed) == set(scope["paths"]) | {SCOPE_LOCK}, "exact reviewed path scope differs")
    for path, want in scope["paths"].items():
        o.need(re.fullmatch(r"[a-zA-Z0-9._+/-]+", path) is not None
               and not set(path.split("/")) & {"", ".", ".."}
               and (want is None or isinstance(want, str) and re.fullmatch(r"[a-f0-9]{64}", want)), "invalid approved source entry")
        if want is None:
            o.need(path == "overlay/buildroot/patches/retroarch/0009-duolite-n64-scene-pacing-trial.patch"
                   and not (ROOT / path).exists(), "unreviewed deletion")
            new_path = path.replace("0009-", "0010-")
            o.need(git("rev-parse", f"{PARENT}:{path}") == git("rev-parse", f"HEAD:{new_path}"), "N64 patch rename changed bytes")
        else:
            f = o.checked_regular(ROOT / path, 4 << 20)
            o.need(o.digest(f) == want, "approved file bytes changed: " + path)
    board = ROOT / "overlay/buildroot/board/duolite"
    o.need((ROOT / "VERSION").read_text().strip() == V3 == (board / "RELEASE").read_text().strip(),
           "wrong alpha.3 version metadata")
    o.need(o.digest(HARNESS) == "ae9086a79656457b62cb8c5faf0018e410bfb6ab6800456a75e331da94311f26",
           "file-backed harness changed")
    o.need(not re.search(r"^BR2_PACKAGE_(?:QT6\w*|MKXP\w*|(?:DUO_)?EASYRPG\w*|(?:DUO_)?KYUHACHI\w*|DUCKSTATION\w*)=y$",
                         (ROOT / "overlay/buildroot/configs/banana_duolite_defconfig").read_text(), re.M),
           "unqualified runtime enabled")


def native_image(image):
    data = image.read_bytes()
    o.need(128 <= len(data) <= 128 << 20 and data[56:60] == b"ARM\x64", "not valid native ARM64 Linux Image")
    offset, size, flags = struct.unpack_from("<QQQ", data, 8)
    pe = struct.unpack_from("<I", data, 60)[0]
    o.need(len(data) <= size <= 128 << 20 and data[:2] == b"MZ" and not (flags & 1)
           and 64 <= pe <= len(data) - 6 and data[pe:pe+6] == b"PE\x00\x00\x64\xaa",
           "not expected native ARM64 EFI boot geometry")
    start, end = b"IKCFG_ST", b"IKCFG_ED"
    o.need(data.count(start) == data.count(end) == 1, "missing or ambiguous built kernel config")
    lo, hi = data.index(start) + len(start), data.index(end)
    o.need(20 <= hi-lo <= 2 << 20, "unexpected kernel config span")
    dec = zlib.decompressobj(wbits=31)
    cfg = dec.decompress(data[lo:hi], 2 << 20)
    o.need(dec.eof and not dec.unused_data and not dec.unconsumed_tail and o.sha_bytes(cfg) == CONFIG,
           "actual effective kernel config does not match published alpha.2")
    return offset, flags


def sq(command, *args):
    return subprocess.check_output([str(command), *args], timeout=90,
                                   env={"PATH": os.defpath, "LC_ALL": "C"})


def paths(command, root):
    return {line.removeprefix("squashfs-root/") for line in
            sq(command, "-ls", str(root)).decode().splitlines()
            if line.startswith("squashfs-root/")}


def root_gate(unsquash, baseline, candidate):
    for folder, version in ((baseline, V2), (candidate, V3)):
        root = str(folder / "rootfs.squashfs")
        for name, want in (("board", b"duolite\n"), ("release", (version + "\n").encode()),
                           ("stage", b"Alpha\n")):
            o.need(sq(unsquash, "-cat", root, "etc/banana/" + name) == want, "internal " + name + " mismatch")
    before, after = [paths(unsquash, p / "rootfs.squashfs") for p in (baseline, candidate)]
    o.need(len(before) >= 100 and len(after) >= 100, "incomplete runtime inventories")
    u.reject_boot_runtime_additions(before, after, {"usr/libexec/sftp-server"})
    target = str(candidate / "rootfs.squashfs")
    elf = sq(unsquash, "-cat", target, "usr/libexec/sftp-server")
    o.need(32768 <= len(elf) <= (1<<20) and elf[:6] == b"\x7fELF\x02\x01" and elf[18:20] == b"\xb7\x00",
           "expected native AArch64 SFTP server ELF")
    verbose = sq(unsquash, "-ll", target, "usr/libexec/sftp-server").decode()
    o.need(any(l.startswith("-rwxr-xr-x") and l.endswith("squashfs-root/usr/libexec/sftp-server")
               and l.split()[1] in {"root/root", "0/0"} for l in verbose.splitlines()),
           "unexpected installed SFTP ownership or permission bits")
    subprocess.run(["python3", "-B", ROOT / "tests/test-duolite-sftp-package.py", "--rootfs", target,
                    "--unsquashfs", str(unsquash)], check=True)
    o.need(not any(re.search(r"(^|/)(libQt6[^/]*|mkxp(?:-z)?|EasyRPG_Player)(?:/|$)", item, re.I)
                   for item in after), "unqualified Qt, MKXP, or EasyRPG runtime was installed")
    before_programs, after_programs, pins = u.extract_exact_pair(
        unsquash, baseline / "rootfs.squashfs", candidate / "rootfs.squashfs")
    return before_programs, after_programs, pins, len(after)


def release_assets(dist):
    record = {}
    for line in (dist / "SHA256SUMS-duolite.txt").read_text(encoding="ascii").splitlines():
        matched = re.fullmatch(r"([a-f0-9]{64})  ([A-Za-z0-9._-]+)", line)
        o.need(matched and matched[2] not in record, "invalid asset hash inventory")
        record[matched[2]] = matched[1]
    o.need(set(record) | {"SHA256SUMS-duolite.txt"} == {p.name for p in dist.iterdir()},
           "dist contains undescribed or missing files")
    prefix = "banana-duolite-" + V3
    standard = {prefix+".img.gz", prefix+".update.tar", "release-manifest.json"}
    extra = sorted(set(record) - standard)
    legal = prefix + "-sources.tar.gz"
    o.need(set(record) >= standard and (extra == [legal] or
           (len(extra) >= 2 and extra == [legal+f".part{i:03d}" for i in range(len(extra))])),
           "invalid exact image/OTA/source asset inventory")
    for name, want in record.items():
        o.need(o.digest(o.checked_regular(dist / name, 8 << 30)) == want, "asset hash mismatch " + name)
    return record, prefix, extra


class Segments:
    """Read split source archive consecutively without a second disk copy."""
    def __init__(self, paths):
        self.paths = iter(paths)
        self.stream = None

    def read(self, size=-1):
        o.need(size >= 0, "unbounded source read")
        data = []
        while size:
            if self.stream is None:
                nxt = next(self.paths, None)
                if nxt is None:
                    break
                self.stream = nxt.open("rb")
            entry = self.stream.read(size)
            if not entry:
                self.close()
                continue
            size -= len(entry)
            data.append(entry)
        return b"".join(data)

    def close(self):
        if self.stream is not None:
            self.stream.close()
            self.stream = None


def source_proof(paths):
    rules = {"source/port/"+name: ROOT/name for name in (
        "VERSION", "sources.json", "overlay/buildroot/board/duolite/RELEASE",
        "patches/0008-duolite-pad-test-use-upper-panel.patch",
        "patches/0009-duolite-menu-audio-nonblocking-resume.patch",
        "patches/0015-duolite-sftp-subsystem.patch",
        "patches/0016-duolite-ota-check-reader-refresh.patch",
        "patches/0017-duolite-menu-latency-trace.patch",
        "patches/0018-duolite-pce-cd-iso-scan.patch",
        "patches/0019-duolite-gb-dmg-nes-unif-scan.patch",
        "patches/0020-duolite-verified-game-display-handoff.patch",
        "patches/0021-duolite-menu-audio-transition.patch",
        "patches/0022-duolite-independent-home-and-library.patch",
        "patches/0023-duolite-pce-system-card-picker.patch",
        "patches/0024-duolite-bananafront-top-lease-routing.patch",
        "patches/9999-duolite-wifi-scan-id.patch",
        "patches/9999-duolite-wifi-status.patch",
        "patches/0010-duolite-menu-audio-first-cue-prime.patch",
        "patches/0011-duolite-home-fmenu-integrated-trial.patch",
        "overlay/buildroot/package/banana-nanods/0006-Correct-Nano-DS-pause-and-renderer-labels.patch",
        "overlay/buildroot/patches/libretro-mupen64plus-next/0001-duolite-n64-scene-pacing-trial.patch",
        "overlay/buildroot/patches/retroarch/0009-duolite-ozone-menu-only-trial.patch",
        "overlay/buildroot/patches/retroarch/0010-duolite-n64-scene-pacing-trial.patch",
        "overlay/buildroot/patches/retroarch/0011-duolite-gameplay-face-layout.patch",
        "overlay/buildroot/patches/retroarch/0012-duolite-final-lease-frame.patch",
        "overlay/buildroot/patches/bananafront/0019-duolite-require-top-lease.patch",
        "overlay/buildroot/patches/libretro-beetle-pce-fast/0001-duolite-native-single-data-track-iso.patch",
        "overlay/buildroot/patches/libretro-beetle-pce-fast/0002-duolite-selected-system-card.patch",
        "scripts/review-alpha3/approved-nonqt-scope.json",
        "overlay/system/rootfs/usr/libexec/banana/run-retroarch-duolite")}
    required = {"source/legal-info/manifest.csv","source/buildroot/Makefile",
                "source/legal-info/sources/linux-custom/linux-7.3.5.tar.xz",
                "source/toolchain-runtime/summary.csv"}
    donor_path = ROOT / "overlay/buildroot/package/banana-sftp-server/banana-sftp-server.hash"
    donor = dict((line.split()[2], line.split()[1]) for line in donor_path.read_text().splitlines() if line.startswith("sha256 "))
    legal_pins = {"source/legal-info/sources/banana-sftp-server-10.2p1/openssh-10.2p1.tar.gz": donor["openssh-10.2p1.tar.gz"],
                  "source/legal-info/licenses/banana-sftp-server-10.2p1/LICENCE": donor["LICENCE"]}
    required |= legal_pins.keys()
    seen, fixed = set(), set()
    segments = Segments(paths)
    try:
        with gzip.GzipFile(fileobj=segments,mode="rb") as gz:
            with tarfile.open(fileobj=gz,mode="r|") as tar:
                for member in tar:
                    name = member.name
                    if name in rules:
                        o.need(member.isreg() and name not in seen and 0 < member.size < 4 << 20,
                               "invalid corresponding port source: "+name)
                        with tar.extractfile(member) as body:
                            o.need(o.sha_bytes(body.read()) == o.digest(rules[name]), "corresponding source changed: "+name)
                        seen.add(name)
                    if name in required:
                        o.need(member.isreg() and name not in fixed and member.size > 0, "invalid legal source entry: "+name)
                        if name in legal_pins:
                            with tar.extractfile(member) as body:
                                o.need(o.sha_bytes(body.read()) == legal_pins[name], "SFTP legal source bytes changed")
                        fixed.add(name)
            for _ in iter(lambda: gz.read(4<<20), b""): pass
    finally:
        segments.close()
    o.need(seen == set(rules) and fixed == required, "incomplete corresponding source")
    return len(seen),len(fixed)


def verify(a):
    source_gate()
    if a.source_only:
        return {"reviewParent": PARENT, "candidate": V3, "actualHardware": False,
                "publication": False, "state": "source_only"}
    o.need(all((a.stock, a.dist, a.stage)), "artifact checking requires baseline, dist, and QA staging")
    record, prefix, sources = release_assets(a.dist)
    source_entries,legal_entries=source_proof([a.dist / n for n in sources])
    with tempfile.TemporaryDirectory(prefix="duolite-alpha3-", dir=a.scratch) as sd:
        t = Path(sd)
        b, c = t / "baseline", t / "candidate"
        b.mkdir(); c.mkdir()
        stock = t / o.archive_name(V2)
        candidate = t / o.archive_name(V3)
        o.copy_and_pin(a.stock, stock, STOCK_OTA)
        o.copy_and_pin(a.dist / o.archive_name(V3), candidate, record[o.archive_name(V3)])
        bparts = o.verify_archive(stock, V2, b)
        cparts = o.verify_archive(candidate, V3, c)
        o.need(bparts["Image"][0] == STOCK_IMAGE and bparts[o.DTB][0] == DTB == cparts[o.DTB][0],
               "changed official anchor or Duo DTB")
        o.need(native_image(b/"Image") == native_image(c/"Image"), "native boot ABI changed")
        o.need(bparts["rootfs.squashfs"][0] != cparts["rootfs.squashfs"][0], "candidate userspace unchanged")
        boot, candidate_boot, updater_pins, count = root_gate(a.unsquashfs, b, c)
        manifest = json.loads((a.dist / "release-manifest.json").read_bytes())
        o.need(manifest == {"device":"Retroid Pocket Duo Lite","board":"duolite","version":V3,
               "repository":"dj5927/bananaos_duo","port_commit":git("rev-parse","HEAD"),
               "components":{k:v[0] for k,v in cparts.items()},
               "upstream":json.loads((ROOT/"sources.json").read_bytes()),"includes_user_data":False,
               "openabl":json.loads((ROOT/"overlay/buildroot/board/duolite/openabl-source.json").read_bytes())},
               "candidate provenance manifest mismatch")
        baseline = o.Baseline(V2, b)
        for name, active, download, fault in (("roundtrip_a","a",True,None),("roundtrip_b","b",False,None),
                                              ("interrupt_a","a",False,"interrupt"),("readback_b","b",False,"corrupt")):
            with tempfile.TemporaryDirectory(prefix=name+"-",dir=t) as case:
                o.Harness(Path(case),baseline,candidate,V3,cparts,boot,active).verify_cases(download=download,fault=fault)
            print("PASS", name, flush=True)
        # The existing installed updater must be able to discover/write the new OTA above.
        # The new updater must also preserve physical-guard behavior and a local rollback.
        previous_installed = o.Baseline(V3, c)
        for name, active, fault in (("new_updater_rollback_a", "a", None), ("new_updater_readback_b", "b", "corrupt")):
            with tempfile.TemporaryDirectory(prefix=name+"-",dir=t) as case:
                o.Harness(Path(case),previous_installed,stock,V2,bparts,candidate_boot,active).verify_cases(download=False,fault=fault)
            print("PASS", name, flush=True)
    result = {"state":"artifact_only_qualified", "reviewParent":PARENT, "commit":manifest["port_commit"],
              "baseline":V2, "version":V3, "otaSha256":record[o.archive_name(V3)],
              "imageSha256":cparts["Image"][0], "kernelConfigSha256":CONFIG, "dtbSha256":DTB,
              "board":"duolite", "runtimePaths":count, "actualHardware":False, "publication":False,
              "exactSourceEntries":source_entries,"legalAnchorEntries":legal_entries,
              "otaUploaded":False, "updaterSha256":updater_pins,
              "sourceScopeSha256":o.digest(ROOT / SCOPE_LOCK), "rollbackWithNewUpdater":True,
              "nextAction":"review-only; not a release"}
    a.stage.mkdir(mode=0o755)
    for name in [prefix+".img.gz", "release-manifest.json", *sources]:
        os.link(a.dist / name, a.stage / name)
    (a.stage/"qualification.json").write_text(json.dumps(result,sort_keys=True,indent=2)+"\n")
    files = sorted(a.stage.iterdir())
    (a.stage/"SHA256SUMS-review.txt").write_text("".join(o.digest(f)+"  "+f.name+"\n" for f in files))
    return result


def main():
    p = argparse.ArgumentParser(description=NATIVE)
    p.add_argument("--source-only", action="store_true")
    p.add_argument("--stock", type=Path)
    p.add_argument("--dist", type=Path)
    p.add_argument("--stage", type=Path)
    p.add_argument("--scratch", type=Path)
    p.add_argument("--unsquashfs", type=Path, default=Path("/usr/bin/unsquashfs"))
    print(json.dumps(verify(p.parse_args()), sort_keys=True))


if __name__ == "__main__":
    main()
