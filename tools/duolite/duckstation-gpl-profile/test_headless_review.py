from hashlib import sha256
import os
from pathlib import Path
import runpy
import subprocess
import tempfile
import unittest
from unittest.mock import patch

stage = Path(__file__).resolve().parent
d=runpy.run_path(str(stage/"duckstation-gpl-headless-review.py"))
launch=d["launch"]
Blocked=d["Blocked"]
PROFILE=d["PROFILE"]
SOCKET=d["SOCKET"]

def elf():
    return b"\x7fELF\x02\x01"+b"\0"*12+b"\xb7\x00mock-not-an-executable"

class Fixture(unittest.TestCase):
    def setUp(self):
        td=tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.root=Path(td.name)
        self.private=self.root/"private"; self.private.mkdir(mode=0o700)
        self.profile=self.private/PROFILE; self.profile.mkdir(mode=0o700)
        self.legacy=self.root/"legacy"; self.legacy.mkdir()
        self.appdir=self.root/"app"; self.appdir.mkdir()
        for folder in ("resources","translations"): (self.appdir/folder).mkdir()
        for p,b in ((self.legacy,b"legacy"),(self.profile,b"new")):
            for f in ("SLUS-00001_1.mcd","SLUS-00001_1.sav","settings.ini"):
                (p/f).write_bytes(b+f.encode())
        self.snap=self.fingerprints()
        self.kw=dict(private=self.private,environ={})
        for k,p in (("app",self.appdir/"duckstation-qt"),("weston",self.root/"weston"),
                    ("sandbox",self.root/"bwrap")):
            p.write_bytes(elf()); p.chmod(0o700); self.kw[k]=p
        self.kw["rom"]=self.root/"-- test rom.chd"
        self.kw["rom"].write_bytes(b"fake disc")
        self.kw["bios"]=self.root/"bios.bin"
        self.kw["bios"].write_bytes(b"0"*524288)
        sig=sha256(elf()).hexdigest()
        self.seal=d["Seal"](d["SOURCE"],"6.9.1",sig,sig,sig,True)

    def fingerprints(self):
        return {p/child.name:sha256(child.read_bytes()).hexdigest()
                for p in (self.legacy,self.profile) for child in p.iterdir()}
    def test_default_block_and_no_file_changes(self):
        with patch("subprocess.Popen",side_effect=AssertionError("spawn")):
            with self.assertRaises(Blocked): launch(None,**self.kw)
        self.assertEqual(self.fingerprints(),self.snap)
    def test_preflight_rejects_lease_candidate_marker_wrong_qt_symlink_and_elf(self):
        def assert_block(seal=None):
            with patch("subprocess.Popen",side_effect=AssertionError("spawn")), self.assertRaises((Blocked,OSError)):
                launch(seal or self.seal,**self.kw)
        self.kw["environ"]={"BANANA_DRM_LEASE_FD":""}; assert_block()
        self.kw["environ"]={"WAYLAND_DISPLAY":"foreign"}; assert_block()
        self.kw["environ"]={}
        (self.appdir/"portable.txt").touch(); assert_block(); (self.appdir/"portable.txt").unlink()
        wrong=d["Seal"](d["SOURCE"],"6.12.1",*([sha256(elf()).hexdigest()]*3),True)
        assert_block(wrong)
        self.kw["rom"].unlink(); self.kw["rom"].symlink_to(next(self.legacy.iterdir())); assert_block()
        self.kw["rom"].unlink(); self.kw["rom"].write_bytes(b"fake")
        self.kw["app"].write_bytes(b"invalid"); assert_block()
        self.assertEqual(self.fingerprints(),self.snap)
    def test_reject_profile_aliases_without_changing_old_bytes(self):
        alias=self.profile/"alias.mcd"
        src=self.legacy/"SLUS-00001_1.mcd"
        with patch("subprocess.Popen",side_effect=AssertionError("spawn")):
            alias.symlink_to(src)
            with self.assertRaises(Blocked): launch(self.seal,**self.kw)
            alias.unlink()
            os.link(src,alias)
            with self.assertRaises(Blocked): launch(self.seal,**self.kw)
            alias.unlink()
        self.assertEqual(self.fingerprints(),self.snap)
    def test_real_orchestration_with_synthetic_children_and_mocked_private_socket(self):
        fixture=self
        class Child:
            def __init__(self,cmd,**kw):
                assert "--backend=headless" in cmd and "--renderer=pixman" in cmd
                assert "--unshare-all" in cmd and "/dev/dri" not in " ".join(cmd)
                root=Path(cmd[cmd.index("--bind")+1])
                (root/SOCKET).touch() # mock socket; cloud denies Unix socket creation
                self.live=True
            def poll(self): return None if self.live else 0
            def terminate(self): self.live=False
            def wait(self,timeout=None): return 0
        def mock_app(cmd,**kw):
            self.assertEqual(cmd[-1],"/media/test.chd")
            self.assertIn("wayland",cmd)
            self.assertIn(str(fixture.profile),cmd)
            self.assertNotIn(str(fixture.legacy)," ".join(cmd))
            self.assertNotIn("/dev/dri"," ".join(cmd))
            self.assertNotIn("WAYLAND_SOCKET",kw["env"])
            self.assertNotIn("capture_output",kw)
            return subprocess.CompletedProcess(cmd,17)
        real_path=launch.__globals__["path"]
        def mock_path(item, check_mode, owner=None):
            if item.name==SOCKET:
                self.assertEqual(item.parent.parent,self.private)
                self.assertTrue(item.exists())
                return item
            return real_path(item,check_mode,owner)
        with patch("subprocess.Popen",side_effect=Child),patch("subprocess.run",side_effect=mock_app),patch.dict(launch.__globals__,{"path":mock_path}):
            self.assertEqual(launch(self.seal,**self.kw),17)
        self.assertEqual(self.fingerprints(),self.snap)
        self.assertEqual(list(self.private.iterdir()),[self.profile])

if __name__=="__main__":
    unittest.main()
