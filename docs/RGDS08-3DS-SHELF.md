# RG DS .38 visibility rules for Duo Lite's 3DS shelf

Duo Lite alpha.65 marks `[3ds]` as `always=yes`. Its Home library treated
that as "always," even after selecting **With games**. Our
`dj5927/BananaLinux` `v0.8.0.38` revision
`760dc2ac87b16a6bfc1c7bbf57b1f8f165b02a32` checks actual entries for
`n3ds` and `3ds_native`; empty folders don't qualify.

This adapts that behavior to the Duo `3ds` identifier as well as the
RG DS identifiers if already declared in a user's systems file:

- **With games** (also the default): show the shelf when an actual file matches
  its existing extension list.
- **Always**: show the shelf even when empty.
- **Hidden**: do not show the shelf, regardless of game files.

For an ordinary 3DS shelf, artwork, empty folders, the `updata_dlc` directory,
and the two `Pocket Native` / `pocket-native` helper directory names don't
supply games to its emulator. This does not add a native launcher, change a
console's accepted extensions, examine game content, or change SD
mounting. Built-in Tools/diagnostic tiles, Ports, home ordering/editing and
all other platform policies remain unchanged.

## Host test

With the prepared source's ordinary headless UI (or a QEMU wrapper around
its AArch64 build), run:

```sh
sh tests/rgds08-3ds-shelf-headless.sh /absolute/ui/assets/rnds /absolute/banana-ui
```

The fixtures are inert filenames. The test exercises the actual Home and
game-list paths, checks the saved layout remains unchanged, and does not
start a game or require a device.
