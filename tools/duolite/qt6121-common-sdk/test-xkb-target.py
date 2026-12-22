from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

PROGRAM = Path(__file__).resolve().with_name("check-xkb-target.py")
DATA_ROOT = "usr/share/X11/xkb"
FILES = ("rules/evdev", "keycodes/evdev", "symbols/us", "symbols/kr",
         "types/complete", "compat/complete")


class TargetTests(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory(prefix="qt-xkb-target.")
        self.addCleanup(t.cleanup)
        self.work = Path(t.name)
        self.target = self.work / "target"
        self.xkb = self.target / DATA_ROOT
        for item in FILES:
            f = self.xkb / item
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text("structure-only test")

    def check(self, root, ok, needle):
        p = subprocess.run([sys.executable, "-B", str(PROGRAM), str(root)], text=True,
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=3)
        self.assertEqual(p.returncode == 0, ok)
        self.assertIn(needle, p.stdout)

    def test_valid_tree(self):
        self.check(self.target, True, "DUOLITE_QT6121_TARGET_XKB_DATA_OK")

    def test_host_root_is_never_accepted(self):
        self.check("/", False, "not the host")

    def test_config_enabled_but_package_was_not_installed(self):
        self.check(self.work, False, "target-local")

    def test_missing_generated_evdev_rules(self):
        (self.xkb / "rules/evdev").unlink()
        self.check(self.target, False, "missing required XKB input: rules/evdev")

    def test_zero_sized_us_map(self):
        (self.xkb / "symbols/us").write_text("")
        self.check(self.target, False, "empty XKB input: symbols/us")

    def test_host_escape_via_symlink(self):
        outside = self.work / "complete"
        outside.write_text("outside")
        f = self.xkb / "types/complete"
        f.unlink()
        f.symlink_to(outside)
        self.check(self.target, False, "must be a file within the target")

    def test_target_database_may_not_redirect(self):
        old = self.work / "relocated-database"
        self.xkb.rename(old)
        self.xkb.symlink_to(old, target_is_directory=True)
        self.check(self.target, False, "target-local")


if __name__ == "__main__":
    unittest.main()
