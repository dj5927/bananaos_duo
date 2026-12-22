#!/usr/bin/env python3
"""N64 diagnostic tests: native launcher entrypoint and C/C++ probe."""
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess as sp
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
LAUNCHER = ROOT / "overlay/system/rootfs/usr/libexec/banana/run-retroarch-duolite"
CORE = "/usr/lib/libretro/mupen64plus_next_libretro.so"
ALT = "/usr/lib/libretro/parallel_n64_libretro.so"
PATCH = ROOT / "overlay/buildroot/patches/retroarch/0009-duolite-n64-scene-pacing-trial.patch"
KEYS = ("BANANA_N64_SCENE_TRACE", "MESA_SHADER_CACHE_SHOW_STATS", "MESA_SHADER_CACHE_DIR")


class Launcher(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        for name in ("run", "bin", "libexec", "share", "data"):
            (self.base / name).mkdir()
        source = LAUNCHER.read_text()
        for original, remap in (("/run/banana", "run"), ("/data", "data"),
                                ("/usr/libexec/banana", "libexec"),
                                ("/usr/share/banana", "share")):
            source = source.replace(original, str(self.base / remap))
        (self.base / "launch").write_text(source)
        (self.base / "libexec/retroarch-controls-duolite").write_text(
            "duolite_ra_controls() { :; }\n")
        stub = self.base / "bin/retroarch"
        stub.write_text("#!/usr/bin/env python3\n"
                        "import json,os,sys\n"
                        f"print(json.dumps([[os.environ.get(x) for x in {KEYS!r}],sys.argv[1:]]))\n"
                        "sys.exit(41)\n")
        stub.chmod(0o700)
        self.flag = self.base / "run/n64-scene-next"
        self.log = self.base / "run/n64-scene.log"
        self.cache = self.base / "data/home/.cache/banana-n64-pace-trial"

    def launch(self, mode=None, *, core=CORE, system="n64", menu=False, overrides=None):
        if mode is not None:
            self.flag.write_text(mode)
        env = {key: os.environ[key] for key in
               ("PATH", "HOME") if key in os.environ}
        env.update(PATH=f"{self.base / 'bin'}:{env['PATH']}",
                   BANANA_SYSTEM=system, **(overrides or {}))
        argv = ["--menu"] if menu else [core, "mock ROM path.z64"]
        child = sp.run(["sh", self.base / "launch", *argv], env=env,
                       capture_output=True, text=True, timeout=5)
        self.assertEqual(child.returncode, 41, child.stderr)
        settings, passed = json.loads(child.stdout)
        self.assertEqual(passed[:3], ["--verbose", "--log-file", str(self.base/"run/retroarch.log")])
        self.assertEqual(passed[3:], ["--menu"] if menu else ["-L", *argv])
        return settings

    def test_off_and_user_environment_unchanged_without_marker(self):
        self.assertEqual(self.launch(overrides={"BANANA_N64_SCENE_TRACE": "1",
                                               "MESA_SHADER_CACHE_DIR": "/my-custom-cache"}),
                         [None, None, "/my-custom-cache"])
        self.assertFalse(self.log.exists())

    def test_one_shot_stock_leaves_user_cache(self):
        self.assertEqual(self.launch("stock\n", overrides={"MESA_SHADER_CACHE_DIR": "/my-cache"}),
                         ["1", "true", "/my-cache"])
        self.assertFalse(self.flag.exists())
        self.assertEqual(self.log.stat().st_mode & 0o777, 0o600)
        self.assertEqual(self.launch(), [None, None, None])

    def test_cold_warm_reuses_only_isolated_dir(self):
        self.assertEqual(self.launch("coldwarm\n"), ["1", "true", str(self.cache)])
        proof = self.cache / "probe"
        proof.write_text("warm")
        self.assertEqual(self.launch("coldwarm\n"), ["1", "true", str(self.cache)])
        self.assertEqual(proof.read_text(), "warm")

    def test_unusable_trial_cache_fails_closed(self):
        self.cache.parent.mkdir(parents=True)
        self.cache.write_text("not a directory")
        self.assertEqual(self.launch("coldwarm\n", overrides={"MESA_SHADER_CACHE_DIR": "/my-cache"}),
                         [None, None, "/my-cache"])
        self.assertFalse(self.log.exists())

    def test_other_routes_and_bad_tokens(self):
        self.assertEqual(self.launch("stock\n", core=ALT), [None, None, None])
        self.assertEqual(self.launch(system="psx"), [None, None, None])
        self.assertEqual(self.launch(menu=True), [None, None, None])
        self.assertTrue(self.flag.exists())
        self.assertEqual(self.launch("junk\n"), [None, None, None])
        self.assertFalse(self.flag.exists())
        self.assertEqual(self.launch("stock"), [None, None, None])
        self.assertFalse(self.log.exists())

    def test_no_log_when_output_path_is_a_link(self):
        self.log.symlink_to(self.base/"untouched")
        self.assertEqual(self.launch("stock\n"), [None, None, None])
        self.assertFalse((self.base/"untouched").exists())
        self.assertTrue(self.log.is_symlink())


class Probe(unittest.TestCase):
    def run_probe(self, cc, args, runner=()):
        if not cc:
            self.skipTest("compiler not configured")
        with tempfile.TemporaryDirectory() as td:
            t = Path(td)
            output = t / "probe"
            log = t / "trace"
            patch = PATCH.read_text().split("--- a/", 1)[0]
            body = "\n".join(line[1:] for line in patch.splitlines()
                             if line.startswith("+") and not line.startswith("+++"))
            (t/"n64_pace.h").write_text(body.replace("/run/banana/n64-scene.log", str(log)))
            src = t / "test.c"
            src.write_text('#include "n64_pace.h"\n'
                           'int main(void) {\n'
                           '  n64_pace_end(n64_pace_start(), 9000000, "fast", 0);\n'
                           '  n64_pace_end(n64_pace_start(), 0, "first", -32);\n'
                           '  unsigned i; for (i=0; i<1000; i++)\n'
                           '    n64_pace_end(n64_pace_start(), 0, "event", i);\n'
                           '  return 0; }\n')
            sp.run([cc,"-Werror","-Wextra","-Wall",*args,src,"-o",output],check=True)
            log.write_text("")
            env = dict(os.environ)
            env.pop("BANANA_N64_SCENE_TRACE",None)
            sp.run([*runner,output],check=True,env=env)
            self.assertEqual(log.read_text(),"")
            env["BANANA_N64_SCENE_TRACE"]="1"
            sp.run([*runner,output],check=True,env=env)
            lines = log.read_text().splitlines()
            self.assertEqual(len(lines),384)
            self.assertRegex(lines[0],r"^\d+ first \d+ -32$")
            self.assertTrue(all(re.fullmatch(r"\d+ event \d+ \d+",s) for s in lines[1:]))
            log.unlink()
            log.symlink_to(t/"untouched")
            sp.run([*runner,output],check=True,env=env)
            self.assertFalse((t/"untouched").exists())

    def test_probe_host_c(self):
        self.run_probe(shutil.which("cc"), ["-std=gnu11"])

    def test_probe_host_cpp(self):
        self.run_probe(shutil.which("c++"), ["-std=gnu++11","-x","c++"])

    def test_probe_arm(self):
        cc = os.environ.get("DUOLITE_N64_A73_CC")
        runner = shlex.split(os.environ.get("DUOLITE_N64_A73_RUNNER",""))
        if not runner:
            self.skipTest("optional ARM runner not configured")
        self.run_probe(cc,["-std=gnu11","-mcpu=cortex-a73"],runner)


if __name__ == "__main__":
    unittest.main()
