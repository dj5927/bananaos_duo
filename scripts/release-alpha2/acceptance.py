#!/usr/bin/env python3
"""Offline alpha.1 -> exact run 50941054996 alpha.2 pre-publication acceptance."""
import argparse, gzip, hashlib, importlib.util, json, os
from pathlib import Path, PurePosixPath
import re, stat, struct, subprocess, sys, tarfile, tempfile, zlib

HOME=Path(__file__).resolve().parent
REPO=HOME.parent.parent
ORIGINAL=HOME/"check-file-backed-ota.py"
spec=importlib.util.spec_from_file_location("fileota",ORIGINAL)
o=importlib.util.module_from_spec(spec); sys.modules[spec.name]=o; spec.loader.exec_module(o)
V1,V2="0.8.0-alpha.1","0.8.0-alpha.2"
C1="a82df78210ab2aaf0a932cb5994acd5347ff82e6"
C2="35b612d94d88a90bc1039cb5980eef37e9087487"
TREE="c4c5bedc4b0117f3dbfc8dec6d6d2fc315fee6f3"
FEED_RUN="50941054996"
STOCK=Path(o.archive_name(V1))
STOCK_SHA="3c086ead3bbc4cb4ebffe6c62267049ad29f7572104c52d58ac1b9be01f8a0d6"
KERNEL1="baaaeb334a00e270f7be610c7d6e41e10bbec0b36ad688c8db0776cc7df554cf"
DTB_SHA="edb658582997d6c7ed0c8af5e3602436607fee6f448a162fc724d553cf0d6eb4"
BOARD="overlay/buildroot/board/duolite/"
BACKPORT=BOARD+"linux-patches/4-0213-wifi-ath10k-send-pmf-peers-to-wmi-tlv-firmware.patch"
BACKPORT_SHA="6fb667db617e7db7adc9de1a08baa181a8f9534b372e6a24e667cdeb93325a51"
PFX="banana-duolite-"+V2
PORTROOTS={"patches","overlay","scripts","docs","tests",".github","README.md","LICENSE","THIRD_PARTY.md","VERSION","sources.json","Makefile",".gitmodules"}
EXCLUDED={".git",".buildroot",".duolite-prepared","__pycache__","rc-obj","stock-menu-obj"}
STOCK_OPT="BR2_PACKAGE_BANANAFRONT=y","BR2_PACKAGE_LIBRETRO_FBNEO=y"
MAX_FILE=8<<30
need=o.need

def git(repo,*args):
    return subprocess.check_output(["git","-C",str(repo),*args],timeout=45)
def blob(repo,commit,name):
    return git(repo,"cat-file","blob",commit+":"+name)
def pin(value):
    need(isinstance(value,str) and o.SHA_RE.fullmatch(value),"independent SHA-256 pin required")
    return value

def unique_pairs(pairs):
    out={}
    for key,value in pairs:
        need(key not in out,"duplicate JSON key: "+key)
        out[key]=value
    return out
def decode(raw):
    return json.loads(raw.decode(),object_pairs_hook=unique_pairs)

def config_and_header(data):
    need(128<=len(data)<=128<<20 and data[56:60]==b"ARM\x64","invalid native arm64 Image header")
    text_offset, image_size, flags=struct.unpack_from("<QQQ",data,8)
    pe=struct.unpack_from("<I",data,60)[0]
    need(image_size>=len(data) and image_size<=128<<20 and text_offset<2<<20 and not flags&1
         and data.startswith(b"MZ") and 64<=pe<=len(data)-6
         and data[pe:pe+6]==b"PE\x00\x00\x64\xaa","invalid native arm64 EFI/Image geometry")
    start,end=b"IKCFG_ST",b"IKCFG_ED"
    need(data.count(start)==1 and data.count(end)==1,"missing or ambiguous embedded effective kernel config")
    lo=data.index(start)+len(start); hi=data.index(end)
    need(lo+20<=hi and hi-lo<=2<<20,"invalid embedded config span")
    dec=zlib.decompressobj(wbits=31)
    cfg=dec.decompress(data[lo:hi],2<<20)
    need(dec.eof and not dec.unused_data and not dec.unconsumed_tail
         and b"CONFIG_ARM64=y\n" in cfg and b"CONFIG_IKCONFIG=y\n" in cfg,"invalid embedded config")
    return (text_offset,flags),cfg

def compare_images(base, candidate, expected):
    expected=pin(expected)
    src,new=(p.read_bytes() for p in (base,candidate))
    b,c=config_and_header(src),config_and_header(new)
    need(o.sha_bytes(new)==expected and expected!=o.sha_bytes(src),"candidate Image unpinned or not rebuilt")
    need(b==c,"effective kernel config or native boot geometry changed")
    return o.sha_bytes(c[1])

def root_version(p,ver,unsquashfs,libs):
    env={"PATH":os.defpath,"LC_ALL":"C"}
    if libs is not None:env["LD_LIBRARY_PATH"]=str(libs.resolve(strict=True))
    for key,want in {"board":b"duolite\n","release":(ver+"\n").encode(),"stage":b"Alpha\n"}.items():
        r=subprocess.run([str(unsquashfs),"-cat",str(p),"etc/banana/"+key],capture_output=True,env=env,timeout=60,check=True)
        need(r.stdout==want,"internal rootfs board/release/stage mismatch "+key)

def compare_boot(base,proposed,candidate_digest,unsquashfs,libs):
    for p in (base/o.DTB,proposed/o.DTB):
        need(o.digest(p)==DTB_SHA,"Duo DTB changed")
    need(o.digest(base/"Image")==KERNEL1,"baseline kernel changed")
    config=compare_images(base/"Image",proposed/"Image",candidate_digest)
    need(o.digest(base/"rootfs.squashfs")!=o.digest(proposed/"rootfs.squashfs"),"candidate rootfs unchanged")
    root_version(base/"rootfs.squashfs",V1,unsquashfs,libs)
    root_version(proposed/"rootfs.squashfs",V2,unsquashfs,libs)
    stock=o.extract_programs(base/"rootfs.squashfs",unsquashfs,libs)
    need(o.extract_programs(proposed/"rootfs.squashfs",unsquashfs,libs)==stock,"installed updater/boot scripts changed")
    return config,stock

def tracked(repo):
    need(git(repo,"rev-parse",C2+"^{tree}").decode().strip()==TREE,"wrong exact candidate source tree")
    seen={}
    for line in git(repo,"ls-tree","-r","-z",C2).split(b"\0"):
        if not line: continue
        head,path=line.decode().split("\t"); mode,kind,sha=head.split()
        if path.split("/")[0] in PORTROOTS and kind=="blob" and not EXCLUDED.intersection(path.split("/")):
            seen[path]=(mode,sha)
    return seen

def kernel_contract(repo):
    changed=git(repo,"diff","--name-only",C1,C2,"--",
                BOARD+"linux-patches",BOARD+"banana-kernel-patches",BOARD+"dts",
                BOARD+"linux-rocknix.config",BOARD+"linux-banana.fragment",BOARD+"duolite.mk",
                BOARD+"openabl",BOARD+"openabl-source.json",BOARD+"post-build.sh",BOARD+"post-image.sh",
                BOARD+"fan.dtsi",BOARD+"genimage.cfg",BOARD+"banana.conf",
                "overlay/buildroot/package/linux","overlay/buildroot/patches/linux","sources.json").decode().splitlines()
    need(changed==[BACKPORT],"unexpected kernel input, wrapper, DTB-source, or source pin change")
    patch=blob(repo,C2,BACKPORT)
    need(o.sha_bytes(patch)==BACKPORT_SHA,"ROCKNIX backport payload differs")
    area=re.findall(rb"^\+\+\+ b/([^\r\n]+)",patch,re.M)
    need(area==[b"drivers/net/wireless/ath/ath10k/mac.c"] and
         len(re.findall(rb"^@@ ",patch,re.M))==1,"effective kernel patch touches unapproved code")
    cfg="overlay/buildroot/configs/banana_duolite_defconfig"
    a=blob(repo,C1,cfg).splitlines()
    b=blob(repo,C2,cfg).splitlines()
    need([v for v in b if v.decode() not in STOCK_OPT]==a
         and all(b.count(v.encode())==1 for v in STOCK_OPT),"Buildroot defconfig changed beyond known non-kernel additions")
    return {"patch":BACKPORT,"sha256":BACKPORT_SHA}

def manifest(value,components,upstream,openabl):
    expect={"device":"Retroid Pocket Duo Lite","board":"duolite","version":V2,
            "repository":"dj5927/bananaos_duo","port_commit":C2,
            "components":{k:v[0] for k,v in components.items()},"upstream":upstream,
            "includes_user_data":False,"openabl":openabl}
    need(type(value) is dict and value==expect and value.get("includes_user_data") is False,
         "release manifest does not match exact remote commit/version/component sources")

def assets(folder):
    sums=o.checked_regular(folder/"SHA256SUMS-duolite.txt",32000).read_text(encoding="ascii")
    files={}
    for line in sums.splitlines():
        m=re.fullmatch(r"([a-f0-9]{64})  ([A-Za-z0-9._-]+)",line)
        need(m is not None and m[2] not in files,"invalid/duplicate asset sums")
        files[m[2]]=m[1]
    mains={PFX+".img.gz",PFX+".update.tar","release-manifest.json"}
    legal=PFX+"-sources.tar.gz"
    extra=set(files)-mains
    ordered=sorted(extra)
    need(mains<=set(files) and
         (extra=={legal} or (len(extra)>=2 and ordered==[legal+f".part{i:03d}" for i in range(len(extra))])),
         "unexpected release inventory or source archive split")
    need({p.name for p in folder.iterdir()}==set(files)|{"SHA256SUMS-duolite.txt"},"extra/missing unsealed asset")
    for name,sha in files.items():
        need(o.digest(o.checked_regular(folder/name,MAX_FILE))==sha,"asset hash mismatch "+name)
    return files,[folder/n for n in ordered]

class Parts:
    def __init__(self,paths):
        self.paths=iter(paths); self.f=None
    def read(self,n=-1):
        need(n>=0,"bounded source reads required"); parts=[]
        while n:
            if self.f is None:
                p=next(self.paths,None)
                if p is None: break
                self.f=p.open("rb")
            b=self.f.read(n)
            if not b: self.f.close(); self.f=None; continue
            parts.append(b); n-=len(b)
        return b"".join(parts)
    def close(self):
        if self.f is not None:self.f.close()

def source_bundle(paths, expected, repo):
    pfx="source/port/"
    critical={name.removeprefix("overlay/"):name for name in expected if name.startswith(BOARD) and
              (name.startswith(BOARD+"linux-") or name.startswith(BOARD+"banana-kernel-patches/") or
               name.startswith(BOARD+"dts/") or name.startswith(BOARD+"openabl"))}
    critical.update({ "buildroot/configs/banana_duolite_defconfig":"overlay/buildroot/configs/banana_duolite_defconfig",
                      "buildroot/board/duolite/duolite.mk":BOARD+"duolite.mk" })
    critical={"source/BananaLinux/"+k:v for k,v in critical.items()}
    required=set(critical)|{pfx+k for k in expected}
    fixed={"source/legal-info/manifest.csv","source/toolchain-runtime/buildroot.config",
           "source/toolchain-runtime/summary.csv","source/toolchain-runtime/README.txt",
           "source/buildroot/Makefile"}
    licenses=set(); kernel=[]; used=set(); all_names=set()
    parts=Parts(paths)
    try:
        with gzip.GzipFile(fileobj=parts,mode="rb") as gz:
            with tarfile.open(fileobj=gz,mode="r|") as tar:
                for member in tar:
                    name=member.name
                    pp=PurePosixPath(name)
                    need(name not in all_names and not pp.is_absolute() and ".." not in pp.parts
                         and pp.parts and pp.parts[0]=="source" and not member.issparse(),
                         "unsafe/duplicate source archive entry")
                    all_names.add(name)
                    if name in fixed and member.isreg() and member.size>0: licenses.add(name)
                    if name.startswith("source/legal-info/") and pp.name=="linux-7.3.5.tar.xz" and member.isreg() and member.size>0:
                        kernel.append(name)
                    if name in required:
                        rel=critical[name] if name in critical else name[len(pfx):]
                        mode,sha=expected[rel]
                        if member.issym() and mode=="120000":
                            data=member.linkname.encode()
                            calc=hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()
                        else:
                            need(member.isreg() and mode in ("100644","100755") and
                                 bool(member.mode&0o111)==(mode=="100755"),"source mode mismatch "+name)
                            h=hashlib.sha1(b"blob "+str(member.size).encode()+b"\0")
                            with tar.extractfile(member) as fd:
                                for block in iter(lambda:fd.read(4<<20),b""): h.update(block)
                            calc=h.hexdigest()
                        need(calc==sha,"nonmatching corresponding source "+name)
                        used.add(name)
                    elif (name.startswith(pfx) or name.startswith("source/BananaLinux/buildroot/board/duolite/linux-")
                          or name.startswith("source/BananaLinux/buildroot/board/duolite/banana-kernel-patches/")
                          or name.startswith("source/BananaLinux/buildroot/board/duolite/dts/")
                          or name.startswith("source/BananaLinux/buildroot/board/duolite/openabl")) and not member.isdir():
                        raise o.Rejected("unexpected untracked port source "+name)
            for _ in iter(lambda:gz.read(4<<20),b""): pass # check all gzip trailer bytes
    finally: parts.close()
    need(used==required and licenses==fixed and len(kernel)==1,"incomplete corresponding source/archive provenance")
    return {"portPaths":len(expected),"preparedKernelPaths":len(critical),"legalLinuxArchive":kernel[0]}

def accept(a):
    need(o.digest(ORIGINAL)=="ae9086a79656457b62cb8c5faf0018e410bfb6ab6800456a75e331da94311f26",
         "file-backed acceptance harness changed")
    m=tracked(a.repo)
    kernel=kernel_contract(a.repo)
    if a.source_only:
        return {"state":"source_contract_verified_not_artifact_accepted","run":FEED_RUN,"commit":C2,
                "tree":TREE,"kernelInput":kernel,"portTrackedPaths":len(m)}
    need(a.dist is not None,"artifact directory required")
    want_ota=pin(a.ota_sha256); want_image=pin(a.image_sha256)
    sums,parts=assets(a.dist)
    need(sums[o.archive_name(V2)]==want_ota,"artifact OTA not independently pinned")
    with tempfile.TemporaryDirectory(prefix="duolite-alpha2-QA-",dir=a.scratch) as td:
        t=Path(td).resolve()
        base=t/"stock"; proposed=t/"candidate"
        base.mkdir(); proposed.mkdir()
        old=t/o.archive_name(V1); current=t/o.archive_name(V2)
        o.copy_and_pin(a.stock,old,STOCK_SHA); o.verify_archive(old,V1,base)
        o.copy_and_pin(a.dist/o.archive_name(V2),current,want_ota)
        r=o.verify_archive(current,V2,proposed)
        need(r["Image"][0]==want_image,"OTA Image independent pin mismatch")
        config,boot=compare_boot(base,proposed,want_image,a.unsquashfs,a.libs)
        manifest(decode((a.dist/"release-manifest.json").read_bytes()),r,
                 decode(blob(a.repo,C2,"sources.json")),decode(blob(a.repo,C2,BOARD+"openabl-source.json")))
        legal=source_bundle(parts,m,a.repo)
        baseline=o.Baseline(V1,base)
        for name,active,download,fault in (("roundtrip_a","a",True,None),("roundtrip_b","b",False,None),
                                          ("interrupt_a","a",False,"interrupt"),("readback_b","b",False,"corrupt")):
            with tempfile.TemporaryDirectory(prefix=name+"-",dir=t) as scene:
                o.Harness(Path(scene),baseline,current,V2,r,boot,active).verify_cases(download=download,fault=fault)
            print("PASS "+name,flush=True)
    return {"state":"offline_file_backed_acceptance_passed","run":FEED_RUN,"commit":C2,"tree":TREE,
            "kernelImageSha256":want_image,"effectiveKernelConfigSha256":config,"otaSha256":want_ota,
            "kernelInput":kernel,"sources":legal,"actualHardware":False,"publication":False}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source-only",action="store_true"); p.add_argument("--dist",type=Path)
    p.add_argument("--ota-sha256"); p.add_argument("--image-sha256")
    p.add_argument("--repo",type=Path,default=REPO); p.add_argument("--stock",type=Path,default=STOCK)
    p.add_argument("--scratch",type=Path)
    p.add_argument("--unsquashfs",type=Path,default=Path("/usr/bin/unsquashfs"))
    p.add_argument("--libs",type=Path)
    try: print(json.dumps(accept(p.parse_args()),sort_keys=True))
    except (o.Rejected, OSError, ValueError, tarfile.TarError, EOFError, subprocess.SubprocessError) as exc:
        p.exit(1,"BLOCKED: "+str(exc)+"\n")
if __name__=="__main__": main()
