import importlib.util
import io
from pathlib import Path
import sys
import tarfile
import tempfile
import unittest
from hashlib import sha256

H=Path(__file__).parent
spec=importlib.util.spec_from_file_location("accept",H/"check-file-backed-ota.py")
a=importlib.util.module_from_spec(spec); sys.modules[spec.name]=a; spec.loader.exec_module(a)
VERSION="0.8.0.38-alpha.1"

class Preflight(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory(); self.addCleanup(t.cleanup)
        self.root=Path(t.name); self.archive=self.root/a.archive_name(VERSION)
        self.prefix=self.archive.name[:-4]+"/"
    def fixture(self,extra=None,kind=None):
        files=dict(zip(a.PAYLOAD,(b"kernel",b"boarddtb",b"root_squashfs")))
        files.update(VERSION=(VERSION+"\n").encode(),board=b"duolite\n")
        files["sha256sums"]="".join(sha256(v).hexdigest()+"  "+k+"\n" for k,v in files.items()).encode()
        if kind=="bad-sum": files["rootfs.squashfs"]+=b"!"
        with tarfile.open(self.archive,"w",format=tarfile.PAX_FORMAT) as t:
            for name,data in files.items():
                info=tarfile.TarInfo(self.prefix+name); info.size=len(data)
                if kind=="link" and name=="Image":
                    info.type=tarfile.SYMTYPE; info.linkname="/dev/null"; t.addfile(info); continue
                if kind=="pax" and name=="Image":
                    info.pax_headers={"path":self.prefix+"../../outside"}
                if kind=="approved-mtime":
                    info.pax_headers={"mtime":"1797800729.472432"}
                t.addfile(info,io.BytesIO(data))
            if extra:
                info=tarfile.TarInfo(extra); info.size=1; t.addfile(info,io.BytesIO(b"x"))
    def test_valid_board_bundle_and_stock_pax_mtime(self):
        self.fixture(kind="approved-mtime")
        result=a.verify_archive(self.archive,VERSION)
        self.assertEqual(result["rootfs.squashfs"],(sha256(b"root_squashfs").hexdigest(),13))
    def test_reject_duplicate_traversal_symlinks_and_bad_sums(self):
        for extra,kind in ((self.prefix+"Image",None),(self.prefix+"../outside",None),
                           (None,"link"),(None,"pax"),(None,"bad-sum")):
            with self.subTest(extra=extra,kind=kind):
                self.fixture(extra=extra,kind=kind)
                with self.assertRaises(a.Rejected): a.verify_archive(self.archive,VERSION)
    def test_reject_unpinned_archive_and_nonregular(self):
        self.fixture()
        dest=self.root/"copy"
        with self.assertRaises(a.Rejected): a.copy_and_pin(self.archive,dest,"0"*64)
        alias=self.root/"alias"; alias.symlink_to(self.archive)
        with self.assertRaises(a.Rejected): a.copy_and_pin(alias,self.root/"copy2","0"*64)
    def test_mock_does_not_stub_guard_logic(self):
        source=(a.LEGACY/"build/source/system/rootfs/usr/libexec/banana/update-duolite-boot").read_text()
        mock=a.rebase_physical_names(source,self.root)
        for needle in ("duolite_guard() {", "running root does not match SD slot",
                       "inactive root has mounted filesystems","return to the launcher before updating"):
            self.assertIn(needle,mock)
        self.assertIn(str(self.root)+"/proc/self/mountinfo",mock)
        self.assertNotIn('duolite_guard() { :; }',mock)

if __name__=="__main__":
    unittest.main()
