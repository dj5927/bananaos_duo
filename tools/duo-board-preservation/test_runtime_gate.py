import hashlib
import os
from pathlib import Path
import subprocess
import shutil
from tempfile import TemporaryDirectory
import unittest

from verify_rootfs_runtime import audit

ROOT=Path(__file__).resolve().parent.parent
TOOLS=ROOT/"duolite-ota65-staged/tools/usr"
DEPS=ROOT/"easycast-arm64-debian-qa/tree/usr"
STAGED_UNSQUASH=ROOT/"duolite-rgds08-foundation-review/work/unsquashfs-stock"
STAGED_MKSQUASH=TOOLS/"bin/mksquashfs"
UNSQUASH=os.environ.get("DUO_QA_UNSQUASHFS") or shutil.which("unsquashfs") or (
    str(STAGED_UNSQUASH) if STAGED_UNSQUASH.exists() else None)
MKSQUASH=os.environ.get("DUO_QA_MKSQUASHFS") or shutil.which("mksquashfs") or (
    str(STAGED_MKSQUASH) if STAGED_MKSQUASH.exists() else None)

@unittest.skipUnless(UNSQUASH and MKSQUASH, "squashfs tools or DUO_QA_{UNSQUASHFS,MKSQUASHFS} required")
class RuntimeGate(unittest.TestCase):
    def build_fixture(self, dest, files):
        contents=dest/"files"
        for name,payload in files.items():
            p=contents/name;p.parent.mkdir(parents=True,exist_ok=True)
            p.write_text(payload)
        target=dest/"not-a-firmware-image.squashfs"
        env=dict(os.environ)
        if MKSQUASH==str(STAGED_MKSQUASH):
            env["LD_LIBRARY_PATH"]=":".join(str(t/"lib/x86_64-linux-gnu") for t in [TOOLS,DEPS])
        subprocess.run([str(MKSQUASH),str(contents),str(target),
                        "-noappend","-processors","1"],check=True,
                       capture_output=True,env=env,timeout=10)
        return target

    def test_clean_minimal_fixture(self):
        with TemporaryDirectory() as d:
            image=self.build_fixture(Path(d),{"usr/libexec/banana/firstboot":"test-only inert payload"})
            sha=hashlib.sha256(b"test-only inert payload").hexdigest()
            self.assertEqual(audit(UNSQUASH,image,{"usr/libexec/banana/firstboot":sha})["violations"],[])

    def test_donor_writers_rejected_in_actual_generated_squashfs(self):
        with TemporaryDirectory() as d:
            blocked=["emmc-install","emmc-reinstall.py","emmc-media","sd-format.py","media-layout","boot-guard","rgds-imu"]
            entries={f"usr/libexec/banana/{p}":"test-only inert payload" for p in blocked}
            rootfs=self.build_fixture(Path(d),entries)
            result=audit(UNSQUASH,rootfs)
            self.assertFalse(result["passed"])
            self.assertEqual(result["violations"],sorted(f"forbidden:{p}" for p in entries))

    def test_missing_and_modified_protected_boot_helpers_are_rejected(self):
        with TemporaryDirectory() as d:
            image=self.build_fixture(Path(d),{"usr/libexec/banana/firstboot":"wrong content"})
            expected={f"usr/libexec/banana/{p}":"0"*64 for p in ["firstboot","data-layout"]}
            self.assertEqual(audit(UNSQUASH,image,expected)["violations"],[
                "hash-drift:usr/libexec/banana/firstboot","missing:usr/libexec/banana/data-layout",
            ])

if __name__=="__main__":unittest.main(verbosity=2)
