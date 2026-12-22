#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Verify exact built SDK/target components; not a runtime or hardware test."""
import argparse
from pathlib import Path
import re
import subprocess

VERSION = "6.12.1"
TOK = r"(?<![\d.])6\.12\.1(?![\d.])"
LIBEXEC = ("libexec", "bin", "lib/qt6/libexec")


def path_in(root, paths):
    # Validate canonical paths for confinement/identity, but run the validated
    # path as spelled: Buildroot dispatches its compiler on argv[0].
    candidates = {}
    for name in paths:
        p = root / name
        if p.is_file():
            candidates.setdefault(p.resolve(), p)
    if len(candidates) != 1:
        raise ValueError(f"missing or ambiguous: {', '.join(paths)}")
    real, logical = next(iter(candidates.items()))
    if not real.is_relative_to(root.resolve()):
        raise ValueError(f"SDK object escaped dedicated root: {logical.name}")
    return logical


def run(p, *args):
    return subprocess.check_output([p, *args], text=True, stderr=subprocess.STDOUT, timeout=15)


def elf(path, machine):
    with path.open("rb") as f:
        h = f.read(20)
    if len(h) != 20 or h[:6] != b"\x7fELF\x02\x01" or int.from_bytes(h[18:20], "little") != machine:
        raise ValueError(f"invalid/wrong architecture ELF for {path.name}")


def cmake_module(prefix, name):
    module = f"Qt6{name}"
    base = f"lib/cmake/{module}/{module}"
    p = path_in(prefix, [base + "ConfigVersion.cmake"])
    if p.is_symlink() or p.resolve() != prefix.resolve() / (base + "ConfigVersion.cmake"):
        raise ValueError(f"ambiguous Qt package version path: {p.name}")

    # Qt 6.12 normally emits its official wrapper around the version literal.
    stmt = re.compile(r'(?m)^[ \t]*set[ \t]*\([ \t]*PACKAGE_VERSION\b[^\r\n]*\)[ \t]*$')
    write = re.compile(r'(?im)^[ \t]*set[ \t]*\([ \t]*PACKAGE_VERSION\b')
    exact = re.compile(r'^set[ \t]*\([ \t]*PACKAGE_VERSION[ \t]+"'
                       + re.escape(VERSION) + r'"[ \t]*\)$')
    word = r'__qt_version_base_impl_file'
    wrapper = p.read_text()
    inc = re.findall(r'(?m)^[ \t]*include\(\$\{__qt_version_base_impl_file\}\)[ \t]*$',wrapper)
    impl_name = module + "ConfigVersionImpl.cmake"
    sibling = p.with_name(impl_name)
    def verified_version(body):
        values = [s.strip() for s in stmt.findall(body)]
        # CMake's genuine generated Impl adds one architecture-mismatch
        # decoration; this is not a second authoritative version literal.
        bit_mismatch = 'set(PACKAGE_VERSION "$' + '{PACKAGE_VERSION} ($' + '{installedBits}bit)")'
        if len(values) != len(write.findall(body)):
            return False
        return (len(values) in (1, 2) and exact.fullmatch(values[0]) is not None
                and (len(values) == 1 or values[1] == bit_mismatch))
    if write.search(wrapper):
        if not sibling.exists() and not sibling.is_symlink() and not inc and verified_version(wrapper):
            return
    else:
        assignments = re.findall(r'(?m)^[ \t]*set[ \t]*\([ \t]*' + word
                                 + r'[ \t\r\n]+"([^"\r\n]+)"[ \t]*\)[ \t]*$',wrapper)
        expected = "$" + "{CMAKE_CURRENT_LIST_DIR}/" + impl_name
        if assignments == [expected] and len(inc) == 1 and len(re.findall(
                r'(?im)^[ \t]*set[ \t]*\([ \t]*' + word + r'\b',wrapper)) == 1:
            b = path_in(prefix,[base + "ConfigVersionImpl.cmake"])
            if not b.is_symlink() and b.resolve() == p.resolve().parent / impl_name and verified_version(b.read_text()):
                return
    raise ValueError(f"CMake Qt {name or 'root'} version mismatch or ambiguous wrapper: {p.name}")


def locate_toolchain(out):
    host = (out / "host").resolve(strict=True)
    if not host.is_relative_to(out):
        raise ValueError("host escaped dedicated output")
    cc = path_in(host, ["bin/aarch64-linux-g++", "bin/aarch64-buildroot-linux-gnu-g++"])
    triple = run(cc, "-dumpmachine").strip()
    if triple != "aarch64-buildroot-linux-gnu" or run(cc, "-dumpfullversion").strip() != "14.3.0":
        raise ValueError("wrong toolchain; Duo AArch64 Bootlin 14.3.0 required")
    configured_sysroot = Path(run(cc, "-print-sysroot").strip())
    if not configured_sysroot.is_absolute():
        raise ValueError("compiler did not report an absolute sysroot")
    stage = configured_sysroot.resolve(strict=True)
    if stage != host / triple / "sysroot":
        raise ValueError("compiler sysroot disagrees with dedicated target staging")
    # The out/staging convenience symlink is created by staging-finalize,
    # which is intentionally not run for package-only Buildroot.
    alias = out / "staging"
    if alias.is_symlink() or alias.exists():
        if alias.resolve(strict=True) != stage:
            raise ValueError("staging link disagrees with compiler sysroot")
    path_in(host, ["share/buildroot/toolchainfile.cmake"])
    return host, stage


def build_tools(out, report, ready=False):
    rows = {}
    keys = {"BR2_CMAKE", "BR2_CMAKE_HOST_DEPENDENCY", "TARGET_CXX", "HOST_DIR", "STAGING_DIR"}
    for line in report.read_text().splitlines():
        key, sep, value = line.partition("=")
        if not sep or key not in keys or key in rows:
            raise ValueError(f"unexpected or duplicate Buildroot tool contract row: {key}")
        rows[key] = value
    if not keys - {"BR2_CMAKE_HOST_DEPENDENCY"} <= rows.keys():
        raise ValueError("missing Buildroot tool contract variable")
    host = out / "host"
    stage = host / "aarch64-buildroot-linux-gnu" / "sysroot"
    cc = host / "bin/aarch64-linux-g++"
    if (rows["HOST_DIR"], rows["STAGING_DIR"], rows["TARGET_CXX"]) != tuple(map(str, (host, stage, cc))):
        raise ValueError("unexpected Buildroot host/staging/compiler layout")
    cmake = Path(rows["BR2_CMAKE"])
    dep = rows.get("BR2_CMAKE_HOST_DEPENDENCY", "")
    if not cmake.is_absolute() or any(x.isspace() for x in str(cmake)):
        raise ValueError("Buildroot selected nonabsolute CMake path")
    if dep == "host-cmake":
        if cmake != host / "bin/cmake":
            raise ValueError("Buildroot host-cmake dependency disagrees with its path")
        if not ready:
            return cmake, dep
        if not cmake.resolve(strict=True).is_relative_to(host):
            raise ValueError("materialized CMake escaped SDK")
    elif dep == "":
        if cmake.name not in ("cmake", "cmake3") or not any(
                cmake.resolve(strict=True).is_relative_to(Path(prefix))
                for prefix in ("/usr", "/opt", "/home/linuxbrew/.linuxbrew")):
            raise ValueError("Buildroot runner CMake is outside approved system tool paths")
    else:
        raise ValueError("unexpected Buildroot CMake dependency")
    version = re.search(r"cmake version (\d+)\.(\d+)\.(\d+)", run(cmake, "--version"))
    if not version or tuple(map(int, version.groups())) < (3, 25, 0):
        raise ValueError("Qt 6.12 requires versioned CMake >=3.25")
    if ready and locate_toolchain(out) != (host, stage):
        raise ValueError("live compiler sysroot does not match Buildroot tool plan")
    return cmake, dep


def sdk_ok(out, logdir, report):
    host, stage = locate_toolchain(out)
    build_tools(out, report, ready=True)
    target = (out / "target").resolve(strict=True)
    if not target.is_relative_to(out):
        raise ValueError("target escaped dedicated output")
    print(f"target_sysroot={stage}", flush=True)
    for name in ("", "CoreTools", "GuiTools", "WaylandScannerTools",
                 "LinguistTools", "ShaderToolsTools"):
        cmake_module(host, name)
    for name in ("", "Core", "Gui", "GuiPrivate", "Widgets", "WaylandClient", "DBus",
                 "Concurrent", "Multimedia", "ShaderTools"):
        cmake_module(stage / "usr", name)
    for name in ("moc", "rcc", "uic", "lrelease", "qsb", "qtwaylandscanner"):
        p = path_in(host, [f"{d}/{name}" for d in LIBEXEC])
        elf(p, 62)
        if name == "qtwaylandscanner":
            # This Qt tool has no --version option: require real generated source and
            # tie its installed location to the matched SDK, rather than a system tool.
            xml = logdir / "qa-protocol.xml"
            xml.write_text('<?xml version="1.0" encoding="utf-8"?>\n'
                           '<protocol name="duo_qa"><interface name="duo_qa_v1" version="1">'
                           '<request name="ping"/></interface></protocol>\n')
            result = run(p, "client-header", xml)
            if not re.search(r"\bclass\s+(?:[A-Z0-9_]+\s+)?duo_qa_v1\b", result) or not re.search(r"\bvoid\s+ping\s*\(", result):
                raise ValueError("Qt Wayland scanner did not emit expected client methods")
        elif not re.search(TOK, run(p, "--version" if name == "qsb" else "-version")):
            raise ValueError(f"wrong host tool version: {name}")
        print(f"host_tool={name} path={p.relative_to(host)}", flush=True)
    for prefix in (stage, target):
        p = path_in(prefix, [f"{d}/{n}" for d in ("usr/lib/qt6/plugins/platforms", "usr/plugins/platforms")
                             for n in ("libqwayland-generic.so", "libqwayland.so")])
        elf(p, 183)
        print(f"target_qpa={p.relative_to(prefix)}", flush=True)
        for name in ("Core", "Gui", "Widgets", "WaylandClient", "DBus", "Concurrent", "Multimedia", "ShaderTools"):
            elf(path_in(prefix, [f"usr/lib/libQt6{name}.so.6"]), 183)
    print("DUOLITE_QT6121_SDK_AND_ELF_OK (before client execution)", flush=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("out", type=Path)
    p.add_argument("logs", type=Path)
    p.add_argument("--print-sysroot", action="store_true")
    modes = p.add_mutually_exclusive_group()
    modes.add_argument("--plan", action="store_true")
    modes.add_argument("--ready-cmake", action="store_true")
    p.add_argument("--tool-plan", type=Path)
    a = p.parse_args()
    try:
        out = a.out.resolve(strict=True)
        if a.print_sysroot:
            print(locate_toolchain(out)[1])
        else:
            if a.tool_plan is None:
                raise ValueError("--tool-plan is required")
            if a.plan:
                print(build_tools(out, a.tool_plan)[1] or "runner-cmake")
            elif a.ready_cmake:
                print(build_tools(out, a.tool_plan, ready=True)[0])
            else:
                sdk_ok(out, a.logs.resolve(strict=True), a.tool_plan)
    except (OSError, ValueError, subprocess.SubprocessError) as e:
        p.exit(1, f"Qt 6.12.1 SDK gate: {e}\n")


if __name__ == "__main__":
    main()
