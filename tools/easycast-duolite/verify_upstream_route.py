#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Verify the patched EasyCast 0.3.3 init prefix against controlled stubs.

This compiles/exercises the real patched early source statements, not a full
upstream emulator or a real renderer. No DRM node or Vulkan loader is used.
"""
from __future__ import annotations

import argparse
import hashlib
import os
from pathlib import Path
import subprocess
import tarfile
import tempfile

HERE = Path(__file__).resolve().parent
ARCHIVE_SHA = "290194a5c07080b0c96b101b475ab784a2c816af8a51381142ad9b54fb2e24ee"
SOURCE_SHA = "b64f4db126aac9ab07144034d58e177ca6e7f87d4d8d165ee2b6a06512943af4"
SOURCE = "source/core/rend/vulkan/vulkan_context.cpp"
PATCH = HERE / "0001-v0.3.3-vulkan-context-duolite-route.patch"

PROLOG = r'''
#include "easycast_native_duo_route.h"
#include <cassert>
#include <cstdio>
#include <cstring>
#include <memory>
#include <vector>
#define USE_SDL 1
#define EASYCAST_DIRECT_DRM 1
#define SDL_WINDOW_VULKAN 16
#define RENDERER 0

static unsigned surface_calls, legacy_calls, errors;
static bool sdl_ok;
static const char *legacy_flag, *native_flag, *legacy_screen;
static const char *selected_screen;

namespace vk { const char *KHRSurfaceExtensionName = "VK_KHR_surface"; }
namespace config { static int EasycastScreen; }
namespace easycast_native {
    static Board tested_board;
    static Board fixture_board() { return tested_board; }
}

struct VulkanContext { bool init(); };
struct EasycastDrmPresenter {
    explicit EasycastDrmPresenter(const char *s) {
        assert(surface_calls == 1);
        selected_screen = s;
        ++legacy_calls;
    }
};
static std::unique_ptr<EasycastDrmPresenter> easycastDrm;
static const char *mock_env(const char *name) {
    if (!std::strcmp(name,"EASYCAST_DRM_PRESENT")) return legacy_flag;
    if (!std::strcmp(name,"EASYCAST_DUOLITE_NATIVE")) return native_flag;
    if (!std::strcmp(name,"EASYCAST_SCREEN")) return legacy_screen;
    assert(false); return nullptr;
}
static bool sdl_recreate_window(int flags) {
    assert(flags == SDL_WINDOW_VULKAN);
    ++surface_calls;
    return sdl_ok;
}
static void mock_error(int, const char *format, const char *reason = nullptr) {
    assert(format && (!std::strstr(format, "%s") || (reason && reason[0])));
    assert(surface_calls == 0 && legacy_calls == 0);
    ++errors;
}
#define firmware_board fixture_board
#define getenv mock_env
#define ERROR_LOG mock_error
'''

EPILOG = r'''
#undef firmware_board
#undef getenv
#undef ERROR_LOG

static void expect(easycast_native::Board board, const char *legacy,
                   const char *native, bool good_window, bool passed,
                   unsigned wanted_surfaces, unsigned wanted_legacy,
                   unsigned wanted_errors, const char *screen = nullptr,
                   int configured_screen = 0, const char *expected_screen = nullptr) {
    easycast_native::tested_board = board;
    legacy_flag=legacy;
    native_flag=native;
    legacy_screen=screen;
    config::EasycastScreen=configured_screen;
    sdl_ok=good_window;
    surface_calls=legacy_calls=errors=0;
    selected_screen=nullptr;
    easycastDrm.reset();
    assert(VulkanContext{}.init()==passed);
    assert(surface_calls==wanted_surfaces && legacy_calls==wanted_legacy &&
           errors==wanted_errors);
    if (wanted_legacy)
        assert(expected_screen && selected_screen && !std::strcmp(expected_screen,selected_screen));
}
int main() {
    using easycast_native::Board;
    expect(Board::ordinary_linux,nullptr,nullptr,true,true,1,0,0);
    expect(Board::ordinary_linux,"1",nullptr,true,true,1,1,0,"bottom",0,"bottom");
    expect(Board::ordinary_linux,"1","0",true,true,1,1,0,nullptr,1,"bottom");
    expect(Board::ordinary_linux,"1","0",true,true,1,1,0,nullptr,0,"top");
    expect(Board::ordinary_linux,"0","1",true,false,0,0,1);
    expect(Board::ordinary_linux,"1","0",false,false,1,0,0);
    expect(Board::duo_lite,"1",nullptr,true,false,0,0,1);
    expect(Board::duo_lite,"0","1",true,false,0,0,1);
    expect(Board::duo_lite,"1","1",true,false,0,0,1);
    expect(Board::duo_lite,"0","maybe",true,false,0,0,1);
    expect(Board::duo_lite,nullptr,nullptr,true,true,1,0,0);
    std::puts("Patched EasyCast VulkanContext::init prefix: native failures precede SDL / DRM; RG/SDL paths intact.");
}
'''


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("archive", type=Path)
    cli.add_argument("--cxx", default=os.environ.get("CXX", "c++"))
    cli.add_argument("--cxx-flag", action="append", default=[])
    cli.add_argument("--runner")
    cli.add_argument("--runner-arg", action="append", default=[])
    args = cli.parse_args()

    with args.archive.open("rb") as source:
        if hashlib.file_digest(source, "sha256").hexdigest() != ARCHIVE_SHA:
            raise SystemExit("Unexpected EasyCast 0.3.3 source archive hash")
    with tarfile.open(args.archive, "r|gz") as source:
        raw = None
        for member in source:
            if member.name == SOURCE:
                if not member.isfile() or not 0 < member.size < 1024 * 1024:
                    raise SystemExit("Unexpected upstream renderer source type")
                stream = source.extractfile(member)
                if stream is not None:
                    raw = stream.read()
                break
    if raw is None or hashlib.sha256(raw).hexdigest() != SOURCE_SHA:
        raise SystemExit("Unexpected upstream VulkanContext source hash")

    with tempfile.TemporaryDirectory(prefix="easycast-upstream-route-") as temp:
        work = Path(temp)
        target = work / SOURCE
        target.parent.mkdir(parents=True)
        target.write_bytes(raw)
        subprocess.run(["patch", "--batch", "--fuzz=0", "-p1", "-i", str(PATCH)],
                       cwd=work, check=True)
        patched = target.read_text(encoding="utf-8")
        include = '#include "easycast_native_duo_route.h"'
        start = "bool VulkanContext::init()\n{"
        finish = "    uint32_t extensionsCount = 0;"
        if patched.count(include) != 1 or patched.count(start) != 1 or patched.count(finish) != 1:
            raise SystemExit("Unexpected patch location or duplicated route hook")
        code = patched[patched.index(start):patched.index(finish)]
        handoff = work / "verify-renderer-prefix.cc"
        handoff.write_text(PROLOG + code + "    return true;\n#endif\n}\n" + EPILOG,
                           encoding="utf-8")
        cross = [args.runner, *args.runner_arg] if args.runner else []
        for test in (HERE / "test_upstream_route.cc", handoff):
            exe = work / (test.stem + ".out")
            subprocess.run([args.cxx, "-std=c++17", "-Wall", "-Wextra", "-Werror",
                            "-pedantic", *args.cxx_flag, "-I", str(HERE), str(test),
                            "-o", str(exe)], check=True)
            subprocess.run([*cross, str(exe)], check=True)


if __name__ == "__main__":
    main()
