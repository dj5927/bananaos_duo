#!/usr/bin/env python3
"""Exercise the production frontend entrypoint with isolated Duo-width fixtures."""
import argparse
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
ASSETS = REPO / "ui/assets"

def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    parser.add_argument("--runner", action="append", default=[],
                        help="Optional argv prefix; repeat for each argument, e.g. --runner=qemu-aarch64 --runner=-L")
    cli = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="duolite-038-ui-") as directory:
        home = Path(directory)
        data, roms, out = home / "data", home / "roms", home / "shots"
        for p in (data, roms, out, home / "run", home / "cores"):
            p.mkdir()
        table = home / "systems.conf"
        write(table, """
[nds]
name = Nintendo DS
maker = Nintendo
ext = nds
always = yes
run = /usr/libexec/banana/run-nds %ROM%

[3ds]
name = Nintendo 3DS
maker = Nintendo
folder = 3ds
ext = 3ds
always = yes
run = /usr/libexec/banana/run-retroarch citra %ROM%

[3ds_native]
name = Nintendo 3DS
maker = Pocket Native
folder = 3DS_NATIVE
always = yes
run = /usr/libexec/banana/run-3ds-native %ROM%
""")
        write(data / "settings.conf", "language = ko\nshelf.3ds = auto\nshelf.3ds_native = auto\n")
        write(roms / "nds/_액션/First.nds", "not a ROM")
        write(roms / "nds/_액션/Second.nds", "not a ROM")
        write(roms / "nds/gamelist.xml", """<?xml version="1.0"?>
<gameList>
  <folder><path>./_액션</path><name>액션</name></folder>
  <game><path>./_액션/First.nds</path><name>첫 한글게임</name><sortname>0001</sortname></game>
  <game><path>./_액션/Second.nds</path><name>둘째 한글게임</name><sortname>0002</sortname></game>
</gameList>
""")
        shutil.copyfile(ASSETS / "rnds/icons/3ds.png", roms / "nds/_액션/_액션.png")
        write(roms / "3ds/updata_dlc/NotAPlayableGame.3ds", "not a game")
        write(roms / "3ds/Pocket Native/README.txt", "no identified kit")
        env = dict(os.environ, BANANA_BOARD="duolite", BANANA_RUN=str(home / "run"),
                   BANANA_RA_CORE_DIRS=str(home / "cores"),
                   BANANA_LANG_MISSING=str(home / "missing-lang.txt"))
        def run(script):
            process = subprocess.run(
                [*cli.runner, str(cli.binary.resolve()), "--assets", str(ASSETS / "rnds"),
                 "--banana", str(ASSETS / "banana"), "--splash", str(ASSETS / "splash"),
                 "--systems", str(table), "--roms", str(roms), "--data", str(data),
                 "--headless", str(out) + "/", "--size", "1280x960", "--top-width", "1706",
                 "--script", script], env=env, capture_output=True, encoding="utf-8", timeout=90)
            log = process.stdout + process.stderr
            if process.returncode:
                raise AssertionError(log)
            return log

        def games_on_home(log):
            order = re.search(r"shelf-order: ([^\n]+)", log)
            assert order, log
            return set(order.group(1).split()) - {"storeapps"}

        log = run("shelf-order; homeid nds; press x; shot defaults; press b; shot home; "
                  "touch 1 602 442; shot home-edit; press x; press x; press b; "
                  "lib nds 0; romlist; press a; romlist; press x; shot game-menu; press b; press b; romlist")
        assert games_on_home(log) == {"nds"}, log
        assert re.search(r"press x: platform defaults nds.*?press b: settings closed", log, re.S), log
        assert re.search(r"touch 602 442: used.*?shot home-edit.*?press x: used, view 0.*?press x: platform defaults nds", log, re.S), log
        assert re.search(r"folder=1 title=액션 rel=_액션 box=[^\n]+/_액션\.png", log), log
        assert re.search(r"romlist scope=_액션 rows=2\n.*folder=0 title=첫 한글게임 rel=_액션/First\.nds", log), log
        assert "game page title: 첫 한글게임" in log, log
        assert re.search(r"press b: settings closed.*?romlist scope= rows=1", log, re.S), log
        for view in ("defaults", "home", "home-edit", "game-menu"):
            for screen in ("top", "bot"):
                assert (out / f"{view}-{screen}.png").stat().st_size > 4096
        write(home / "cores/citra_libretro.so", "presence fixture only; not loaded")
        write(roms / "3ds/Playable.3ds", "synthetic ROM path")
        log = run("shelf-order; homeid 3ds; press x; shot citra-defaults; press b; press a; romlist")
        assert games_on_home(log) == {"nds","3ds"}, log
        assert "press x: platform defaults 3ds" in log and "press b: settings closed" in log, log
        assert "romlist scope= rows=1" in log and "rel=Playable.3ds" in log, log
        write(data / "settings.conf", "language = ko\nshelf.3ds = hide\nshelf.3ds_native = show\n")
        log = run("shelf-order")
        assert games_on_home(log) == {"nds","3ds_native"}, log
        print("PASS Duo-width Home X/B and touch Edit, folder navigation/icon and first Korean title, per-game X, 3DS show/hide/DLC")

if __name__ == "__main__":
    main()
