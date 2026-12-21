from pathlib import Path
from tempfile import TemporaryDirectory
import json
import runpy
import os
import struct
import unittest
import uuid
import zlib

from board_manifest import gate,read_tree,incoming_class
from verify_board_vectors import config_check,dtb_check,image_check,BOOT_OFFSET,BOOT_BYTES,SLOT_BYTES,SECTOR,MS_BASIC,LINUX

HERE=Path(__file__).resolve().parent
SOURCE=Path(os.environ.get("DUO_QA_SOURCE", HERE/"baseline" if (HERE/"baseline").exists() else HERE.parents[1]))
FAT=runpy.run_path(str(SOURCE/"scripts/duo_boot_fat.py"))["assert_duo_boot_fat"]
DTB=Path(os.environ.get("DUO_QA_DTB", HERE.parent/"duolite-ota65-staged/images65/sm6125-retroid-pocket-duo-lite.dtb"))

def fixtures(path, *, corrupt_gpt=False, missing_flag=False, wrong_fat=False,
             duplicate_slot=False, wrong_slots=False):
    def u(i):return uuid.UUID(f"00000000-0000-4000-8000-{i:012d}").bytes_le
    boot=BOOT_OFFSET//SECTOR
    boot_n=BOOT_BYTES//SECTOR
    slot=SLOT_BYTES//SECTOR
    p2=boot+boot_n
    p3=p2+slot
    sectors=p3+slot+4096
    entries=bytearray(16<<10)
    for n,(typ,start,count,flags,name) in enumerate([
        (MS_BASIC,boot,boot_n,0 if missing_flag else 1<<63,"boot"),
        (LINUX,p2,slot,0,"banana-root-a"),
        (LINUX,p3,slot//2 if wrong_slots else slot,0,"banana-root-b"),
    ]):
        o=128*n; uv=u(2 if duplicate_slot and n==2 else n+1)
        struct.pack_into("<16s16sQQQ",entries,o,typ.bytes_le,uv,start,start+count-1,flags)
        raw=name.encode("utf-16-le")
        entries[o+56:o+56+len(raw)]=raw
    def gpt(self_lba,other,entry_lba):
        b=bytearray(SECTOR)
        struct.pack_into("<8sIIIIQQQQ16sQIII",b,0,b"EFI PART",0x10000,92,0,0,self_lba,other,34,
                         sectors-34,u(9),entry_lba,128,128,zlib.crc32(entries))
        struct.pack_into("<I",b,16,zlib.crc32(b[:92]))
        return b
    mbr=bytearray(SECTOR); mbr[450]=0xee; mbr[510:]=b"\x55\xaa"
    fat=bytearray(SECTOR); fat[510:]=b"\x55\xaa"
    struct.pack_into("<HBHBHHBH",fat,11,512,8,8,2,0 if wrong_fat else 512,0,0xf8,256)
    struct.pack_into("<I",fat,32,524288)
    with path.open("wb") as f:
        f.truncate(sectors*SECTOR)
        f.write(mbr);f.write(gpt(1,sectors-1,2));f.write(entries)
        f.seek(BOOT_OFFSET);f.write(fat)
        f.seek((sectors-33)*SECTOR);f.write(entries)
        header=gpt(sectors-1,1,sectors-33)
        if corrupt_gpt:header[72]^=1
        f.seek((sectors-1)*SECTOR);f.write(header)

class Contracts(unittest.TestCase):
    def test_tracked_tree_is_exact_and_replaced_path_rejected(self):
        manifest=json.loads((HERE/'board-manifest.json').read_text())
        local=HERE/'recipient.tree'
        baseline=read_tree(local) if local.exists() else {
            p:{k:v[k] for k in ("mode","type","oid")}
            for p,v in manifest["recipient"].items()
        }
        self.assertEqual(gate(manifest,baseline),[])
        cfg="overlay/buildroot/board/duolite/genimage.cfg"
        altered={**baseline,cfg:{**baseline[cfg],"oid":"0"*40}}
        self.assertEqual(gate(manifest,altered),[cfg])
        self.assertEqual(incoming_class("system/rootfs/usr/libexec/banana/emmc-install.py"),
                         "do-not-ship-rgds-device-path")
        self.assertEqual(incoming_class("system/rootfs/usr/libexec/banana/update"),
                         "manual-board-dependency-review")

    def test_exact_bls_source_and_real_staged_dtb(self):
        self.assertEqual(config_check(SOURCE)["hardware"]["BANANA_TOP_ROTATION"],"270")
        if DTB.is_file():
            self.assertEqual(dtb_check(DTB)["bottom"],{"width":1280,"height":960})

    @unittest.skipUnless(DTB.is_file(), "DUO_QA_DTB required for real DTB checks")
    def test_missing_wifi_compatible_rejected(self):
        with TemporaryDirectory() as d:
            fake=Path(d)/"mutated.dtb"
            original=DTB.read_bytes()
            fake.write_bytes(original.replace(b"qcom,wcn3990-wifi",b"qcom,wcn399X-wifi"))
            with self.assertRaisesRegex(ValueError,"wcn3990"):dtb_check(fake)

    def test_fresh_regular_image_geometry(self):
        with TemporaryDirectory() as d:
            image=Path(d)/"disk.img";fixtures(image)
            observed=image_check(image,FAT)
            self.assertEqual(observed["fat"],"FAT16")
            self.assertNotEqual(observed["slotA"],observed["slotB"])

    def test_geometry_negative_paths(self):
        for option,reason in [
            ("missing_flag","Windows-safe"),("wrong_fat","requires the tested FAT16"),
            ("duplicate_slot","duplicate/zero PARTUUID"),("wrong_slots","wrong Duo slot"),
            ("corrupt_gpt","GPT header CRC"),
        ]:
            with self.subTest(option=option), TemporaryDirectory() as d:
                image=Path(d)/"disk.img";fixtures(image,**{option:True})
                with self.assertRaisesRegex(ValueError,reason):image_check(image,FAT)

if __name__=="__main__":unittest.main(verbosity=2)
