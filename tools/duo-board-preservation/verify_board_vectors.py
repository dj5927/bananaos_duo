#!/usr/bin/env python3
"""Read-only Duo Lite FAT/GPT/BLS/DTB fixtures; accepts regular files only."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import stat
import struct
import uuid
import zlib

BOOT_OFFSET = 16 << 20
BOOT_BYTES = 256 << 20
SLOT_BYTES = 1 << 30
SECTOR = 512
LINUX = uuid.UUID("0fc63daf-8483-4772-8e79-3d69d8477de4")
MS_BASIC = uuid.UUID("ebd0a0a2-b9e5-4433-87c0-68b6b72699c7")
EXPECTED_DTB = {
    "model": ["Retroid Pocket Duo Lite"],
    "compatible": ["retroidpocket,duolite", "qcom,sm6125"],
    "top": {"width": 1080, "height": 1920, "rotation": 270},
    "bottom": {"width": 1280, "height": 960},
    "speakers": ["SPK_L", "SPK_R"],
    "audio": ["RetroidPocketDuoLite"],
    "suppliers": ["pmi632", "sm6125-dp", "wl818s", "bottom-panel", "wcn3990", "wcn3950-bt", "wcd9370", "pwm-fan", "simple-battery"],
}

def regular(path):
    p = Path(path)
    if not stat.S_ISREG(p.lstat().st_mode):
        raise ValueError("regular file required; block devices and symlinks refused")
    return p

def require(check, name):
    if not check: raise ValueError(name)

def config_check(root):
    r=Path(root)
    board=r/"overlay/buildroot/board/duolite"
    text=(board/"genimage.cfg").read_text()
    markers=[
        'extraargs = "-a -F 16 -s 8 -R 8"', 'size = 256M',
        'partition-table-type = "gpt"', 'no-automount = true', 'offset = 16M',
        'partition-uuid = "@DUO_ROOT_A@"', 'partition-uuid = "@DUO_ROOT_B@"',
        'file Image', 'file loader/entries/banana.conf',
        'file dtbs/qcom/sm6125-retroid-pocket-duo-lite.dtb',
    ]
    require(all(m in text for m in markers) and text.count("size = 1G")==2,
            "Duo FAT16/A-B source geometry changed")
    bls=(board/"banana.conf").read_text()
    require("linux /Image\n" in bls and "devicetree /dtbs/qcom/sm6125-retroid-pocket-duo-lite.dtb\n" in bls
            and "root=PARTUUID=@DUO_ROOT_A@ rootfstype=squashfs ro" in bls,
            "Duo BLS fresh-install contract changed")
    hw=(board/"rootfs/etc/banana/hardware.env").read_text()
    wanted={"BANANA_TOP":"DSI-1","BANANA_BOTTOM":"DP-1","BANANA_TOP_ROTATION":"270",
            "BANANA_TOUCH":"4c80000.i2c","BANANA_TOUCH_TOP":"4a88000.i2c","BANANA_SERIAL_MODESET":"1"}
    actual=dict(re.findall(r"^export (\w+)=(\S+)$",hw,re.M))
    require(all(actual.get(k)==v for k,v in wanted.items()), "Duo display/touch controller changed")
    conf=(r/"overlay/buildroot/configs/banana_duolite_defconfig").read_text()
    for marker in ("qcom/sm6125-retroid-pocket-duo-lite", "BR2_PACKAGE_MESA3D_ADRENO=y",
                   "BR2_PACKAGE_QCOM_ADRENO_FIRMWARE=y", "BR2_PACKAGE_ALSA_UCM_CONF=y"):
        require(marker in conf, "Duo kernel/graphics/audio build option missing: "+marker)
    return {"hardware":wanted,"fatOffset":BOOT_OFFSET,"fatBytes":BOOT_BYTES,"slotBytes":SLOT_BYTES}

def gpt_header(f,lba,sectors):
    f.seek(lba*SECTOR); sector=f.read(SECTOR)
    require(sector[:8]==b"EFI PART","GPT signature")
    rev,hlen,native_crc,_=struct.unpack_from("<IIII",sector,8)
    require(rev==0x10000 and 92<=hlen<=SECTOR,"GPT header bounds")
    check=bytearray(sector[:hlen]);check[16:20]=b"\0"*4
    require(zlib.crc32(check)==native_crc,"GPT header CRC")
    self_lba, other,first,last=struct.unpack_from("<QQQQ",sector,24)
    require(self_lba==lba and 0<other<sectors and 34<=first<=last<sectors-1, "GPT header LBA bounds")
    entry_lba,n,esize,ecrc=struct.unpack_from("<QIII",sector,72)
    length=n*esize
    require(0<n<=1024 and 128<=esize<=512 and entry_lba>=2 and entry_lba*SECTOR+length<=sectors*SECTOR,
            "GPT entry bounds")
    f.seek(entry_lba*SECTOR);entries=f.read(length)
    require(len(entries)==length and zlib.crc32(entries)==ecrc,"GPT entry CRC")
    return entries,esize,other,first,last,sector[56:72]

def image_check(path, fat_checker):
    p=regular(path); size=p.stat().st_size
    require(size % SECTOR==0 and size>BOOT_BYTES+2*SLOT_BYTES, "Duo image length")
    sectors=size//SECTOR
    with p.open("rb") as f:
        sector=f.read(SECTOR)
        require(sector[510:]==b"\x55\xaa" and sector[450]==0xee,"protective MBR")
        a,esize,b_lba,first,last,disk=gpt_header(f,1,sectors)
        require(b_lba==sectors-1,"backup GPT position")
        b,b_size,p_lba,b_first,b_last,b_disk=gpt_header(f,b_lba,sectors)
    require(b==a and esize==b_size and p_lba==1 and (first,last,disk)==(b_first,b_last,b_disk),
            "backup GPT disagrees with primary")
    used=[]
    for i in range(0,len(a),esize):
        ent=a[i:i+esize]
        if ent[:16]==b"\0"*16:continue
        typ=uuid.UUID(bytes_le=ent[:16]); pi=uuid.UUID(bytes_le=ent[16:32])
        lo,hi,flags=struct.unpack_from("<QQQ",ent,32)
        name=ent[56:128].decode("utf-16-le").rstrip("\0")
        require(first<=lo<=hi<=last,"Duo partition outside usable disk")
        used.append((i//esize+1,typ,pi,lo,hi,flags,name))
    require(len(used) in {3,4},"unexpected partition count")
    boot,a,b=used[:3]
    require([e[0] for e in used]==list(range(1,len(used)+1)),"unexpected partition numbering")
    require(len({e[2] for e in used})==len(used) and all(e[2].int for e in used),"duplicate/zero PARTUUID")
    require(all(left[4]<right[3] for left,right in zip(used,used[1:])),"overlapping/reordered partitions")
    require(boot[1]==MS_BASIC and boot[3]*SECTOR==BOOT_OFFSET and
            (boot[4]-boot[3]+1)*SECTOR==BOOT_BYTES and boot[5]&(1<<63),"Windows-safe boot geometry changed")
    for wanted,entry in zip(("banana-root-a","banana-root-b"),(a,b)):
        require(entry[1]==LINUX and entry[-1]==wanted and (entry[4]-entry[3]+1)*SECTOR==SLOT_BYTES,
                "wrong Duo slot type/label/size")
    fat_checker(p)
    return {"slotA":str(a[2]),"slotB":str(b[2]),"windowsNoAutoLetter":True,"fat":"FAT16"}

def fdt(path):
    p=regular(path);require(p.stat().st_size<=2<<20,"unexpected DTB size")
    blob=p.read_bytes()
    require(len(blob)>=40,"FDT header bounds")
    magic,total,start,strings,rsv,ver,compat,boot,stringsize,structsize=struct.unpack_from(">10I",blob)
    end=start+structsize
    require(magic==0xd00dfeed and total==len(blob) and ver>=17 and
            40<=rsv<start<=end<=strings<=strings+stringsize<=total,"FDT header")
    stack=[];nodes={};o=start
    while o+4<=end:
        token,=struct.unpack_from(">I",blob,o);o+=4
        if token==1:
            k=blob.index(0,o,end);stack.append(blob[o:k].decode());o=(k+4)&~3
            nodes["/".join(stack) or "/"]={}
        elif token==2:
            require(bool(stack),"FDT unmatched end node");stack.pop()
        elif token==3:
            require(stack and o+8<=end,"FDT property header")
            n,key=struct.unpack_from(">II",blob,o);o+=8
            require(o+n<=end and key<stringsize,"FDT property bounds")
            k=blob.index(0,strings+key,strings+stringsize)
            nodes["/".join(stack) or "/"][blob[strings+key:k].decode()]=blob[o:o+n]
            o=(o+n+3)&~3
        elif token==9:
            require(not stack,"FDT unfinished nodes");return nodes
        elif token!=4:
            raise ValueError("unknown FDT token")
    raise ValueError("missing FDT end token")

def dtb_check(path):
    nodes=fdt(path)
    def strings(props,key):return [s.decode() for s in props.get(key,b"").split(b"\0") if s]
    def find(comp):return [prop for prop in nodes.values() if comp in strings(prop,"compatible")]
    def exactly_one(comp):
        matches=find(comp);require(len(matches)==1,"DTB missing/ambiguous "+comp)
        require(strings(matches[0],"status")!=["disabled"],"DTB disabled "+comp)
        return matches[0]
    def number(props,k):
        require(len(props.get(k,b""))==4,"DTB missing "+k)
        return struct.unpack(">I",props[k])[0]
    top=exactly_one("himax,hx83112a")
    bot=exactly_one("focaltech,ft5452")
    panel=exactly_one("retroidpocket,duolite-hx83112a")
    supplier_keys={"pmi632":"qcom,pmi632-charger","sm6125-dp":"qcom,sm6125-dp",
        "wl818s":"retroidpocket,wl818s","bottom-panel":"retroidpocket,duolite-bottom-panel",
        "wcn3990":"qcom,wcn3990-wifi","wcn3950-bt":"qcom,wcn3950-bt",
        "wcd9370":"qcom,wcd9370-codec","pwm-fan":"pwm-fan","simple-battery":"simple-battery"}
    out={"model":strings(nodes["/"],"model"),"compatible":strings(nodes["/"],"compatible"),
         "top":{"width":number(top,"touchscreen-size-x"),"height":number(top,"touchscreen-size-y"),
                "rotation":number(panel,"rotation")},
         "bottom":{"width":number(bot,"touchscreen-size-x"),"height":number(bot,"touchscreen-size-y")},
         "speakers":sorted(p for n in find("awinic,aw88166") for p in strings(n,"sound-name-prefix")),
         "audio":strings(exactly_one("qcom,qrb4210-rb2-sndcard"),"model"),
         "suppliers":[key for key,val in supplier_keys.items() if exactly_one(val)]}
    require(out==EXPECTED_DTB,"Duo hardware vectors changed")
    return out

if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--source",type=Path)
    cli.add_argument("--dtb",type=Path)
    cli.add_argument("--image",type=Path)
    cfg=cli.parse_args()
    result={}
    if cfg.source:result["source"]=config_check(cfg.source)
    if cfg.dtb:result["dtb"]=dtb_check(cfg.dtb)
    if cfg.image:
        import runpy
        checker=runpy.run_path(str((cfg.source or Path("baseline"))/"scripts/duo_boot_fat.py"))
        result["image"]=image_check(cfg.image,checker["assert_duo_boot_fat"])
    if not result:cli.error("choose --source, --dtb, and/or --image")
    print(json.dumps(result,indent=2))
