#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Check QA path semantics without moving or relinking a compiler."""
import importlib.util
from pathlib import Path
import tempfile
import unittest


spec = importlib.util.spec_from_file_location(
    "check_sdk", Path(__file__).with_name("check-sdk.py"))
sdk = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sdk)


class PackageOnlyLayout(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.out = Path(self.tmp.name).resolve() / "out"
        self.host = self.out / "host"
        self.bin = self.host / "bin"
        self.bin.mkdir(parents=True)
        self.stage = self.host / "aarch64-buildroot-linux-gnu" / "sysroot"
        self.stage.mkdir(parents=True)
        conf = self.host / "share/buildroot/toolchainfile.cmake"
        conf.parent.mkdir(parents=True)
        conf.touch()
        self.wrapper = self.bin / "toolchain-wrapper"
        self.wrapper.write_text('''#!/bin/sh
[ "${0##*/}" = 'aarch64-linux-g++' ] || exit 31
case "$1" in
  -dumpmachine) printf '%s\n' aarch64-buildroot-linux-gnu ;;
  -dumpfullversion) printf '%s\n' 14.3.0 ;;
  -print-sysroot) printf '%s\n' "${0%/bin/*}/aarch64-buildroot-linux-gnu/sysroot" ;;
esac
''')
        self.wrapper.chmod(0o755)
        for alias in ("aarch64-linux-g++", "aarch64-buildroot-linux-gnu-g++"):
            (self.bin / alias).symlink_to(self.wrapper.name)

    def write_plan(self, cmake, dep=None, stage=None):
        plan = self.out / "plan.txt"
        plan.write_text(
            f"BR2_CMAKE={cmake}\n"
            f"HOST_DIR={self.host}\n"
            f"STAGING_DIR={stage or self.stage}\n"
            f"TARGET_CXX={self.bin / 'aarch64-linux-g++'}\n"
            + (f"BR2_CMAKE_HOST_DEPENDENCY={dep}\n" if dep is not None else ""))
        return plan

    def test_bootstrap_host_cmake_only_if_buildroot_selected_it(self):
        cmake = self.bin / "cmake"
        plan = self.write_plan(cmake, dep="host-cmake")
        self.assertEqual(sdk.build_tools(self.out, plan), (cmake, "host-cmake"))
        cmake.write_text('#!/bin/sh\necho "cmake version 4.2.3"\n')
        cmake.chmod(0o755)
        self.assertEqual(sdk.build_tools(self.out, plan, ready=True), (cmake, "host-cmake"))

    def test_bad_toolchain_mapping_denied_before_packages(self):
        plan = self.write_plan(self.bin / "cmake", dep="host-cmake", stage=self.host)
        with self.assertRaisesRegex(ValueError, "unexpected Buildroot host"):
            sdk.build_tools(self.out, plan)

    def test_external_buildroot_cmake_must_be_absolute(self):
        plan = self.write_plan("cmake")
        with self.assertRaisesRegex(ValueError, "nonabsolute CMake"):
            sdk.build_tools(self.out, plan)

    def test_runner_tool_dep_can_be_absent_in_printvars(self):
        from unittest.mock import patch
        cmake = Path("/usr/local/bin/cmake")
        original_resolve = Path.resolve
        def resolve_path(obj, *args, **kwargs):
            return cmake if obj == cmake else original_resolve(obj, *args, **kwargs)
        plan = self.write_plan(cmake)
        with patch.object(Path, "resolve", resolve_path), patch.object(
                sdk, "run", side_effect=lambda exe, *args:
                    "cmake version 3.31.6" if exe == cmake else
                    __import__("subprocess").check_output([exe, *args], text=True)):
            self.assertEqual(sdk.build_tools(self.out, plan, ready=True), (cmake, ""))

    def test_package_layout_preserves_gcc_argv_zero(self):
        self.assertFalse((self.out / "staging").exists())
        self.assertEqual(sdk.locate_toolchain(self.out), (self.host, self.stage))

    def test_finalized_layout_also_works(self):
        (self.out / "staging").symlink_to(self.stage)
        self.assertEqual(sdk.locate_toolchain(self.out), (self.host, self.stage))

    def test_reject_wrong_staging_alias(self):
        (self.out / "staging").symlink_to(self.host)
        with self.assertRaisesRegex(ValueError, "staging link disagrees"):
            sdk.locate_toolchain(self.out)

    def test_reject_wrapper_link_outside_sdk(self):
        escaped = self.out / "wrong-wrapper"
        self.wrapper.rename(escaped)
        self.wrapper.symlink_to(escaped)
        with self.assertRaisesRegex(ValueError, "escaped dedicated root"):
            sdk.locate_toolchain(self.out)

    def test_reject_distinct_compiler_candidates(self):
        second = self.bin / "aarch64-buildroot-linux-gnu-g++"
        second.unlink()
        second.touch()
        with self.assertRaisesRegex(ValueError, "ambiguous"):
            sdk.locate_toolchain(self.out)

    def test_reject_unexpected_compiler_sysroot(self):
        self.wrapper.write_text(self.wrapper.read_text().replace(
            '/aarch64-buildroot-linux-gnu/sysroot"', '"'))
        with self.assertRaisesRegex(ValueError, "compiler sysroot disagrees"):
            sdk.locate_toolchain(self.out)


if __name__ == "__main__":
    unittest.main()
