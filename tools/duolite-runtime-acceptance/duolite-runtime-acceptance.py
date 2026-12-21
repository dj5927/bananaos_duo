#!/usr/bin/env python3
"""Non-destructive Duo Lite stock ABI/headless gate (cloud Linux x86_64)."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import shlex
import shutil
import stat
import struct
import subprocess
import sys
import tempfile

STOCK_IMAGE = "38d4297451dcbb514adceba1427cac2f605b397efdb14400ddd79efd6b111709"
STOCK_FIXTURES = {
    "usr/bin/banana-ui": "2ec45990f2f4b2c6cfb87b615475f2062f5f811267051516bffc4370e38cfb3d",
    "lib/ld-linux-aarch64.so.1": "2850f8e0673886effa11dc19cd80e8c87d08e078da68b226cb08d79781758f88",
    "usr/lib/libasound.so.2.0.0": "dc039b8de8998d0a3adb8fc48afe2684f970bd60c60b1d6e68d3d8fd829f2aaf",
}
SCRIPTS = {
    "rgds08-3ds-shelf-headless.sh": "ec2dc82989e3b29b644065cc5f98fbb07c0920de849ead06d0b72c5a843adc3f",
    "rgds08-rom-folders-headless.sh": "49dc9522b33c557a710150fd4b551b8198a199adda00550bcbec6fe371b842e9",
}
LOADER = "/lib/ld-linux-aarch64.so.1"
GUEST_ELF = "/qa/frontend"
FORBID = re.compile(rb"__wrap_[A-Za-z_]|__real_[A-Za-z_]|"
                    rb"fixture[-_]cores\.c|test[-_]only[-_]core")


def check(cond, text):
    if not cond:
        raise ValueError(text)


def sha(path):
    with Path(path).open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def readelf(flag, exe):
    return subprocess.check_output(["readelf", flag, exe], text=True, errors="strict")


def regular(path):
    p = Path(path)
    check(p.is_file() and not p.is_symlink(), f"not a regular file: {p}")
    return p


def digest(path, expected):
    check(re.fullmatch(r"[a-f\d]{64}", expected) is not None,
          "complete lowercase SHA-256 required")
    check(sha(regular(path)) == expected, f"SHA-256 mismatch: {path}")


def stock_check(root):
    for relative, expected in STOCK_FIXTURES.items():
        digest(root / relative, expected)
    check((root/"etc/banana/release").read_text().strip() == "0.1.0-alpha.65",
          "wrong stock baseline /etc/banana/release")


def extract(image, expected, target, unsquashfs, library_path):
    digest(image, expected)
    env = {**os.environ, "LC_ALL": "C"}
    if library_path:
        env["LD_LIBRARY_PATH"] = str(library_path)
    subprocess.run([str(unsquashfs), "-no-progress", "-no-xattrs",
                    "-processors", "3", "-d", str(target), str(image),
                    "lib", "usr", "etc/banana/release"],
                   timeout=180, env=env, check=True,
                   stdout=subprocess.DEVNULL)


def elf(binary):
    head = readelf("-hW", binary)
    program = readelf("-lW", binary)
    dynamic = readelf("-dW", binary)
    symbols = readelf("-Ws", binary)
    check(re.search(r"Machine:\s*AArch64", head) is not None, "not AArch64")
    check(re.search(r"Type:\s*DYN", head) is not None, "not PIE")
    check(f"[Requesting program interpreter: {LOADER}]" in program, "unexpected ARM interpreter")
    check(re.search(r"\((?:RUNPATH|RPATH)\)", dynamic) is None, "RPATH/RUNPATH is forbidden")
    check(re.search(r"GNU_STACK\s+.+\s+RW\s+", program) is not None, "executable or undecoded stack")
    check("GNU_RELRO" in program, "missing GNU_RELRO")
    check(b"libasound.so.2" in dynamic.encode(), "not linked against real ALSA")
    check(FORBID.search(binary.read_bytes()) is None, "explicit fixture/link-wrapper marker in ELF")
    imports = sorted({m.group(1) for m in re.finditer(r"\bUND\s+(snd_[^\s]+)", symbols)})
    check(imports and all("@ALSA_" in value for value in imports), "missing versioned ALSA imports")
    return {
        "alsa": imports, "hardening": {
            "immediate_binding": "BIND_NOW" in dynamic or bool(re.search(r"\bFLAGS_1\b.*\bNOW\b", dynamic)),
            "stack_canary": bool(re.search(r"\b__stack_chk_fail@", symbols)),
            "fortified_libc": bool(re.search(r"\b__[a-z0-9_]+_chk@", symbols)),
        }
    }


def network_filter():
    # QEMU and bubblewrap are host x86-64 binaries. Keep all networking and
    # io_uring off, including when this container blocks separate net namespaces.
    check(platform.machine() == "x86_64", "seccomp policy only qualified on x86_64")
    insns = [
        (0x20, 0, 0, 4),                 # load seccomp_data.arch
        (0x15, 1, 0, 0xc000003e),        # AUDIT_ARCH_X86_64
        (0x06, 0, 0, 0x80000000),        # kill any other syscall ABI
        (0x20, 0, 0, 0),                 # load syscall id
        (0x54, 0, 0, 0x3fffffff),        # also catch x32 ABI numbers
    ]
    for syscall in [*range(41, 56), 288, 299, 307, 425, 426, 427]:
        insns += [(0x15, 0, 1, syscall), (0x06, 0, 0, 0x00050001)]  # EPERM
    insns.append((0x06, 0, 0, 0x7fff0000))  # allow remaining calls
    fd = os.memfd_create("duolite-qa-no-network", os.MFD_CLOEXEC)
    os.write(fd, b"".join(struct.pack("=HBBI", *part) for part in insns))
    os.lseek(fd, 0, os.SEEK_SET)
    return fd


def guest(conf, extra):
    scratch = Path(conf["bench"]).resolve()
    root = Path(conf["root"]).resolve()
    assets = Path(conf["assets"]).resolve()
    qemu = regular(Path(conf["qemu"]))
    elfpath = regular(Path(conf["binary"]))
    env_args = []
    for key in ("BANANA_BOARD", "BANANA_LANG_MISSING",
                "BANANA_DUOLITE_RGDS08_HOME_DEFAULTS", "ALSA_CONFIG_PATH"):
        if key in os.environ:
            val = os.environ[key]
            if key in ("BANANA_LANG_MISSING", "ALSA_CONFIG_PATH"):
                check(Path(val).resolve().is_relative_to(scratch),
                      f"{key} must point into the owned fixture directory")
            env_args += ["--setenv", key, val]
    fd = network_filter()
    try:
        argv = ["bwrap", "--die-with-parent", "--unshare-user-try",
                "--unshare-pid", "--unshare-ipc", "--unshare-uts",
                "--seccomp", str(fd), "--clearenv",
                "--tmpfs", "/", "--ro-bind", str(root/"lib"), "/lib",
                "--ro-bind", str(root/"usr"), "/usr",
                "--ro-bind", str(root/"etc"), "/etc", "--dev", "/dev",
                "--tmpfs", "/tmp", "--dir", "/qa",
                "--ro-bind", str(qemu), "/qa/qemu",
                "--ro-bind", str(elfpath), GUEST_ELF,
                "--ro-bind", str(assets.parent), str(assets.parent),
                "--bind", str(scratch), str(scratch),
                "--setenv", "LANG", "C.UTF-8",
                "--setenv", "HOME", str(scratch),
                "--setenv", "PATH", "/usr/bin:/bin",
                "--chdir", str(scratch), *env_args,
                "--", "/qa/qemu", "-cpu", "cortex-a72", "-L", "/",
                "-E", "LD_LIBRARY_PATH=/usr/lib:/lib"]
        if extra == ["__qa_loader_list__"]:
            argv += [LOADER, "--list", GUEST_ELF]
        else:
            argv += [GUEST_ELF, *extra]
        return subprocess.run(argv, pass_fds=(fd,), timeout=55).returncode
    finally:
        os.close(fd)


def wrapper(bench, name, root, binary, assets, qemu):
    path = bench / (name+".conf.json")
    path.write_text(json.dumps({
        "bench": str(bench), "root": str(root), "binary": str(binary),
        "assets": str(assets), "qemu": str(qemu)}, ensure_ascii=False))
    exe = bench / (name+"-ui")
    command = shlex.join([sys.executable, str(Path(__file__).resolve()), "--guest", str(path)])
    exe.write_text("#!/bin/sh\nexec " + command + ' "$@"\n')
    exe.chmod(0o700)
    return exe


def run_logged(argv, output, env=None, timeout=65):
    with output.open("w") as stream:
        result = subprocess.run(argv, env=env, timeout=timeout,
                                stdout=stream, stderr=subprocess.STDOUT)
    if result.returncode:
        raise RuntimeError(f"exit {result.returncode}: {output}\n"
                           + output.read_text(errors="replace")[-2800:])
    return output.read_text(errors="replace")


def loader_check(exe, bench):
    result = run_logged([exe, "__qa_loader_list__"], bench/(exe.name+"-loader.log"))
    check("not found" not in result, "dependency not found on exact guest")
    check(re.search(r"libasound\.so\.2\s*=>\s*/usr/lib/libasound\.so\.2\b", result) is not None,
          "actual ALSA did not resolve in guest")
    for value in re.findall(r"=>\s*(/[^ \t\n]+)", result):
        check(value.startswith(("/lib/", "/usr/lib/")), f"unexpected DSO location: {value}")


def write_report(work, data):
    report = work / "runtime-acceptance.json"
    report.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n")
    print(report)


def run_cli():
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("--stock-image", type=Path, required=True)
    a.add_argument("--unsquashfs", type=Path, required=True)
    a.add_argument("--extractor-libdir", type=Path)
    a.add_argument("--qemu", type=Path, required=True)
    z = a.add_mutually_exclusive_group()
    z.add_argument("--frontend", type=Path, help="QA executable against exact stock root")
    z.add_argument("--candidate-image", type=Path, help="full candidate rootfs; strict hardening gate")
    a.add_argument("--candidate-sha")
    a.add_argument("--regressions", type=Path)
    a.add_argument("--audio-probes", type=Path, help="exact 94f1d18 PCM and mic witnesses")
    cfg = a.parse_args()
    os.umask(0o077)
    work = Path(tempfile.mkdtemp(prefix="duolite-runtime-acceptance.", dir="/tmp"))
    bench = work/"bench"
    bench.mkdir()
    print(f"Owned scratch: {work}", flush=True)
    stock = work/"stock"
    extract(cfg.stock_image.resolve(), STOCK_IMAGE, stock, cfg.unsquashfs.resolve(),
            cfg.extractor_libdir)
    stock_check(stock)
    original = stock/"usr/bin/banana-ui"
    st = elf(original)
    s_assets = stock/"usr/share/banana/rnds"
    check((s_assets/"fonts").is_dir(), "stock UI font assets missing")
    qemu = cfg.qemu.resolve()
    check("INTERP" not in readelf("-lW", qemu), "need statically linked host QEMU")
    w = wrapper(bench, "stock", stock, original, s_assets, qemu)
    loader_check(w, bench)
    summary = {"stock_version": "0.1.0-alpha.65", "stock_sha256": STOCK_IMAGE,
               "stock_elf": sha(original), "stock_alsa_symbol_count": len(st["alsa"]),
               "virtual_only": True, "physical_checks_not_run":
               ["panels/rotation/touch", "buttons", "real ALSA speakers/mic",
                "microSD hotplug", "GPU handoff/suspend", "real gameplay"]}
    menu_smoke(w, bench, s_assets, name="stock", shortcut=False)
    if cfg.audio_probes:
        audio_smoke(stock, s_assets, bench, qemu, cfg.audio_probes, "stock")
        summary["synthetic_audio"] = "packaged stock ALSA playback and capture verified"
    if cfg.frontend or cfg.candidate_image:
        check(cfg.candidate_sha is not None, "explicit --candidate-sha required")
        if cfg.candidate_image:
            root = work/"candidate"
            extract(cfg.candidate_image.resolve(), cfg.candidate_sha, root,
                    cfg.unsquashfs.resolve(), cfg.extractor_libdir)
            binpath = root/"usr/bin/banana-ui"
            candidate_version = regular(root/"etc/banana/release").read_text().strip()
            check(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9.+-]{0,95}", candidate_version) is not None,
                  "invalid candidate release identifier")
        else:
            root = stock
            binpath = cfg.frontend.resolve()
            digest(binpath, cfg.candidate_sha)
            candidate_version = None
        candidate = elf(binpath)
        check(st["alsa"] == candidate["alsa"], "candidate ALSA imports differ from actual stock")
        assets = root/"usr/share/banana/rnds"
        test = wrapper(bench, "candidate", root, binpath, assets, qemu)
        loader_check(test, bench)
        if cfg.candidate_image:
            # An overlay can resolve in its own root yet require unintended new
            # glibc/GLIBCXX symbols. Also load against the exact previous ABI.
            probe = wrapper(bench, "candidate-on-stock", stock, binpath, s_assets, qemu)
            loader_check(probe, bench)
        menu_smoke(test, bench, assets, name="candidate", shortcut=True)
        if cfg.audio_probes and cfg.candidate_image:
            audio_smoke(root, assets, bench, qemu, cfg.audio_probes, "candidate")
        if cfg.regressions:
            for name, expected in SCRIPTS.items():
                path = (cfg.regressions/name).resolve()
                digest(path, expected)
                run_logged(["sh", path, assets, test], bench/(name+".log"),
                           env={**os.environ, "TMPDIR": str(bench)}, timeout=240)
        summary.update({
            "candidate_mode": "rootfs" if cfg.candidate_image else "frontend-witness",
            "candidate_version": candidate_version,
            "candidate_elf": sha(binpath), "candidate_hardening": candidate["hardening"],
            "same_real_alsa_abi": True, "regressions": bool(cfg.regressions)
        })
        write_report(work, summary)
        if cfg.candidate_image:
            check(all(candidate["hardening"].values()), "release hardening gate not satisfied")
            check(cfg.regressions is not None, "release gate requires both pinned regressions")
            check(cfg.audio_probes is not None, "release gate requires pinned actual-library PCM/mic witnesses")
    else:
        write_report(work, summary)

def audio_smoke(root, assets, bench, qemu, probes, name):
    # Pinned QA binaries invoke the normal sound and mic implementations. The
    # bwrap dev table contains no ALSA hardware; the config uses only file/null.
    expected = {
        "pcm-smoke": "66a3c62abf8c152745c07fc84ba5313b368c4fff65b6b152f940def8f594839a",
        "mic-smoke": "a9646f6e058b59c88be1fe2d59e80c7790762c5484855e741a65f4c760db58e0",
    }
    work = bench/(name+"-pcm-mic")
    work.mkdir()
    out = work/"menu.raw"
    inp = work/"mic-in.raw"
    replay = work/"mic-out.raw"
    inp.write_bytes(struct.pack("<hh", 1000, -1000) * 240_000)
    for n, h in expected.items():
        binary = (probes/n).resolve()
        digest(binary, h)
        w = wrapper(bench, name+"-"+n, root, binary, assets, qemu)
        conf = work/(n+".conf")
        if n == "pcm-smoke":
            conf.write_text(f'pcm.duonull {{ type null }}\n'
                            f'pcm.!default {{ type file slave.pcm duonull file "{out}" format raw }}\n')
            extra = [assets/"sounds"]
        else:
            conf.write_text(f'pcm.duonull {{ type null }}\n'
                            f'pcm.duoin {{ type file slave.pcm duonull file "/dev/null" infile "{inp}" format raw }}\n'
                            f'pcm.duoout {{ type file slave.pcm duonull file "{replay}" format raw }}\n'
                            'pcm.!default { type asym playback.pcm duoout capture.pcm duoin }\n')
            extra = []
        run_logged([w, *extra], work/(n+".log"),
                   env={**os.environ, "ALSA_CONFIG_PATH": str(conf)}, timeout=15)
    samples = list(struct.iter_unpack("<h", out.read_bytes()))
    check(len(samples) > 480 and sum(v != 0 for v, in samples) > 100,
          "stock ALSA menu synth returned no useful PCM")
    check(replay.read_bytes() == struct.pack("<hhhh", 1000, 1000, -1000, -1000)*120_000,
          "stock ALSA synthetic mic did not round-trip exactly")


def menu_smoke(exe, bench, assets, name, shortcut):
    from PIL import Image, ImageChops

    fixture = bench/"games"
    rom = fixture/"gba/RuntimeWitness.gba"
    rom.parent.mkdir(parents=True, exist_ok=True)
    rom.write_bytes(b"Filename only: this is not a game or a cartridge.\n")
    systems = bench/"systems.conf"
    systems.write_text("[gba]\nname = Game Boy Advance\next = gba\n"
                       "always = yes\nrun = /bin/false %ROM%\n")
    share = bench/"share"
    share.mkdir(exist_ok=True)

    env_base = {**os.environ, "BANANA_BOARD": "duolite",
                "BANANA_DUOLITE_RGDS08_HOME_DEFAULTS": "0"}
    for dim, h, top in ((1280, 960, 1707), (1024, 768, 1365)):
        screenshots = {}
        for lang in ("en", "ko"):
            home = bench/f"{name}-{dim}-{lang}"
            home.mkdir()
            (home/"settings.conf").write_text(
                f"wifi=off\nbluetooth=off\ntheme=dark\nlanguage={lang}\nparental=off\ncore.gba=gpsp\n")
            env = {**env_base, "BANANA_LANG_MISSING": str(home/"missing-language")}
            out = run_logged([exe, "--assets", assets, "--banana", share,
                              "--systems", systems, "--roms", fixture,
                              "--data", home, "--size", f"{dim}x{h}",
                              "--top-width", str(top), "--headless", str(home)+"/",
                              "--script", "homeid gba; shot home; press start; shot settings; "
                                          "press b; homeid gba; press a; press x; shot game; press b; press b"],
                             home/"headless.log", env=env)
            for marker in ("homeid gba: tile", "press start: settings open",
                           "press b: settings closed", "press x: game page for " + str(rom)):
                check(marker in out, f"missing menu navigation marker {marker}: {home}")
            if lang == "ko":
                check(re.search(r"language: .+\(ko\)", out) is not None,
                      f"real Korean catalog was not activated: {home}")
            for stage in ("home", "settings", "game"):
                for panel, geometry in (("top", (top, h)), ("bot", (dim, h))):
                    target = home/f"{stage}-{panel}.png"
                    with Image.open(target) as image:
                        check(image.size == geometry, f"wrong framebuffer geometry {target}: {image.size}")
                        check(any(a != b for a, b in image.convert("RGB").getextrema()),
                              f"blank or uniform framebuffer: {target}")
            screenshots[lang] = home/"settings-bot.png"
        with Image.open(screenshots["en"]) as en, Image.open(screenshots["ko"]) as ko:
            changed = ImageChops.difference(en.convert("RGB"), ko.convert("RGB")).getbbox()
            check(changed is not None, f"rendered language did not change: {dim}")

    if shortcut:
        home = bench/(name+"-stock-core-shortcut")
        home.mkdir()
        (home/"settings.conf").write_text(
            "wifi=off\nbluetooth=off\ntheme=dark\nlanguage=en\nparental=off\ncore.gba=gpsp\n")
        out = run_logged(
            [exe, "--assets", assets, "--banana", share, "--systems", systems,
             "--roms", fixture, "--data", home, "--size", "1280x960", "--top-width", "1707",
             "--headless", str(home)+"/",
             "--script", "homeid gba; press x; shot opened; press right; press b; press x; "
                         "touch 1 60 442; press x; press b"],
            home/"headless.log", env={**env_base, "BANANA_DUOLITE_RGDS08_HOME_DEFAULTS": "1"})
        check(out.count("press x: platform defaults core.gba") == 3,
              f"no Home X platform settings with actual guest cores: {home}")
        check(out.count("press b: settings closed") == 2,
              f"unexpected Home/Settings return behavior: {home}")
        check(re.search(r"^core\.gba\s*=\s*mgba$", (home/"settings.conf").read_text(), re.M),
              f"could not persist actual mGBA core selection in scratch: {home}")


if __name__ == "__main__":
    try:
        if len(sys.argv) >= 3 and sys.argv[1] == "--guest":
            sys.exit(guest(json.loads(Path(sys.argv[2]).read_text()), sys.argv[3:]))
        run_cli()
    except (ValueError, RuntimeError, OSError, subprocess.SubprocessError) as exc:
        sys.exit(f"duolite-runtime-acceptance: {exc}")

