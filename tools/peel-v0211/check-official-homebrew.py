#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Inventory the pinned official .11 unprotected input probe; execute nothing."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import tarfile

ARCHIVE = "3d5366e3077b9756090c784be836bba435cd497f781e0d3138c16a33516bd3fd"
PROBE = "442646a802868217210ebda742e169501f24bf1259a264323ce5aea9d50dba28"
PROBE_C = "b4e7b30cfb6f6ddf0dab01b2e8fda1df1c3c4e89022cd4609021f23b334e488a"
CORE_COMMIT = "249b6c58e719dddc5a4aad1b5d2d432047e42320"
RGDS_CORE = {
    "runtime/azahar_dynamic_libretro.so": "5da21bc9575b3fca0fc552f07364c475ed9d101bae639bd5f6a241823c0b71ea",
    "runtime/azahar_libretro.so": "a00d50fd86a5a8dc433f83de2979eecf0576f929d997de0d2c436aeaf1ba8002",
    "runtime/mesa/libgallium-26.3.1.so": "7d8f07321f33fbec70549b25c8f6550016e225b32f813677f6ed6f4312c08045",
}
PROBE_MEMBER = "standalone/assets/files/probe.3dsx"
MEMBERS = {
    PROBE_MEMBER, "standalone/probe.c", "standalone/assets/assets.lock",
    "standalone/vendor/THIRD-PARTY-NOTICES.txt", "standalone/r35net/SHA256SUMS",
    "standalone/r35net/BUILD.md", "standalone/mesa/README.md", "core/GIT-COMMIT",
}

def require(ok, issue):
    if not ok:
        raise ValueError(issue)

def verify_fixture(data):
    require(len(data)==110820 and hashlib.sha256(data).hexdigest()==PROBE,
            "probe is not the exact official unprotected fixture")
    tag, header_size, reloc_size, version, flags, code, ro, data_bss, bss = struct.unpack_from("<4sHHIIIIII",data)
    require(tag==b"3DSX" and header_size==32 and reloc_size==8 and version==0 and flags==0 and bss<=data_bss,
            "unexpected public 3DSX header")
    counts=struct.unpack_from("<6I",data,header_size)
    data_length=data_bss-bss
    segment_end=header_size+3*reloc_size+code+ro+data_length
    require(segment_end+4*sum(counts)==len(data) and bss>0,"unexpected unprotected fixture layout")
    return {"format":"3DSX","bytes":len(data),"code":code,"rodata":ro,
            "data":data_length,"bss":bss,"relocation_entries":sum(counts)}

def verify_archive(path):
    with path.open("rb") as f:
        require(hashlib.file_digest(f,"sha256").hexdigest()==ARCHIVE,"not the pinned v0.2.11 archive")
    data={}
    with tarfile.open(path,"r|gz") as t:
        for m in t:
            n=m.name.removeprefix("./")
            if n not in MEMBERS:
                continue
            require(m.isfile() and m.size<=262144 and n not in data,"unexpected selected source member")
            data[n]=t.extractfile(m).read()
    require(data.keys()==MEMBERS,"missing source/probe or its notices")
    probe=verify_fixture(data[PROBE_MEMBER])
    require(hashlib.sha256(data["standalone/probe.c"]).hexdigest()==PROBE_C,"unexpected maintainer source")
    lock=[line.split("\t") for line in data["standalone/assets/assets.lock"].decode().splitlines()
          if not line.startswith("#")]
    active=[line for line in lock if len(line)>=5 and line[2]=="probe.3dsx"]
    require(len(active)==1 and active[0][:5]==[PROBE,"110820","probe.3dsx","assets/files/probe.3dsx","see-notices"],
            "probe and block of publisher license notices do not agree")
    notices=data["standalone/vendor/THIRD-PARTY-NOTICES.txt"].decode().lower()
    require("libctru" in notices and "newlib" in notices,"expected official probe notices")
    core_pairs=dict(flip[::-1] for flip in (line.split() for line in
                    data["standalone/r35net/SHA256SUMS"].decode().splitlines() if line.strip()))
    require(core_pairs==RGDS_CORE and data["core/GIT-COMMIT"].decode().strip()==CORE_COMMIT and
            "r35net.1" in data["standalone/r35net/BUILD.md"].decode() and
            all(x in data["standalone/mesa/README.md"].decode() for x in ("Panfrost","Mali-G52")),
            "runtime release provenance mismatch")
    return {
        "release":"Peel 3DS v0.2.11",
        "fixture":probe,
        "fixture_sha256":PROBE,
        "fixture_source_sha256":PROBE_C,
        "runtime_tag":"r35net.1",
        "runtime_published_target":"RG DS Plus Mali-G52/Panfrost",
        "runtime_Duo_homebrew_only":"not_qualified",
        "result":"fixture_verified_runtime_not_run",
        "kernel_access":"none",
    }

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("official_v0211_archive",type=Path)
    a=p.parse_args()
    try:
        print(json.dumps(verify_archive(a.official_v0211_archive),ensure_ascii=False,sort_keys=True))
    except (ValueError,OSError,tarfile.TarError) as e:
        p.error(str(e))

if __name__=="__main__":
    main()
