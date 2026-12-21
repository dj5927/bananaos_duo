# Official v0.2.11 unprotected homebrew proof boundary

The [official Peel source release](https://github.com/ievy3/Peel-3DS/releases/tag/v0.2.11)
owns a real, unprotected `probe.3dsx` display/input example. This is not
a dummy Libretro plugin. The archive's asset lock and the probe's
libctru/Newlib notices match; `standalone/probe.c` is the corresponding
maintainer source. The official asset is not repackaged on this branch.

Run `./check-official-homebrew.py "$official_peel_0211_source_archive"`.
The check is intentionally read-only, does not run the fixture, accept
a replacement runtime or content, or launch a device. It verifies
the official corresponding archive, the exact probe and origin record,
and the standard [devkitPro 3DSX structure](https://github.com/devkitPro/3dstools/blob/master/src/3dsxtool.cpp).
The pinned 110,820-byte file has SHA-256
`442646a802868217210ebda742e169501f24bf1259a264323ce5aea9d50dba28`.
Its relocations and segment lengths account for all bytes. It has no
extended header or appended filesystem in this specific probe.

The archive's v0.2.11 runtime is **r35net.1**, base commit
`249b6c58e719dddc5a4aad1b5d2d432047e42320`. Its fixed/dynamic build
and matching driver are an integrated upstream RG DS Plus Panfrost
release, pinned in `standalone/r35net/SHA256SUMS`. The published
`standalone/state/build-core.sh` uses the full libretro core path and
requires its mixed title/application interface. The corresponding
source does not identify a supported separately built v0.2.11
homebrew-only core for the Duo Lite's stock Adreno renderer. A new
validated implementation is needed; version, architecture and a
present library file alone do not prove compatibility.

The patched Duo front is available for guarded A73 linkage and the
separate synthetic GLES test, but no game-running entry is enabled.
Do not point it at stock Citra, the .10 runtime or the upstream RG DS
Mali package as a claimed v.11 Duo homebrew pass. There is no core,
probe binary, protected preparation tool, driver or release payload
to install from this check.

A later authorized run with an independently qualified unprotected
v0.2.11 Duo runtime would use only the exact probe above, confirm known
upper/lower visuals, relevant C-Stick and lower touch transitions, and
exit/restore. Loading the content alone, or a synthetic color test,
cannot substitute for these checks. Actual frontend/menu operation,
homebrew boot, physical Adreno output and OTA all remain unverified.
