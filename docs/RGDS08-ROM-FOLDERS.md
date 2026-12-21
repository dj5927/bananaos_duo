# Duo Lite: organize ROMs with underscore folders

This is a source migration from our
[RG DS BananaLinux v0.8.0.38](https://github.com/dj5927/BananaLinux/commit/760dc2ac87b16a6bfc1c7bbf57b1f8f165b02a32)
onto the Duo Lite foundation and audio QA source at `94f1d18`. It does not
change the alpha.65 release, firmware, partitions, updater, PortMaster or
emulator launchers.

- A folder such as `_액션` appears as **액션**. Put a matching
  `_액션.png` directly inside it to use custom art. This file isn't listed
  as a game, including on platforms that recognize PNG cartridges.
- A or touch opens a folder. B returns to its parent and selects the folder
  you just left. Plain folders still flatten into the game list.
- X options, favorites, resume and launch use the actual game pathname.
  Folder rows aren't launchable, don't go into favorites/recent lists, and
  aren't written into saves. Renaming a game or deleting one in the existing
  game-options screen keeps the current folder where still available.
- The first game name is no longer confused with gamelist.xml's
  `<gameList>` wrapper when `<folder>` metadata comes first.
- The donor folder walker has an additional Duo confinement check: an
  out-of-root symlink, dangling link or directory cycle cannot add a folder,
  game, or custom icon. The existing 3DS helper/empty rules and flat
  Ports, tools, and app shelves are preserved.

## Offline check

Prepare the pinned Duo source with `patches/0015-rgds08-rom-folders.patch`
in its normal patch order. Build the standard `banana-ui` executable and run
the real headless entry from an isolated machine:

```sh
sh tests/rgds08-rom-folders-headless.sh /absolute/ui/assets/rnds /absolute/banana-ui
```

The fixture uses Python Pillow for a test-generated thumbnail and the
actual rendered image's pixel check. It uses inert filenames with no game
data. A single disposable fixture is deleted to exercise the existing Game
Options route. For ARM64, pass a QEMU wrapper for your AArch64 executable.
This is not a physical controller, panel, SD hotplug, or gameplay test.
