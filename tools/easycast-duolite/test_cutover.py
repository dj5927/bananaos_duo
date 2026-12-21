#!/usr/bin/env python3
"""Synthetic release-layout cases; no user data and no emulator launch."""
import unittest
import audit_cutover as gate

LEGACY = """[dreamcast]
name = Dreamcast
ext = chd gdi cdi cue m3u
run = /usr/libexec/banana/run-retroarch flycast %ROM%
always = yes
perf = performance
[psp]
run = /usr/libexec/banana/run-retroarch ppsspp %ROM%
"""
CANDIDATE = LEGACY.replace(" ".join(gate.LEGACY_RUN), " ".join(gate.CANDIDATE_RUN))
RA = "\n".join(f'{k} = "{v}"' for k, v in gate.PATHS.items())
SHARED = {gate.RA, gate.RA_DUO, gate.RA_REAL}
LEGACY_FILES = SHARED | {gate.FLYCAST}
CANDIDATE_FILES = SHARED | {gate.EASY_BIN, gate.EASY_LAUNCHER}


class Cutover(unittest.TestCase):
    def test_stock_layout_keeps_working(self):
        gate.audit("legacy", LEGACY, RA, LEGACY_FILES)

    def test_exclusive_candidate_layout_only(self):
        gate.audit("candidate", CANDIDATE, RA, CANDIDATE_FILES)

    def test_legacy_cannot_preinstall_candidate(self):
        with self.assertRaisesRegex(gate.AuditError, "unexpectedly"):
            gate.audit("legacy", LEGACY, RA, LEGACY_FILES | {gate.EASY_BIN})

    def test_no_partial_switch_or_dead_menu(self):
        with self.assertRaisesRegex(gate.AuditError, "launcher does not match"):
            gate.audit("candidate", LEGACY, RA, LEGACY_FILES)
        with self.assertRaisesRegex(gate.AuditError, "binary or launcher missing"):
            gate.audit("candidate", CANDIDATE, RA, CANDIDATE_FILES - {gate.EASY_BIN})
        with self.assertRaisesRegex(gate.AuditError, "component disappeared"):
            gate.audit("candidate", CANDIDATE, RA, CANDIDATE_FILES - {gate.RA_REAL})

    def test_no_legacy_fallback_or_secondary_front(self):
        for bad in (gate.FLYCAST, "usr/lib/other/flycast_libretro.so"):
            with self.subTest(bad=bad), self.assertRaisesRegex(gate.AuditError, "still packaged"):
                gate.audit("candidate", CANDIDATE, RA, CANDIDATE_FILES | {bad})
        for addition in (("Arcade", "flycast"), ("Alias", "flycast_libretro.so")):
            with self.subTest(addition=addition), self.assertRaisesRegex(gate.AuditError, "dangling"):
                cfg = CANDIDATE + f"\n[{addition[0]}]\nrun = /script {addition[1]} %ROM%\n"
                gate.audit("candidate", cfg, RA, CANDIDATE_FILES)
        with self.assertRaisesRegex(gate.AuditError, "second platform"):
            gate.audit("candidate", CANDIDATE + "\n[Alias]\nrun = " + " ".join(gate.CANDIDATE_RUN),
                       RA, CANDIDATE_FILES)

    def test_preserves_user_layout_and_existing_extensions(self):
        with self.assertRaisesRegex(gate.AuditError, "/?savefile_directory"):
            gate.audit("candidate", CANDIDATE, RA.replace("/data/saves", "/data/new"), CANDIDATE_FILES)
        with self.assertRaisesRegex(gate.AuditError, "format list"):
            gate.audit("candidate", CANDIDATE.replace(" cue", ""), RA, CANDIDATE_FILES)
        with self.assertRaisesRegex(gate.AuditError, "ROM folder"):
            gate.audit("candidate", CANDIDATE.replace("name = Dreamcast", "name = Dreamcast\nfolder = easycast"),
                       RA, CANDIDATE_FILES)

    def test_binary_header_is_not_just_magic(self):
        arm = bytearray(64)
        arm[:7] = b"\x7fELF\x02\x01\x01"
        arm[18:20] = (183).to_bytes(2, "little")
        self.assertTrue(gate.aarch64_elf(arm))
        arm[18] = 62
        self.assertFalse(gate.aarch64_elf(arm))
        self.assertFalse(gate.aarch64_elf(arm[:19]))

    def test_listing_has_no_host_paths(self):
        self.assertEqual(gate.paths_from_listing("squashfs-root/a\nsquashfs-root/b c\nother/z\n"),
                         {"a", "b c"})


if __name__ == "__main__":
    unittest.main()
