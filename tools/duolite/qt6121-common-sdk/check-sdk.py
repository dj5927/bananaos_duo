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
    p = path_in(prefix, [f"lib/cmake/Qt6{name}/Qt6{name}ConfigVersion.cmake"])
    if not re.search(r'set\(PACKAGE_VERSION "6\.12\.1"\)', p.read_text()):
        raise ValueError(f"CMake Qt {name or 'root'} version mismatch: {p.name}")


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


def sdk_ok(out, logdir):
    host, stage = locate_toolchain(out)
    target = (out / "target").resolve(strict=True)
    if not target.is_relative_to(out):
        raise ValueError("target escaped dedicated output")
    print(f"target_sysroot={stage}", flush=True)
    cmake = path_in(host, ["bin/cmake"])
    m = re.search(r"cmake version (\d+)\.(\d+)\.(\d+)", run(cmake, "--version"))
    if not m or tuple(map(int, m.groups())) < (3, 25, 0):
        raise ValueError("Qt 6.12 needs CMake >=3.25")
    cmake_module(host, "")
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
    a = p.parse_args()
    try:
        out = a.out.resolve(strict=True)
        if a.print_sysroot:
            print(locate_toolchain(out)[1])
        else:
            sdk_ok(out, a.logs.resolve(strict=True))
    except (OSError, ValueError, subprocess.SubprocessError) as e:
        p.exit(1, f"Qt 6.12.1 SDK gate: {e}\n")


if __name__ == "__main__":
    main()
