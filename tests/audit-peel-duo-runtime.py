#!/usr/bin/env python3
"""Check the installed synthetic Peel display runtime in a Duo Lite SquashFS.

This is a host-side dependency presence check, not a libdrm/EGL device probe.
It neither mounts the image nor executes any program contained in it.
"""
import argparse
import os
from pathlib import Path
import re
import subprocess
import tempfile


RUN = "usr/libexec/banana"
APPS = "usr/share/banana/apps"
FRONT = f"{RUN}/peel-duo-display"
PROBE = f"{RUN}/peel-duo-display-probe"
PATTERN = f"{RUN}/peel-duo-display-pattern.so"
PATTERN_ABI = {
    "retro_set_environment", "retro_set_video_refresh", "retro_set_input_poll",
    "retro_set_input_state", "retro_set_audio_sample", "retro_set_audio_sample_batch",
    "retro_init", "retro_deinit", "retro_load_game", "retro_unload_game",
    "retro_get_system_av_info", "retro_run", "retro_serialize_size",
}
DRIVER_SYMBOLS = {
    "libgbm.so.1": {"gbm_bo_get_fd", "gbm_bo_get_offset", "gbm_bo_get_plane_count",
                   "gbm_bo_get_modifier"},
    "libEGL.so.1": {"eglGetPlatformDisplay", "eglGetProcAddress", "eglMakeCurrent",
                    "eglCreateContext", "eglDestroyContext"},
    "libGLESv2.so.2": {"glGenFramebuffers", "glFinish", "glReadPixels"},
}
DRIVER = "usr/lib/dri/msm_dri.so"
INTERP = "lib/ld-linux-aarch64.so.1"


def version_tables(report):
    """Extract GNU version requirements by SONAME and definition names."""
    needs, defines = {}, set()
    section = provider = None
    for line in report.splitlines():
        if line.startswith("Version ") and " section " in line:
            section = line.split()[1]
            provider = None
        if section == "needs":
            if match := re.search(r"\bFile:\s+(\S+)\s+Cnt:", line):
                provider = match[1]
                needs.setdefault(provider, set())
            if match := re.search(r"\bName:\s+(\S+)\s+Flags:", line):
                if provider is None:
                    raise ValueError("version needs without a provider")
                needs[provider].add(match[1])
        elif section == "definition":
            # Do not confuse parent names or the .dynsym version table with definitions.
            if match := re.search(r"\bIndex:\s+\d+\s+Cnt:\s+\d+\s+Name:\s+(\S+)", line):
                defines.add(match[1])
    return needs, defines


def require_versions(consumer, needs, providers):
    for soname, versions in needs.items():
        if soname not in providers:
            raise ValueError(f"/{consumer}: version-table provider {soname} is not a direct dependency")
        missing = versions - providers[soname]
        if missing:
            raise ValueError(f"/{consumer}: /{soname} lacks required ABI version(s): {', '.join(sorted(missing))}")


def audit(args, tmp):
    rp = Path(args.image).resolve(strict=True)
    tool_env = dict(os.environ, LC_ALL="C")

    def image_path(name, required=True):
        got = subprocess.run([args.unsquashfs, "-cat", str(rp), name],
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=tool_env)
        if got.returncode:
            if not required and b"no matches" in got.stderr:
                return None
            raise ValueError(f"cannot read /{name}: {got.stderr.decode(errors='replace').strip()}")
        return got.stdout

    if image_path("etc/banana/board").strip() != b"duolite":
        raise ValueError("not a Duo Lite rootfs")
    release = image_path("etc/banana/release").strip().decode("ascii")
    launcher = image_path(f"{RUN}/run-peel-duo-display")
    subprocess.run(["sh", "-n"], input=launcher, check=True)
    if PATTERN.encode() not in launcher.replace(b"$run/", (RUN + "/").encode()):
        raise ValueError("launcher does not call the installed synthetic core")
    image_path(f"{APPS}/Peel 3DS Display Test.peelqa")

    # ELF inspection is offline; unsquashfs -cat resolves image symlinks in the
    # image rather than following a name into the host file system.
    elf_out = tmp / "image.elf"
    seen = {}
    resolved = {}
    versions = {}

    def readelf(*args_readelf):
        return subprocess.check_output([args.readelf, "-W", *args_readelf, str(elf_out)],
                                       text=True, encoding="utf-8", errors="replace", env=tool_env)

    def inspect(name, data, symbols=False, program=False):
        if name in seen:
            return
        elf_out.write_bytes(data)
        header = readelf("-h")
        if not re.search(r"Class:\s+ELF64\b", header) or not re.search(r"Machine:\s+AArch64\b", header):
            raise ValueError(f"/{name}: not AArch64 ELF64")
        if program:
            segment = readelf("-l")
            if f"Requesting program interpreter: /{INTERP}" not in segment:
                raise ValueError(f"/{name}: expected /{INTERP} ELF interpreter")

        wanted = symbols if symbols else set()
        if wanted:
            exported = {
                cols[7].split("@", 1)[0]
                for line in readelf("--dyn-syms").splitlines()
                if len(cols := line.split()) >= 8 and cols[0].endswith(":")
                and cols[4] in {"GLOBAL", "WEAK"} and cols[6] != "UND"
                and cols[5] in {"DEFAULT", "PROTECTED"}
            }
            if missing := wanted - exported:
                raise ValueError(f"/{name}: missing exported {', '.join(sorted(missing))}")
        dyn = readelf("-d")
        # The current image uses the default loader search directories below.
        # Refuse to claim closure for an alternate search order.
        if re.search(r"\((?:RPATH|RUNPATH)\)[^\n]*\[[^\]]+\]", dyn):
            raise ValueError(f"/{name}: RPATH/RUNPATH requires separate audit")
        deps = tuple(re.findall(r"\(NEEDED\).*?\[([^\]]+)\]", dyn))
        versions[name] = version_tables(readelf("--version-info"))
        seen[name] = deps
        for dep in deps:
            library(dep)

    def library(name):
        if name in resolved:
            return
        if re.fullmatch(r"[A-Za-z0-9_+.-]+", name) is None or name in {".", ".."}:
            raise ValueError(f"invalid shared-library name: {name!r}")
        for directory in ("lib", "usr/lib"):
            p = f"{directory}/{name}"
            data = image_path(p, required=False)
            if data is not None:
                resolved[name] = p
                inspect(p, data, DRIVER_SYMBOLS.get(name))
                return
        raise ValueError(f"unresolved /lib or /usr/lib dependency {name}")

    inspect(FRONT, image_path(FRONT), program=True)
    inspect(PROBE, image_path(PROBE), program=True)
    inspect(PATTERN, image_path(PATTERN), PATTERN_ABI)
    inspect(DRIVER, image_path(DRIVER))
    for name in DRIVER_SYMBOLS:
        library(name)  # also covers explicit dlopen/dlsym dependencies
    for consumer, (needs, _) in versions.items():
        require_versions(consumer, needs, {soname: versions[resolved[soname]][1]
                                           for soname in seen[consumer]})
    for command in ("timeout", "mktemp", "grep", "cut"):
        paths = (f"usr/bin/{command}", f"bin/{command}")
        if not any(image_path(p, required=False) is not None for p in paths):
            raise ValueError(f"launcher command not found in image: {command}")
    print(f"PASS {release}: AArch64 frontend, probe, pattern and MSM DRI target; "
          f"{len(resolved)} shared libraries resolved; GNU ABI versions, pattern ABI and EGL/GBM/GLES exports exist")
    print("Not validated: device EGL extension support, modifier/import/scanout, DRM ownership, or live geometry.")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("image", help="prepared Duo Lite rootfs.squashfs")
    ap.add_argument("--unsquashfs", default="unsquashfs")
    ap.add_argument("--readelf", default="readelf")
    args = ap.parse_args()
    try:
        with tempfile.TemporaryDirectory(prefix="peel-duo-runtime-") as tmp:
            audit(args, Path(tmp))
    except (OSError, ValueError, subprocess.CalledProcessError) as e:
        ap.exit(1, f"FAIL: {e}\n")


if __name__ == "__main__":
    main()
