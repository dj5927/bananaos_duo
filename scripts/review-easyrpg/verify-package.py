"""Validate the package target, not the complete firmware image."""
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys

PILOT = "usr/lib/banana/duolite-easyrpg/"
NOTICES = "usr/share/licenses/duolite-easyrpg/"
PLAYER = PILOT + "easyrpg/easyrpg-player"
SDL = PILOT + "common/lib/libSDL2-2.0.so.0"
EXPECTED = {
    "duo-easyrpg-player": {PLAYER, NOTICES+"PLAYER-COPYING", NOTICES+"LIBLCF-COPYING"},
    "duo-easyrpg-sdl2": {SDL, NOTICES+"SDL2-LICENSE.txt"},
    "duo-easyrpg-liblcf": set(),
}
RECEIPTS = {"usr/share/banana/duolite/easyrpg-kms-pilot":b"duolite-easyrpg-kms-pilot-v1\n",
            "usr/share/banana/duolite/easyrpg-compact-control":b"easyrpg-compact-control-v1\n"}
WRAPPER = "usr/libexec/banana/run-rpg-duolite"

def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()

def require(ok, reason):
    if not ok:
        raise ValueError(reason)

def inventory(arm, target):
    owned = {p:set() for p in EXPECTED}
    all_owned = {}
    for record in (arm/"build").glob("*/.files-list.txt"):
        for line in record.read_text().splitlines():
            owner, rel=line.split(",",1)
            rel=rel.removeprefix("./")
            require(not rel.startswith("/") and ".." not in Path(rel).parts, "invalid ownership row")
            all_owned.setdefault(owner,set()).add(rel)
            if owner in owned:
                owned[owner].add(rel)
    require(owned==EXPECTED, "unexpected private package ownership delta: "+repr(owned))
    runtime = {str(p.relative_to(target)) for group in (PILOT, NOTICES)
               for p in (target/group).rglob("*") if p.is_symlink() or p.is_file()}
    require(runtime == set.union(*EXPECTED.values()), "unexpected private runtime or license file")
    require(not os.path.lexists(target/"usr/lib/banana/duolite-easyrpg-sdk"), "staging SDK leaked")
    require(not os.path.lexists(target/"run/banana/duo-easyrpg-kyuhachi-menu-trial"), "opt-in marker packaged")
    require(not any(re.search(r"(^|/)(mkxp(?:-z)?|libQt6[^/]*)$", p, re.I)
                    for rows in all_owned.values() for p in rows), "excluded runtime appeared")
    for name,data in RECEIPTS.items():
        file=target/name
        require(file.is_file() and not file.is_symlink() and stat.S_IMODE(file.stat().st_mode)==0o644
                and file.read_bytes()==data, "wrong built immutable receipt evidence: "+name)
    return {owner: sorted(rows) for owner,rows in sorted(all_owned.items())}

def check(q, source):
    arm=q/"arm"; target=arm/"target"
    row=inventory(arm,target)
    modules=[PLAYER,SDL]
    for name in modules:
        path=target/name
        exe=subprocess.check_output(["readelf","-h","-d",path],text=True)
        require(re.search(r"Machine:\s+AArch64",exe) and not re.search(r"\((?:RPATH|RUNPATH)\)",exe),
                "unexpected architecture or embedded runtime path")
    rels=list(set.union(*EXPECTED.values()) | set(RECEIPTS) | {WRAPPER})
    legal = sorted(str(p.relative_to(arm/"legal-info")) for p in (arm/"legal-info").rglob("*") if p.is_file())
    for name in EXPECTED:
        require(any(name in p for p in legal), "missing corresponding source/legal inputs: "+name)
    require((q/"evidence/package-info.json").stat().st_size>0, "dependency metadata missing")
    path=q/"evidence/install-owners.json"
    path.write_text(json.dumps(row,sort_keys=True,indent=2)+"\n")
    return {"schema":1,"scope":"fresh package target, not final image",
            "combinedCommit":source,
            "paths":{name:digest(target/name) for name in sorted(rels)},
            "ownerInventorySha256":digest(path),
            "packageClosureMetadataSha256":digest(q/"evidence/package-info.json"),
            "variantConfigSha256":digest(arm/".config"),
            "stockConfigSha256":digest(q/"evidence/board-default.config"),
            "correspondingSourceItems":[p for p in legal if any(n in p for n in EXPECTED)]}

if __name__=="__main__":
    print("Checking exact private payload, dependency ownership, receipts and provenance")
    q=Path(sys.argv[1]); (q/"inventory.json").write_text(json.dumps(check(q,sys.argv[2]),sort_keys=True,indent=2)+"\n")
