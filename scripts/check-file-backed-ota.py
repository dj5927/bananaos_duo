#!/usr/bin/env python3
"""Acceptance through the stock Duo updater shell logic with file-backed A/B."""
from __future__ import annotations
import argparse
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import os
import re
import shutil
import stat
import subprocess
import sys
import tarfile
import tempfile

HOME=Path(__file__).resolve().parent
LEGACY=HOME.parent/"duolite-ota65-staged"
P65="0.1.0-alpha.65"
P64="0.1.0-alpha.64"
P65_SHA="818b9fcfe4cbb999a95619fcc7eacefedf7b09431e51c622042f462aaa248f8a"
P64_FILES={
    "rootfs.squashfs":"89421698679a7dd9399a63c91194ae6f7bbc6c173474d0872c16c91d59969e72",
    "Image":"f65b4c1fd69b5d8fc0491cf002e47e555f08aa3c7d0927b28462b9b9e09859c1",
    "sm6125-retroid-pocket-duo-lite.dtb":"edb658582997d6c7ed0c8af5e3602436607fee6f448a162fc724d553cf0d6eb4",
}
UPSTREAM_SHA={
    "update":"c9ca7302b9e47fb0e4aa2b660471819ecdbbdb576d0faa69e4eb6a0e2d72208c",
    "update-duolite-boot":"617defb053f4ae2f7904e5aaec0900dc9567036b898f23009d4ede5f50402809",
}
SLOT_BYTES=1<<30
UUID={"a":"606ada03-7065-4ad0-9f17-bde2dcc7e80a","b":"0e2358aa-6223-41c3-b0f6-c279f9bf8a66"}
KARGS="rootfstype=squashfs ro rootwait console=ttyMSM0,115200n8"
DTB="sm6125-retroid-pocket-duo-lite.dtb"
PAYLOAD=("Image",DTB,"rootfs.squashfs")
MEMBERS=set(PAYLOAD)|{"sha256sums","VERSION","board"}
ARCHIVE_LIMIT=SLOT_BYTES+(160<<20)
VERSION_RE=re.compile(r"[0-9]{1,3}(?:\.[0-9]{1,3}){2,3}(?:-[A-Za-z0-9]+(?:\.[A-Za-z0-9]+){0,4})?\Z")
SHA_RE=re.compile(r"[0-9a-f]{64}\Z")
FEED="https://api.github.com/repos/dj5927/bananaos_duo/releases?per_page=20"
BASEURL="https://github.com/dj5927/bananaos_duo/releases/download/"


class Rejected(RuntimeError):
    pass


def need(test, reason):
    if not test:
        raise Rejected(reason)


def sha_bytes(data):
    return hashlib.sha256(data).hexdigest()


def digest(path, length=None):
    with path.open("rb") as f:
        if length is None:
            return hashlib.file_digest(f,"sha256").hexdigest()
        h=hashlib.sha256()
        while length:
            data=f.read(min(length,4<<20))
            need(bool(data),"short mocked slot readback")
            h.update(data)
            length-=len(data)
        return h.hexdigest()


def checked_regular(path, limit):
    p=Path(path).absolute()
    s=p.lstat()
    need(stat.S_ISREG(s.st_mode) and 0 < s.st_size <= limit,f"not a bounded regular file: {p.name}")
    return p


def archive_name(version):
    need(VERSION_RE.fullmatch(version) is not None,"unsupported release version format")
    return "banana-duolite-"+version+".update.tar"


def copy_and_pin(source, dest, wanted):
    src=checked_regular(source,ARCHIVE_LIMIT)
    fd=os.open(src,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,"rb") as inp, dest.open("xb") as out:
        first=os.fstat(inp.fileno())
        need(stat.S_ISREG(first.st_mode) and 0<first.st_size<=ARCHIVE_LIMIT,"unsafe input OTA")
        h=hashlib.sha256()
        count=0
        for data in iter(lambda:inp.read(4<<20),b""):
            count+=len(data)
            need(count<=first.st_size,"OTA input grew")
            h.update(data)
            out.write(data)
        now=os.fstat(inp.fileno())
        need(count==first.st_size==now.st_size and first.st_mtime_ns==now.st_mtime_ns
             and first.st_ctime_ns==now.st_ctime_ns and h.hexdigest()==wanted,"outer OTA SHA-256 changed")


def verify_archive(archive, version, extract_payload=None):
    prefix=archive_name(version)[:-4]+"/"
    records={}
    with tarfile.open(archive,"r:") as tar:
        for m in tar:
            need(m.name.startswith(prefix),"bad OTA top-level prefix")
            name=m.name[len(prefix):]
            need(name in MEMBERS and name not in records and m.isreg() and not m.issparse()
                 and not m.mode&0o7000 and set(m.pax_headers)<= {"mtime"},"unexpected, duplicate or unsafe OTA member")
            bound=SLOT_BYTES if name=="rootfs.squashfs" else 128<<20 if name=="Image" else 1<<20 if name==DTB else 4096
            need(0<m.size<=bound,"OTA member size out of bounds")
            with tar.extractfile(m) as fd:
                if name not in PAYLOAD:
                    payload=fd.read(bound+1)
                    need(len(payload)==m.size,"short metadata read")
                    records[name]=payload
                    continue
                h=hashlib.sha256()
                total=0
                out=(extract_payload/name).open("xb") if extract_payload is not None else None
                try:
                    for data in iter(lambda:fd.read(4<<20),b""):
                        total+=len(data); h.update(data)
                        if out is not None:
                            out.write(data)
                finally:
                    if out is not None: out.close()
                need(total==m.size,"short streamed payload")
                records[name]=(h.hexdigest(),total)
    need(set(records)==MEMBERS,"incomplete OTA")
    need(records["VERSION"]==(version+"\n").encode() and records["board"]==b"duolite\n","wrong board or version")
    expected={k:records[k][0] for k in PAYLOAD}
    expected.update({k:sha_bytes(records[k]) for k in ("VERSION","board")})
    checked={}
    for line in records["sha256sums"].decode("ascii").splitlines():
        match=re.fullmatch(r"([0-9a-f]{64}) [ *](.+)",line)
        need(match is not None and match[2] in expected and match[2] not in checked,"invalid OTA member checksum list")
        checked[match[2]]=match[1]
    need(checked==expected,"OTA member hash or checksum inventory mismatch")
    return {k:records[k] for k in PAYLOAD}


def extract_programs(root, unsquashfs, libs):
    need(shutil.which(str(unsquashfs)) is not None,"unsquashfs executable unavailable")
    clean={"PATH":os.defpath,"LC_ALL":"C"}
    if libs is not None:
        clean["LD_LIBRARY_PATH"]=str(libs.resolve(strict=True))
    out={}
    for name, sha in UPSTREAM_SHA.items():
        p=subprocess.run([str(unsquashfs),"-cat",str(root),"usr/libexec/banana/"+name],
                         capture_output=True,env=clean,timeout=60,check=True)
        need(0<len(p.stdout)<50000 and sha_bytes(p.stdout)==sha,"updater/boot helper differs from exact installed stock SHA")
        out[name]=p.stdout.decode("utf-8","strict")
    return out


def rebase_physical_names(script, prefix):
    # Interface substitution only; no bypass of logical mount/game/device/BLS guards.
    for old in ("/proc/sys/vm/drop_caches","/proc/self/mountinfo","/proc/cmdline","/proc/mounts","/proc/$p/cmdline",
                "/sys/class/block/","/sys/dev/block/","/dev/mmcblk0","/dev/$running","/dev/$inactive","/boot"):
        script=script.replace(old,str(prefix)+old)
    for old,new in (('[ -b "$PART" ]','[ -f "$PART" ]'),('[ -b "'+str(prefix)+'/dev/$running" ]','[ -f "'+str(prefix)+'/dev/$running" ]')):
        script=script.replace(old,new)
    need("duolite_guard() { :; }" not in script,"physical guard was bypassed")
    return script


CURL=r'''import json,os,re,sys
from pathlib import Path
root=Path(os.environ["FIXTURE_ROOT"])
mapping=json.loads((root/"fixture-urls.json").read_text())
args=sys.argv[1:]
assert args and args[-1] in mapping
url=Path(mapping[args[-1]])
assert url.resolve().parent==root/"feed" and url.is_file() and not url.is_symlink()
for i,arg in enumerate(args):
    if arg in ("-o","-D"):
        target=Path(args[i+1])
        assert target.is_absolute() and target.resolve().is_relative_to(root)
    assert arg not in ("--config","-K")
real=os.environ["FIXTURE_REAL_CURL"]
os.execv(real,[real,"-q","--proto","=file",*args[:-1],url.as_uri()])
'''
DD=r'''import os,sys,stat,subprocess
from pathlib import Path
root=Path(os.environ["FIXTURE_ROOT"])
args=sys.argv[1:]
ops=dict(arg.split("=",1) for arg in args)
src=Path(ops["if"]); dst=Path(ops["of"])
assert src.resolve()==src and src.is_relative_to(root/"data"/"updates"/".unpack")
assert dst.resolve()==dst and dst.parent==root/"dev" and dst.name in ("mmcblk0p2","mmcblk0p3")
assert src.is_file() and not src.is_symlink() and stat.S_ISREG(dst.lstat().st_mode)
running="mmcblk0p2" if (root/"run"/"slot").read_text().strip()=="a" else "mmcblk0p3"
assert dst.name!=running
with (root/"mock-dd.log").open("a") as log: log.write(dst.name+" "+ops["seek"]+"\n")
if os.getenv("FIXTURE_WRITE_FAULT")=="interrupt" and ops["seek"]=="1":
    sys.exit(1)
rc=subprocess.run([os.environ["FIXTURE_REAL_DD"],*args]).returncode
if rc==0 and os.getenv("FIXTURE_WRITE_FAULT")=="corrupt" and ops["seek"]=="1":
    with dst.open("r+b") as fd:
        first=fd.read(1)[0]
        fd.seek(0)
        fd.write(bytes((first^1,)))
sys.exit(rc)
'''

@dataclass(frozen=True)
class Baseline:
    version:str
    files:Path


class Harness:
    def __init__(self, root, baseline, candidate, ver, records, sources, active="a"):
        self.root,self.active,self.baseline,self.candidate,self.ver,self.records=root,active,baseline,candidate,ver,records
        self.boot,self.run,self.data,self.feed=(root/n for n in ("boot","run","data","feed"))
        for n in ("boot/loader/entries","boot/dtbs/qcom","data/updates","run","feed","proc/self",
                  "proc/sys/vm","sys/class/block/mmcblk0p2","sys/class/block/mmcblk0p3","sys/dev/block","dev","bin"):
            (root/n).mkdir(parents=True,exist_ok=True)
        self.entry=self.boot/"loader/entries/banana.conf"
        self.recovery=self.boot/"loader/entries/banana-recovery.conf"
        self.live,self.other=("a","b") if active=="a" else ("b","a")
        self.part=lambda slot:root/"dev"/("mmcblk0p2" if slot=="a" else "mmcblk0p3")
        shutil.copyfile(baseline.files/"Image",self.boot/"Image")
        shutil.copyfile(baseline.files/DTB,self.boot/"dtbs/qcom"/DTB)
        self.entry.write_text("title BananaOS Duo Lite bring-up\nlinux /Image\ndevicetree /dtbs/qcom/"+DTB+
                              "\noptions root=PARTUUID="+UUID[active]+" "+KARGS+"\n")
        (self.run/"disk").write_text(str(root/"dev/mmcblk0")+"\n")
        (root/"dev/mmcblk0").touch()
        for i,s in ((2,"a"),(3,"b")):
            part=self.part(s)
            if s==active: shutil.copyfile(baseline.files/"rootfs.squashfs",part)
            else: part.touch()
            with part.open("r+b") as f:
                if s==self.other:
                    f.seek(SLOT_BYTES-4096); f.write(("unused-slot-tail:"+s).encode())
                f.truncate(SLOT_BYTES)
            sysd=root/"sys/class/block"/part.name
            (sysd/"size").write_text(str(SLOT_BYTES//512)+"\n")
            (sysd/"dev").write_text("179:"+str(i)+"\n")
            (sysd/"uevent").write_text("PARTNAME=banana-root-"+s+"\n")
            (root/"sys/dev/block"/("179:"+str(i))).symlink_to(sysd,target_is_directory=True)
        self.set_running(active)
        self.watch={self.data/"roms/nds/acceptance.nds":b"local-owned ROM sentinel",
                    self.data/"saves/acceptance.sav":b"local-owned save sentinel",
                    self.data/"states/acceptance.state":b"local-owned savestate sentinel",
                    self.data/"config/per-game.cfg":b"existing-game-option=enabled\n"}
        for p,c in self.watch.items(): p.parent.mkdir(parents=True); p.write_bytes(c)
        self.expect_source={n:digest(baseline.files/n) for n in PAYLOAD}
        self.live_hash=digest(self.part(self.live))
        self.tail=self.part(self.other).open("rb")
        self.tail.seek(SLOT_BYTES-4096); self.tail_bytes=self.tail.read(4096); self.tail.close()
        self.updates=self.data/"updates"
        for name, script in sources.items():
            (root/name).write_text(rebase_physical_names(script,root))
        self.mock("mount",'#!/bin/sh\n[ "$1" = -o ] && [ "$3" = '+str(self.boot)+' ]\n')
        self.mock("sync","#!/bin/sh\nexit 0\n")
        self.mock("sfdisk",'#!/bin/sh\n[ "$1" = --part-uuid ] && [ "$2" = '+str(root/"dev/mmcblk0")+' ] || exit 10\ncase "$3" in 2) echo '+UUID["a"]+';; 3) echo '+UUID["b"]+';; *) exit 9;; esac\n')
        self.mock("curl","#!"+sys.executable+"\n"+CURL)
        self.mock("dd","#!"+sys.executable+"\n"+DD)
        self.env={"PATH":str(root/"bin")+":"+os.defpath,"LC_ALL":"C","HOME":str(root),
                  "BANANA_RUN":str(self.run),"BANANA_DATA":str(self.data),"BANANA_BOARD":"duolite",
                  "BANANA_VERSION":baseline.version,"BANANA_UPDATE_BOOT_HELPER":str(root/"update-duolite-boot"),
                  "BANANA_UPDATE_FEED":FEED,"BANANA_UPDATE_REUSE":"0","BANANA_UPDATE_FREE_KB":"4000000",
                  "FIXTURE_ROOT":str(root),"FIXTURE_REAL_DD":str(shutil.which("dd")),
                  "FIXTURE_REAL_CURL":str(shutil.which("curl"))}

    def mock(self,name,script):
        p=self.root/"bin"/name; p.write_text(script); p.chmod(0o700)

    def set_running(self,slot):
        (self.run/"slot").write_text(slot+"\n")
        idx=2 if slot=="a" else 3
        (self.root/"proc/self/mountinfo").write_text("25 24 179:"+str(idx)+" / / ro - squashfs "
                                                    +str(self.part(slot))+" ro\n")
        (self.root/"proc/cmdline").write_text("root=PARTUUID="+UUID[slot]+" "+KARGS+"\n")
        (self.root/"proc/mounts").write_text(str(self.part(slot))+" / squashfs ro 0 0\n")

    def invoke(self,*args,ok=True,**extra):
        r=subprocess.run(["/bin/sh",str(self.root/"update"),*map(str,args)],env={**self.env,**extra},
                         stdin=subprocess.DEVNULL,capture_output=True,text=True,timeout=150)
        need((r.returncode==0)==ok, str(args[0])+" failed the expected outcome: "+(r.stdout+r.stderr).strip()[-900:])
        return r.stdout+r.stderr

    def release_feed(self):
        package=self.feed/self.candidate.name
        os.link(self.candidate,package)
        sums=self.feed/"SHA256SUMS-duolite.txt"
        self.want_sum=digest(package)
        sums.write_text(self.want_sum+"  "+package.name+"\n")
        def row(ver, board, *, draft=False, pre=True, with_sum=True):
            u=BASEURL+"v"+ver+"/"
            return dict(tag_name="v"+ver,draft=draft,prerelease=pre,body="Fixture only",
                        assets=[dict(size=package.stat().st_size,browser_download_url=u+f"banana-{board}-{ver}.update.tar")]
                        +[dict(size=sums.stat().st_size,browser_download_url=u+sums.name)]*with_sum)
        listing=self.feed/"feed.json"
        listing.write_text(json.dumps([row("99.1.0","duolite",draft=True),
            row("99.0.0","rgds",pre=False),row("98.0.0","duolite",with_sum=False),
            row(self.ver,"duolite"),row(self.baseline.version,"duolite")]))
        u=BASEURL+"v"+self.ver+"/"
        (self.root/"fixture-urls.json").write_text(json.dumps({FEED:str(listing),u+package.name:str(package),u+sums.name:str(sums)}))
        return sums

    def unchanged(self):
        need(digest(self.part(self.live))==self.live_hash,"mock original slot changed")
        for p,data in self.watch.items(): need(p.read_bytes()==data,"user sentinel changed")
        need(digest(self.boot/"Image")==self.expect_source["Image"] and
             digest(self.boot/"dtbs/qcom"/DTB)==self.expect_source[DTB],"fresh-image original boot files changed")
        with self.part(self.other).open("rb") as f:
            f.seek(SLOT_BYTES-4096); need(f.read(4096)==self.tail_bytes,"out-of-span guard changed")

    def expect_entry(self,p,slot,expected_version=None):
        title,image,dtb,options=p.read_text().splitlines()
        need(image=="linux /"+slot+"/Image" and dtb=="devicetree /"+slot+"/"+DTB and
             options=="options root=PARTUUID="+UUID[slot]+" "+KARGS,"BLS moved root, paths, or kernel arguments incorrectly")
        if expected_version: need(expected_version in title,"candidate version missing from BLS title")

    def verify_cases(self, *, download, fault):
        before=self.entry.read_bytes()
        if fault:
            # Full logical guard is live on the fake /proc + /sys. No writes on
            # a dying game or a mounted other slot, then inject the fault.
            (self.run/"game.pid").write_text("100000\n")
            out=self.invoke("apply",self.candidate,ok=False)
            need("return to the launcher" in out,"game-running safety predicate not enforced")
            (self.run/"game.pid").unlink()
            with (self.root/"proc/mounts").open("a") as f: f.write(str(self.part(self.other))+" /stale squashfs ro 0 0\n")
            out=self.invoke("apply",self.candidate,ok=False)
            need("inactive root is mounted" in out,"inactive-mount safety predicate not enforced")
            self.set_running(self.live)
            need(not (self.root/"mock-dd.log").exists(),"safety guard let an install start")
            out=self.invoke("apply",self.candidate,ok=False,FIXTURE_WRITE_FAULT=fault)
            need(("reads back wrong" if fault=="corrupt" else "writing slot") in out, "fault was not detected by stock updater")
            need(self.entry.read_bytes()==before and not (self.boot/self.other/"Image").exists(),
                 "incomplete slot became bootable")
            self.expect_entry(self.recovery,self.live)
            self.invoke("switch",self.other,ok=False)
            self.unchanged()
            return
        if download:
            sums=self.release_feed()
            (self.data/"settings.conf").write_text("update_prerelease=off\n")
            answer=self.invoke("check")
            need("prerelease_setting=off" in answer and "state=newer" not in answer,"trial hidden setting ignored")
            (self.data/"settings.conf").write_text("update_prerelease=on\n")
            answer=self.invoke("check")
            need("state=newer\n" in answer and "latest="+self.ver+"\n" in answer
                 and "file="+self.candidate.name+"\n" in answer
                 and "skipped_other_board=1" in answer and "skipped_no_sums=1" in answer,
                 "wrong-board/draft/unsealed/higher version won discovery")
            sums.write_text("0"*64+"  "+self.candidate.name+"\n")
            out=self.invoke("download",ok=False)
            need("SHA-256 doesn't match" in out and not (self.updates/self.candidate.name).exists(),
                 "wrong release SHA wasn't rejected")
            sums.write_text(self.want_sum+"  "+self.candidate.name+"\n")
            self.invoke("download")
            package=self.updates/self.candidate.name
            need(digest(package)==self.want_sum,"downloaded archive differs")
            need("\t"+self.ver+"\tduolite" in self.invoke("list"),"local package discovery failed")
        else:
            package=self.candidate
        self.invoke("apply",package)
        self.expect_entry(self.entry,self.other,self.ver)
        self.expect_entry(self.recovery,self.live)
        for n,(expected,bytes_) in self.records.items():
            path=self.part(self.other) if n=="rootfs.squashfs" else self.boot/self.other/n
            need(digest(path,bytes_)==expected,"independent readback mismatch: "+n)
        need((self.boot/self.other/"VERSION").read_text().strip()==self.ver,"slot version missing")
        self.set_running(self.other)
        self.invoke("switch",self.live)
        self.expect_entry(self.entry,self.live)
        self.expect_entry(self.recovery,self.other,self.ver)
        self.unchanged()


def compare_pinned_kernel_build_metadata(stock, candidate, expected_sha):
    """Accept only independently identified build metadata in one exact Image pair."""
    need(expected_sha=="baaaeb334a00e270f7be610c7d6e41e10bbec0b36ad688c8db0776cc7df554cf",
         "unexpected qualified candidate kernel SHA")
    need(digest(stock)=="f65b4c1fd69b5d8fc0491cf002e47e555f08aa3c7d0927b28462b9b9e09859c1"
         and digest(candidate)==expected_sha, "pinned stock or candidate kernel changed")
    a,b=stock.read_bytes(),candidate.read_bytes()
    need(len(a)==len(b)==32475648 and a[:64]==b[:64] and a[56:60]==b"ARMd",
         "kernel architecture, size or executable header changed")
    spans=[]
    host=re.compile(rb"\(@[0-9a-f]{12}\)")
    host_spans=[(20054235,20054250),(20054398,20054413),(23062691,23062706)]
    for image in (a,b):
        values=[image[i:j] for i,j in host_spans]
        need(len(set(values))==1 and all(host.fullmatch(v) for v in values),
             "build-host field changed shape")
    spans.extend(host_spans)
    dates=re.compile(rb"(?:Mon|Tue|Wed|Thu|Fri|Sat|Sun) [A-Z][a-z]{2} [ 0-3][0-9] [0-2][0-9]:[0-5][0-9]:[0-5][0-9] UTC 2026")
    date_spans=[(23062833,23062861),(32075354,32075382)]
    for image in (a,b):
        values=[image[i:j] for i,j in date_spans]
        need(len(set(values))==1 and all(dates.fullmatch(v) for v in values)
             and all(image[i-20:i].endswith(b"PREEMPT_DYNAMIC ") for i,j in date_spans),
             "build timestamp no longer bound to the kernel banner")
    spans.extend(date_spans)
    gnu=bytes.fromhex("040000001400000003000000474e5500")
    need(a[28390300:28390316]==b[28390300:28390316]==gnu,
         "GNU note does not identify the build ID field")
    spans.append((28390316,28390336))
    for image in (a,b):
        times=[]
        for off,name in ((29640616,b"dev"),(29640732,b"dev/console"),(29640856,b"root")):
            header=image[off:off+110]
            need(re.fullmatch(rb"070701[0-9A-F]{104}",header) is not None
                 and int(header[54:62],16)==0 and int(header[94:102],16)==len(name)+1
                 and image[off+110:off+111+len(name)]==name+b"\0",
                 "initramfs build metadata not bound to an empty stock bootstrap entry")
            times.append(header[46:54])
        need(len(set(times))==1,"unexpected initramfs entry timestamp differences")
    spans.extend((off+46,off+54) for off in (29640616,29640732,29640856))
    cursor=0
    for i,j in sorted(spans):
        need(a[cursor:i]==b[cursor:i],
             "candidate kernel differs outside proven build metadata at or after byte "+str(cursor))
        cursor=j
    need(a[cursor:]==b[cursor:],"candidate kernel tail contains a non-metadata difference")
    print("PASS: stock/candidate kernel code and configuration byte-identical outside exact build metadata",flush=True)


def workflow(args):
    known=bool(args.known_65)
    ver=P65 if known else args.version
    candidate=(LEGACY/"ota-candidate"/archive_name(P65)) if known else args.candidate
    wanted=P65_SHA if known else args.candidate_sha256
    need(ver is not None and candidate is not None and isinstance(wanted,str) and SHA_RE.fullmatch(wanted) is not None,
         "candidate version, path and expected SHA-256 required")
    with tempfile.TemporaryDirectory(prefix="duo-file-ota-",dir=HOME) as tmp:
        t=Path(tmp).resolve()
        cand=t/archive_name(ver)
        copy_and_pin(candidate,cand,wanted)
        proposed=t/"candidate"; proposed.mkdir()
        candidate_components=verify_archive(cand,ver,proposed)
        if known:
            baseline=Baseline(P64,LEGACY/f"banana-duolite-{P64}.update")
            need(all(digest(checked_regular(baseline.files/k,SLOT_BYTES))==sha for k,sha in P64_FILES.items()),
                 "alpha.64 exact anchor components changed")
        else:
            original=t/archive_name(P65)
            stock=args.stock65 or LEGACY/"ota-candidate"/archive_name(P65)
            need(ver!=P65,"candidate cannot have existing release version")
            copy_and_pin(stock,original,P65_SHA)
            parts=t/"stock";parts.mkdir()
            verify_archive(original,P65,parts)
            baseline=Baseline(P65,parts)
        need(digest(baseline.files/DTB)==candidate_components[DTB][0],
             "Duo DTB differs from pinned baseline")
        if digest(baseline.files/"Image")!=candidate_components["Image"][0]:
            need(args.kernel_build_metadata_sha256 is not None,
                 "Duo boot kernel differs from pinned baseline")
            compare_pinned_kernel_build_metadata(baseline.files/"Image",proposed/"Image",
                                                   args.kernel_build_metadata_sha256)
        else:
            need(args.kernel_build_metadata_sha256 is None,
                 "unexpected build metadata override for an identical kernel")
        need(digest(baseline.files/"rootfs.squashfs")!=candidate_components["rootfs.squashfs"][0],"candidate rootfs unchanged")
        boot=extract_programs(baseline.files/"rootfs.squashfs",args.unsquashfs,args.libs)
        target_boot=extract_programs(proposed/"rootfs.squashfs",args.unsquashfs,args.libs)
        need(target_boot==boot,"candidate cannot claim the tested stock rollback path")
        for name, active, download, fault in (
            ("roundtrip_a","a",True,None),("roundtrip_b","b",False,None),
            ("interrupt_a","a",False,"interrupt"),("readback_b","b",False,"corrupt"),
        ):
            with tempfile.TemporaryDirectory(prefix=name+"-",dir=t) as scene:
                Harness(Path(scene),baseline,cand,ver,candidate_components,boot,active).verify_cases(download=download,fault=fault)
            print("PASS "+name,flush=True)
    return {"state":"file_backed_ota_acceptance_passed","baseline":baseline.version,"candidate":ver,
            "candidateSha256":wanted,"programsSha256":UPSTREAM_SHA,"candidateUpdaterPreserved":True,
            "actualHardware":False,
            "releaseFeed":"offline mocked asset URLs only","realBootOrStorageWrite":False}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--known-65",action="store_true",help="exact historical reproducibility vector, alpha.64 to .65")
    p.add_argument("--candidate",type=Path); p.add_argument("--candidate-sha256")
    p.add_argument("--kernel-build-metadata-sha256")
    p.add_argument("--version"); p.add_argument("--stock65",type=Path)
    p.add_argument("--unsquashfs",type=Path,default=LEGACY/"tools/usr/bin/unsquashfs")
    p.add_argument("--libs",type=Path,default=LEGACY/"tools/lib/x86_64-linux-gnu")
    args=p.parse_args()
    try: print(json.dumps(workflow(args),sort_keys=True))
    except (Rejected,OSError,ValueError,tarfile.TarError,subprocess.SubprocessError) as e:
        p.exit(1,"BLOCKED: "+str(e)+"\n")


if __name__=="__main__": main()
