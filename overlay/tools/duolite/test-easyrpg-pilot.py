#!/usr/bin/env python3
"""Duo EasyRPG staging/real shell guards; no device DRM required."""
from importlib.util import module_from_spec, spec_from_file_location
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
TREE = HERE.parents[1]


def load(name, file):
    spec = spec_from_file_location(name, HERE / file)
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


stage = load("stage_easyrpg", "stage-easyrpg.py")
registry = load("merge_systems", "merge-systems.py")


class Pilot(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.config = self.root / "buildroot.config"
        self.board = self.put("etc/banana/board", b"duolite\n")
        self.config.write_text(stage.OPTION + "\n")
        self.engine = stage.RUNTIME + "/easyrpg/easyrpg-player"
        self.sdl = stage.RUNTIME + "/common/lib/libSDL2-2.0.so.0"
        self.marker = self.root / stage.PILOT

    def put(self, path, contents, mode=0o644):
        dest = self.root / path
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(contents)
        dest.chmod(mode)
        return dest

    def asset_pair(self):
        # Architecture fixture only. Game execution uses real ELF outside this unit fixture.
        abi = b"\x7fELF\x02\x01" + b"\x00" * 10 + b"\x03\x00\xb7\x00"
        self.put(self.engine, abi + b"easyrpg-compact-control-v1\0BANANA_SA_DUO_MENU\0", 0o755)
        self.put(self.sdl, abi)
        self.put(stage.WRAPPER, b"#!/bin/sh\nexit 1\n", 0o755)
        for name in ("PLAYER-COPYING", "LIBLCF-COPYING", "SDL2-LICENSE.txt"):
            self.put(stage.LICENSES + "/" + name, b"license fixture\n")

    def render(self):
        self.put("usr/libexec/banana/run-rpg", b"runner fixture")
        common = self.put("common.conf", b"[easyrpg]\nname = EasyRPG\n"
                          b"run = /usr/libexec/banana/run-rpg easyrpg %ROM%\n"
                          b"[mkxp]\nrun = /usr/libexec/banana/run-rpg mkxp %ROM%\n")
        overrides = self.put("override.conf", b"")
        return registry.registry(common, overrides, self.root)

    def test_opt_in_is_reversible_and_does_not_touch_shared_sdl_or_user_data(self):
        self.asset_pair()
        global_sdl = self.put("usr/lib/libSDL2-2.0.so.0", b"global SDL untouched")
        saved = self.put("data/banana/settings.conf", b"retained user settings")
        self.assertNotIn("[easyrpg]", self.render())
        self.assertTrue(stage.stage(self.root, self.config))
        self.assertIn("run = /usr/libexec/banana/run-rpg-duolite easyrpg %ROM%", self.render())
        self.assertNotIn("[mkxp]", self.render())
        self.assertEqual((self.root / stage.CONTROL).read_bytes(), b"easyrpg-compact-control-v1\n")
        self.assertFalse(stage.stage(self.root))
        self.assertNotIn("[easyrpg]", self.render())
        self.assertFalse(self.marker.exists())
        self.assertFalse((self.root / stage.CONTROL).exists())
        self.assertFalse((self.root / self.engine).exists())
        self.assertEqual(global_sdl.read_bytes(), b"global SDL untouched")
        self.assertEqual(saved.read_bytes(), b"retained user settings")
        defconfig = TREE / "buildroot/configs/banana_duolite_defconfig"
        self.assertNotIn(stage.OPTION, defconfig.read_text().splitlines())

    def test_reject_wrong_architecture_vendor_board_and_missing_notices(self):
        self.asset_pair()
        self.board.write_text("rgds\n")
        with self.assertRaisesRegex(ValueError, "requires a Duo Lite"):
            stage.stage(self.root, self.config)
        self.board.write_text("duolite\n")
        (self.root / self.engine).write_bytes(b"not an ELF")
        with self.assertRaisesRegex(ValueError, "requires the fresh ARM64"):
            stage.stage(self.root, self.config)
        self.asset_pair()
        (self.root / stage.LICENSES / "SDL2-LICENSE.txt").unlink()
        with self.assertRaises(FileNotFoundError):
            stage.stage(self.root, self.config)
        self.assertFalse(self.marker.exists())

    def test_reject_old_elf_and_remove_stale_control_receipt(self):
        self.asset_pair()
        stage.stage(self.root, self.config)
        original = (self.root / self.engine).read_bytes()
        self.assertIn(b"BANANA_SA_DUO_MENU\0", original)
        self.put(self.engine, original.replace(b"BANANA_SA_DUO_MENU\0", b"old-protocol\0"), 0o755)
        with self.assertRaisesRegex(ValueError, "without compact control capability"):
            stage.stage(self.root, self.config)
        self.assertFalse(self.marker.exists())
        self.assertFalse((self.root / stage.CONTROL).exists())

    def test_actual_settings_policy_requires_packaged_engine_and_marker(self):
        code = self.put("settings-fixture.cpp", b'#include "duolite_easyrpg_policy.h"\n'
                        b'int main(int argc, char** argv) {\n'
                        b'  return argc == 2 && duoEasyRpg::available(argv[1]) ? 0 : 1;\n}\n')
        out = self.root / "settings-fixture"
        subprocess.run(["c++", "-std=c++17", "-Wall", "-Wextra", "-Werror", "-I",
                        str(TREE / "ui/src"), str(code), "-o", str(out)], check=True)
        args = [str(out), str(self.root)]
        self.asset_pair()
        self.assertEqual(subprocess.run(args).returncode, 1)
        stage.stage(self.root, self.config)
        subprocess.run(args, check=True)
        (self.root / self.engine).chmod(0o644)
        self.assertEqual(subprocess.run(args).returncode, 1)
        ui = (TREE / "ui/src/settings.cpp").read_text()
        self.assertIn('if (id == "easyrpg" && board_() == "duolite" && !duoEasyRpg::available("/")) continue;', ui)
        self.assertIn('if (id == "mkxp" && board_() == "duolite") continue;', ui)
        self.assertIn('This RPG system runs as a standalone engine, not a RetroArch core.', ui)

    def test_actual_wrapper_rejects_unleased_launch_and_uses_private_settings(self):
        self.asset_pair()
        source = (TREE / "system/rootfs" / stage.WRAPPER).read_text()
        # Relocate only absolute filesystem paths so the exact production checks
        # execute against a scratch image; no launch/lease/control code is mocked.
        for path in ("/" + stage.RUNTIME, "/" + stage.PILOT, "/etc/banana/board", "/usr/libexec/banana/run-rpg"):
            source = source.replace(path, str(self.root) + path)
        wrapper = self.put("run-rpg-duolite", source.encode(), 0o755)
        delegated = self.put("usr/libexec/banana/run-rpg",
                             b'#!/bin/sh\nprintf "%s\\n" "$BANANA_RPG_RUNTIME" "$SDL_VIDEODRIVER" '
                             b'"$BANANA_TOP" "$BANANA_SA_LAUNCHER" "$1" "$2"\n', 0o755)
        args = [str(wrapper), "easyrpg", "/deck/My RPG/RPG_RT.ldb"]
        env = {"PATH": os.environ["PATH"], "SDL_VIDEODRIVER": "dummy"}
        self.assertEqual(subprocess.run(args, env=env, capture_output=True).returncode, 3)
        stage.stage(self.root, self.config)
        self.assertEqual(subprocess.run(args, env=env, capture_output=True).returncode, 4)
        channel = self.root / "parent-control"
        os.mkfifo(channel)
        with self.board.open() as inherited:
            fd = inherited.fileno()
            env.update(BANANA_DRM_LEASE_FD=str(fd), BANANA_RA_CMD=str(delegated))
            bad = subprocess.run(args, env=env, pass_fds=(fd,), capture_output=True)
            self.assertEqual(bad.returncode, 4)
            env["BANANA_RA_CMD"] = str(channel)
            ok = subprocess.run(args, env=env, pass_fds=(fd,), check=True, text=True,
                                capture_output=True)
        self.assertEqual(ok.stdout.splitlines(), [str(self.root / stage.RUNTIME), "kmsdrm",
                         "DSI-1", str(self.root / stage.WRAPPER), "easyrpg", args[-1]])


if __name__ == "__main__":
    unittest.main()
