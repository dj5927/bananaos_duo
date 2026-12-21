import hashlib
import importlib.util
import io
from pathlib import Path
import tarfile
import tempfile
import unittest

here = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("gate", here/"check-duolite08-update.py")
gate = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gate)
VERSION = "0.8.0-alpha.1"
COMMIT = "1" * 40
SIGNED_STOCK = here.parent/"duolite-ota65-staged/ota-candidate/banana-duolite-0.1.0-alpha.65.update.tar"


class ReadOnlyGate(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.out = Path(d.name)/"candidate.tar"
        self.root = {"Image": b"K", "sm6125-retroid-pocket-duo-lite.dtb": b"D", "rootfs.squashfs": b"S"}
        self.prefix = "banana-duolite-"+VERSION+".update/"
        self.meta = {"board": b"duolite\n", "VERSION": (VERSION+"\n").encode()}
        self.manifest = {"board":"duolite", "device":"Retroid Pocket Duo Lite", "repository":"dj5927/bananaos_duo",
            "version":VERSION, "port_commit":COMMIT, "includes_user_data":False,
            "upstream":{"BananaLinux":{"commit":gate.DONOR}},
            "components":{k:hashlib.sha256(v).hexdigest() for k,v in self.root.items()}}

    def make(self, extras=(), mismatch=False):
        payload = self.root | self.meta
        sums = "".join(hashlib.sha256(v).hexdigest()+"  "+k+"\n" for k,v in payload.items())
        if mismatch: payload["Image"] = b"x"
        payload["sha256sums"] = sums.encode()
        with tarfile.open(self.out,"w") as t:
            for k,v in list(payload.items()) + list(extras):
                item = tarfile.TarInfo(self.prefix+k)
                item.size = len(v)
                t.addfile(item, io.BytesIO(v))

    def test_archive_positive_and_extract_only_root(self):
        self.make()
        dest = self.out.parent/"root"
        self.assertEqual(gate.package(self.out, VERSION, dest), self.manifest["components"])
        self.assertEqual(dest.read_bytes(), b"S")

    def test_manifest_pins_full_base(self):
        self.assertEqual(gate.manifest(self.manifest, VERSION, COMMIT), self.manifest["components"])
        self.manifest["upstream"]["BananaLinux"]["commit"] = "54123092f4cb8195d01b82ad12c880d35de059d0"
        with self.assertRaisesRegex(ValueError, "not based on exact"):
            gate.manifest(self.manifest, VERSION, COMMIT)

    def test_other_board_rejected(self):
        self.meta["board"] = b"rgds\n"
        self.make()
        with self.assertRaisesRegex(ValueError,"target or version"):
            gate.package(self.out, VERSION)

    def test_bad_digest_rejected(self):
        self.make(mismatch=True)
        with self.assertRaisesRegex(ValueError,"hash mismatch"):
            gate.package(self.out, VERSION)

    def test_duplicate_traversal_and_user_data_rejected(self):
        for name in ("Image", "../Image", "data/saves/file"):
            with self.subTest(name=name):
                self.make(extras=((name,b"X"),))
                with self.assertRaisesRegex(ValueError, "unexpected"):
                    gate.package(self.out, VERSION)

    def test_actual_stock_is_intact_and_cannot_be_new_candidate(self):
        if not SIGNED_STOCK.is_file():
            self.skipTest("confirmed alpha.65 tar not present")
        with SIGNED_STOCK.open("rb") as f:
            self.assertEqual(gate.digest(f), gate.STOCK_OTA)
        actual = gate.package(SIGNED_STOCK, "0.1.0-alpha.65")
        self.assertEqual(actual["rootfs.squashfs"],"38d4297451dcbb514adceba1427cac2f605b397efdb14400ddd79efd6b111709")
        with self.assertRaisesRegex(ValueError, "outside exact release prefix"):
            gate.package(SIGNED_STOCK, VERSION)


if __name__ == "__main__":
    unittest.main(verbosity=2)
