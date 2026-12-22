import gzip, hashlib, io, json, shutil, struct, tarfile, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
import acceptance as a

def native(change=b"x", config=b"CONFIG_ARM64=y\nCONFIG_IKCONFIG=y\n", flags=10):
    x=bytearray(512)
    x[:2]=b"MZ"; x[56:60]=b"ARM\x64"; x[80:86]=b"PE\0\0\x64\xaa"
    struct.pack_into("<QQQ",x,8,0,4096,flags)
    struct.pack_into("<I",x,60,80)
    return bytes(x)+change+b"IKCFG_ST"+gzip.compress(config,mtime=0)+b"IKCFG_ED"
def put(root,name,data):
    p=root/name; p.write_bytes(data); return p

def add(t,name,data,mode=0o644):
    m=tarfile.TarInfo(name);m.size=len(data);m.mode=mode;t.addfile(m,io.BytesIO(data))

class Spec(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup); self.d=Path(tmp.name)
        self.base=self.d/"base";self.base.mkdir(); self.cand=self.d/"cand";self.cand.mkdir()
        self.old=put(self.base,"Image",native(b"a"));self.new=put(self.cand,"Image",native(b"b"))
    def test_same_effective_config_different_firmware(self):
        cfg=a.compare_images(self.old,self.new,a.o.digest(self.new))
        self.assertRegex(cfg,"^[a-f0-9]{64}$")
        with self.assertRaisesRegex(a.o.Rejected,"not rebuilt"):
            a.compare_images(self.old,self.old,a.o.digest(self.old))
    def test_native_header_config_and_outer_hash_tamper(self):
        with self.assertRaisesRegex(a.o.Rejected,"unpinned"):
            a.compare_images(self.old,self.new,"0"*64)
        for n,errmsg in [(b"silently-corrupt","invalid native"),(native(config=b"CONFIG_ARM64=y\nCONFIG_IKCONFIG=y\nCONFIG_OTHER=y\n"),"effective"),
                         (native(flags=11),"geometry"),(native()+b"IKCFG_ST","ambiguous")]:
            self.new.write_bytes(n)
            with self.assertRaisesRegex(a.o.Rejected,errmsg):
                a.compare_images(self.old,self.new,a.o.digest(self.new))
    def test_dtb_scripts_and_internal_meta(self):
        for p in (self.base,self.cand):put(p,a.o.DTB,b"dtb")
        put(self.base,"rootfs.squashfs",b"old"); put(self.cand,"rootfs.squashfs",b"new")
        with patch.object(a,"KERNEL1",a.o.digest(self.old)),patch.object(a,"DTB_SHA",a.o.sha_bytes(b"dtb")),patch.object(a,"root_version") as v:
            with patch.object(a.o,"extract_programs",side_effect=[{"update":"stock"},{"update":"stock"}]):
                cfg,_=a.compare_boot(self.base,self.cand,a.o.digest(self.new),None,None)
                self.assertEqual(v.call_count,2)
            with patch.object(a.o,"extract_programs",side_effect=[{"update":"stock"},{"update":"tamper"}]):
                with self.assertRaisesRegex(a.o.Rejected,"scripts changed"):
                    a.compare_boot(self.base,self.cand,a.o.digest(self.new),None,None)
            (self.cand/a.o.DTB).write_bytes(b"tamper")
            with self.assertRaisesRegex(a.o.Rejected,"DTB changed"):
                a.compare_boot(self.base,self.cand,a.o.digest(self.new),None,None)
        with patch.object(a.subprocess,"run",return_value=type("F",(),{"stdout":b"rgds\n"})()):
            with self.assertRaisesRegex(a.o.Rejected,"internal rootfs"):
                a.root_version(self.old,a.V2,"tool",None)
    def test_exact_release_json(self):
        v={"device":"Retroid Pocket Duo Lite","board":"duolite","version":a.V2,"repository":"dj5927/bananaos_duo",
           "port_commit":a.C2,"components":{"Image":"foo"},"upstream":{},"includes_user_data":False,"openabl":{}}
        a.manifest(v,{"Image":("foo",12)},{},{})
        for k,value in (("version",a.V1),("port_commit","a6d27a0d79b081f853edca04ed1334dc2d74b2d6"),("includes_user_data",0),("openabl",{"wrong":True})):
            with self.assertRaisesRegex(a.o.Rejected,"release manifest"):
                a.manifest(dict(v,**{k:value}),{"Image":("foo",12)},{},{})
        with self.assertRaisesRegex(a.o.Rejected,"duplicate"):
            a.decode(b'{"port_commit":"current","port_commit":"wrong"}')
    def test_source_split_provenance_tamper(self):
        d=b"one"
        gh=hashlib.sha1(b"blob 3\0"+d).hexdigest()
        special={"overlay/buildroot/configs/banana_duolite_defconfig","overlay/"+a.BOARD.removeprefix("overlay/")+"duolite.mk"}
        expected={name:("100644",gh) for name in {"README.md"}|special}
        legal=["source/legal-info/manifest.csv","source/toolchain-runtime/buildroot.config","source/toolchain-runtime/summary.csv",
               "source/toolchain-runtime/README.txt","source/buildroot/Makefile","source/legal-info/sources/linux/linux-7.3.5.tar.xz"]
        for case in ("valid","tamper","duplicate","missing","unsafe"):
            out=io.BytesIO()
            with tarfile.open(fileobj=out,mode="w:gz") as t:
                for k in (legal[:-1] if case=="missing" else legal): add(t,k,d)
                for name in special:
                    add(t,"source/port/"+name,d)
                    add(t,"source/BananaLinux/"+name.removeprefix("overlay/"),d)
                add(t,"source/port/README.md",b"bad" if case=="tamper" else d)
                if case=="duplicate": add(t,"source/port/README.md",d)
                if case=="unsafe": add(t,"source/../out",d)
            raw=out.getvalue()
            parts=[put(self.d,"p0",raw[:11]),put(self.d,"p1",raw[11:])]
            if case=="valid":self.assertEqual(a.source_bundle(parts,expected,None)["portPaths"],3)
            else:
                with self.subTest(case=case), self.assertRaises(a.o.Rejected):a.source_bundle(parts,expected,None)

if __name__=="__main__":unittest.main()
