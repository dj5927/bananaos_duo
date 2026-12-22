import hashlib
from pathlib import Path
import stat
import tempfile
import unittest
import warnings
import zipfile

import acceptance as a
import stage_artifact as s


class Transport(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.work = Path(temp.name)
        self.names = ["dist/" + a.PFX + suffix for suffix in
                      (".img.gz", ".update.tar", "-sources.tar.gz")]
        self.names += ["dist/release-manifest.json", "dist/SHA256SUMS-duolite.txt"]

    def run_transport(self, names=None, *, wrong_hash=False, wrong_size=False):
        source = self.work / "artifact.zip"
        dest = self.work / "stage"
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", UserWarning)
            with zipfile.ZipFile(source, "w") as z:
                for name in names or self.names:
                    z.writestr(name, b"fixture")
        raw = source.read_bytes()
        s.extract(source, dest, len(raw) + int(wrong_size),
                  "0" * 64 if wrong_hash else hashlib.sha256(raw).hexdigest())
        return dest

    def test_known_prefix_and_immutable_zip(self):
        self.assertEqual(sorted(p.name for p in self.run_transport().iterdir()),
                         sorted(Path(n).name for n in self.names))

    def test_wrong_digest_or_size(self):
        for flag in ("wrong_hash", "wrong_size"):
            with self.subTest(flag=flag), self.assertRaisesRegex(a.o.Rejected, "ZIP digest/size"):
                self.run_transport(**{flag: True})
            self.assertFalse((self.work / "stage").exists())

    def test_traversal(self):
        with self.assertRaisesRegex(a.o.Rejected, "unexpected ZIP entry"):
            self.run_transport(["../" + self.names[0]] + self.names[1:])

    def test_duplicate_leaf(self):
        with self.assertRaises(FileExistsError):
            self.run_transport(self.names + [Path(self.names[0]).name])

    def test_duplicate_member(self):
        with self.assertRaisesRegex(a.o.Rejected, "duplicate"):
            self.run_transport(self.names + [self.names[0]])

    def test_link(self):
        link = zipfile.ZipInfo(self.names[0])
        link.create_system = 3
        link.external_attr = (stat.S_IFLNK | 0o777) << 16
        with self.assertRaisesRegex(a.o.Rejected, "unexpected ZIP entry"):
            self.run_transport([link] + self.names[1:])
