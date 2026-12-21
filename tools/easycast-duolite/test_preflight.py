# SPDX-License-Identifier: MIT
from __future__ import annotations

from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import preflight as probe


class ProfileTest(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.write("etc/banana/board", b"duolite\n")
        self.write("proc/device-tree/compatible", b"retroidpocket,duolite\0qcom,sm6125\0")
        self.icd("/usr/lib/libvulkan_freedreno.so")
        elf = bytearray(20)
        elf[:6] = b"\x7fELF\x02\x01"
        elf[18:20] = b"\xb7\x00"
        for lib in probe.LIBS:
            self.write("usr/lib/" + lib, elf)
        self.card("card2")

    def write(self, relative, value):
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(value)

    def icd(self, path):
        self.write(probe.ICD, json.dumps({"ICD":{"library_arch":"64",
                                                "library_path":path}}).encode())

    def card(self, card, driver="msm_drm", top=True, bottom=True):
        link = self.root / "sys/class/drm" / card / "device/driver"
        link.parent.mkdir(parents=True)
        link.symlink_to("../../platform/drivers/" + driver, target_is_directory=True)
        for enabled, (conn, mode, _) in zip((top,bottom),probe.PANELS.values()):
            base = "sys/class/drm/" + card + "-" + conn
            self.write(base + "/status", b"connected\n" if enabled else b"disconnected\n")
            self.write(base + "/modes", mode.encode() + b"\n")

    def result(self):
        stream = io.StringIO()
        with redirect_stdout(stream):
            code = probe.main(["--fixture-root", str(self.root)])
        return code, json.loads(stream.getvalue())

    def test_uses_discovered_msm_card_not_rockchip_card_zero(self):
        self.card("card0", "rockchip")
        code, result = self.result()
        self.assertEqual(code, 0)
        self.assertEqual(result["drm_device"], "/dev/dri/card2")
        self.assertEqual(result["connectors"]["top"]["transform_cw"], 270)
        self.assertEqual(result["connectors"]["bottom"]["transform_cw"], 0)
        self.assertFalse(result["launch_ready"])

    def test_cannot_launch_on_rgds_or_other_qcom(self):
        self.write("etc/banana/board", b"rgdsplus\n")
        self.assertEqual(self.result()[1]["reason"], "not-banana-duolite")
        self.write("etc/banana/board", b"duolite\n")
        self.write("proc/device-tree/compatible", b"retroidpocket,duolite\0qcom,sm8250\0")
        self.assertEqual(self.result()[1]["reason"], "not-retroid-sm6125")

    def test_wrong_driver_manifest_rejected(self):
        self.icd("/data/bonus/libMaliVulkan.so.1")
        self.assertEqual(self.result()[1]["reason"], "unexpected-freedreno-icd")

    def test_missing_or_wrong_arch_lib_is_not_accepted(self):
        elf = bytearray(20)
        elf[:6] = b"\x7fELF\x02\x01"
        elf[18:20] = b"\x3e\x00"
        self.write("usr/lib/libSDL2-2.0.so.0", elf)
        self.assertEqual(self.result()[1]["reason"], "not-stock-arm64:libSDL2-2.0.so.0")

    def test_multiple_fitting_cards_are_ambiguous(self):
        self.card("card5")
        self.assertEqual(self.result()[1]["reason"], "no-unique-msm-dual-panel-card")

    def test_connectors_on_different_cards_are_not_dual_panel(self):
        self.write("sys/class/drm/card2-DP-1/status", b"disconnected\n")
        self.card("card4", top=False)
        self.assertEqual(self.result()[1]["reason"], "no-unique-msm-dual-panel-card")

    def test_wrong_native_mode_blocks(self):
        self.write("sys/class/drm/card2-DSI-1/modes", b"1920x1080\n")
        self.assertEqual(self.result()[1]["reason"], "no-unique-msm-dual-panel-card")

    def test_oversized_metadata_fails_closed(self):
        self.write(probe.ICD, b"x" * 8193)
        self.assertEqual(self.result()[1]["reason"], "oversized-system-property")

    def test_real_probe_cannot_use_fixture_or_pc(self):
        with self.assertRaisesRegex(probe.ProfileBlocked, "not-native-aarch64"):
            probe.verify(self.root, live=True)
        with patch("preflight.platform.machine", return_value="x86_64"):
            with self.assertRaisesRegex(probe.ProfileBlocked, "not-native-aarch64"):
                probe.verify(Path("/"), live=True)


if __name__ == "__main__":
    unittest.main()
