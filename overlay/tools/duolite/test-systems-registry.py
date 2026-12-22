#!/usr/bin/env python3
"""Native and missing-runtime registry regressions without an actual card."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

HERE = Path(__file__).resolve().parent
TREE = HERE.parents[1]
SPEC = spec_from_file_location("duolite_systems", HERE / "merge-systems.py")
MOD = module_from_spec(SPEC)
SPEC.loader.exec_module(MOD)
COMMON = TREE / "system/rootfs/etc/banana/systems.conf"
BOARD = TREE / "buildroot/board/duolite/systems-extra.conf"


class Systems(unittest.TestCase):
    def test_exact_sources(self):
        rendered = MOD.registry(COMMON, BOARD)
        with TemporaryDirectory() as tmp:
            r = Path(tmp) / "systems"
            r.write_text(rendered)
            _, sections = MOD.parse(r)
        self.assertEqual(len(sections), len(set(sections)))
        self.assertEqual(set(sections) & MOD.HOLD, set())
        for key, core in (("psp", "ppsspp"), ("dreamcast", "flycast"), ("3ds", "citra")):
            self.assertIn(f"run = /usr/libexec/banana/run-retroarch {core} %ROM%", sections[key])
        self.assertIn("always = yes", sections["fbneo"])
        self.assertIn("run = /usr/libexec/banana/run-retroarch fbneo %ROM%", sections["fbneo"])
        for key in ("peeldisplay", "retroarch", "ports", "storeapps", "nds", "dos", "pc98", "pcengine", "pcenginecd", "wonderswan", "msx", "ngp"):
            self.assertIn(key, sections)

    def test_unexpected_duplicate_refused(self):
        with TemporaryDirectory() as tmp:
            bogus = Path(tmp) / "board"
            bogus.write_text(BOARD.read_text() + "\n[nds]\nrun = whatever\n")
            with self.assertRaisesRegex(ValueError, "unexpected board override: nds"):
                MOD.registry(COMMON, bogus)

    def test_runtime_is_verified_not_guessed(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            common = root / "common"
            board = root / "board"
            board.write_text("")
            common.write_text("[test]\nrun = /usr/libexec/banana/run-retroarch fake08 %ROM%")
            runner = root / "usr/libexec/banana/run-retroarch"
            runner.parent.mkdir(parents=True)
            with self.assertRaisesRegex(ValueError, "missing packaged launcher"):
                MOD.registry(common, board, root)
            runner.touch()
            with self.assertRaisesRegex(ValueError, "missing packaged RetroArch core fake08"):
                MOD.registry(common, board, root)
            core = root / "usr/lib/libretro/fake08_libretro.so"
            core.parent.mkdir(parents=True)
            core.touch()
            self.assertIn("run = /usr/libexec/banana/run-retroarch fake08 %ROM%", MOD.registry(common, board, root))


if __name__ == "__main__":
    unittest.main()
