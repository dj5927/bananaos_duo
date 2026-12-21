#!/usr/bin/env python3
"""Offline candidate-route rehearsal using the exact reviewed alpha.65 merger.

No device, mounted image, game, emulator or launch command is used. Only one
known shell script from the image runs, with four isolated fixture paths.
"""
import argparse
import configparser
import hashlib
import os
from pathlib import Path
import subprocess
import tempfile


OLD = "/usr/libexec/banana/run-retroarch citra %ROM%"
MOCK = "/nonexistent/peel-duo-offline-route %ROM%"
MERGER = "604144bcd5dc103005cb2edebfec090019ff1b661872c0a5be138032a4d4ee01"
old_route = f"[3ds]\nrun = {OLD}\n"
edited_folder = "my existing games/3ds"
keep_psp = "[psp]\nperf = powersave\n"


def config(text):
    cfg = configparser.ConfigParser(interpolation=None, strict=False)
    cfg.read_string(text)
    return cfg


def write_config(p, cfg):
    with p.open("w", encoding="utf-8") as f:
        cfg.write(f)


def require(value, why):
    if not value:
        raise ValueError(why)


def run(args, temp):
    image = args.alpha65_image.resolve(strict=True)

    def cat(path):
        return subprocess.check_output([args.unsquashfs, "-cat", str(image), path])

    require(cat("etc/banana/board").strip() == b"duolite", "expected a Duo Lite image")
    require(cat("etc/banana/release").strip() == b"0.1.0-alpha.65", "expected exact alpha.65 baseline")
    merged_program = cat("usr/libexec/banana/systems-merge")
    require(hashlib.sha256(merged_program).hexdigest() == MERGER, "unreviewed merger, will not execute")
    stocks = cat("etc/banana/systems.conf").decode("utf-8")
    history = cat("etc/banana/systems.history").decode("utf-8")
    stock = config(stocks)
    require(stock["3ds"]["folder"] == "3ds" and stock["3ds"]["run"] == OLD,
            "alpha.65 stock route or folder changed")
    require(stock["peeldisplay"]["run"] == "/usr/libexec/banana/run-peel-duo-display %ROM%",
            "alpha.65 display test route changed")

    script, img, card, out, hist = (temp / name for name in ("merger", "image", "card", "out", "history"))
    script.write_bytes(merged_program)
    future = config(stocks)
    future["3ds"]["run"] = MOCK
    future.remove_section("peeldisplay")
    write_config(img, future)

    def merge(text, records=history):
        card.write_text(text, encoding="utf-8")
        hist.write_text(records, encoding="utf-8")
        before = (img.read_bytes(), card.read_bytes(), hist.read_bytes())
        subprocess.run(["sh", script, img, card, out, hist], cwd=temp,
                       env={"PATH": os.defpath, "LC_ALL": "C"}, check=True)
        require(before == (img.read_bytes(), card.read_bytes(), hist.read_bytes()),
                "the merger wrote to an input instead of only its runtime output")
        return config(out.read_text(encoding="utf-8"))

    require(merge(old_route)["3ds"]["run"] == OLD,
            "missing regression: current merger should replay an unrecognised old Citra route")
    with_history = history.rstrip("\n") + f"\n3ds\trun\t{OLD}\n"
    for k, v in stock["peeldisplay"].items():
        with_history += f"peeldisplay\t{k}\t{v}\n"
    actual = merge(stocks, with_history)
    require(actual["3ds"]["run"] == MOCK, "copied old default did not switch")
    require(actual["3ds"]["folder"] == "3ds", "stock ROM catalog path changed")
    require("peeldisplay" not in actual, "copied old display test reappeared")
    actual = merge(stocks)
    require("peeldisplay" in actual and actual["3ds"]["run"] == OLD,
            "without history the dead stock route or retired tile must reproduce")
    print("PASS: old card retains Citra route / duplicates diagnostic tile without history; "
          "exact history rows repair both stock defaults")

    overrides = (
        "run = /usr/libexec/banana/run-retroarch  citra %ROM%",
        "run =",
        "run = /nonexistent/custom-3ds %ROM%",
    )
    for override in overrides:
        card_data = f"[3ds]\nfolder = {edited_folder}\n{override}\n{keep_psp}"
        merged = merge(card_data, with_history)
        require(merged["3ds"].get("run") != MOCK,
                "history-only fix unexpectedly accepted a non-exact route")
        # Model only: the future immutable policy must own this one effective
        # field. No production path, image or card file is edited.
        before = {s: dict(merged[s]) for s in merged}
        wanted = {s: data.copy() for s, data in before.items()}
        wanted["3ds"]["run"] = MOCK
        merged["3ds"]["run"] = MOCK
        got = {s: dict(merged[s]) for s in merged}
        require(got == wanted and got["3ds"]["folder"] == edited_folder
                and got["psp"]["perf"] == "powersave"
                and (card.read_text() == card_data),
                "mock immutable route policy changed something beyond the effective 3DS launch")
    print("PASS: history alone misses re-spaced, empty and custom routes. "
          "A locked effective [3ds].run preserves card bytes, folder choices and PSP settings.")
    print("No emulator executed and no real app route changed. Physical Peel release gate remains closed.")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("alpha65_image", type=Path, help="local Duo Lite alpha.65 rootfs.squashfs")
    ap.add_argument("--unsquashfs", default="unsquashfs")
    args = ap.parse_args()
    try:
        with tempfile.TemporaryDirectory(prefix="duolite-peel-transition-") as tmp:
            run(args, Path(tmp))
    except (OSError, ValueError, subprocess.CalledProcessError) as e:
        ap.exit(1, f"FAIL: {e}\n")


if __name__ == "__main__":
    main()
