# Building and releases

See [DEVELOPMENT.md](DEVELOPMENT.md) for commit policy and
[ARCHITECTURE.md](ARCHITECTURE.md) for the repository/component map.

Use Linux with Git, Python 3.12 or newer, Make, a C/C++ compiler and Docker. A full cold build downloads a toolchain and large emulator sources; allow several hours and approximately 50 GB or more of free disk space. `JOBS=4` is the default; set it for the available CPU/RAM.

```sh
git submodule update --init --recursive
make prepare
make test
JOBS=4 make release
```

Host launcher checks also need `libdrm-dev`, `libfreetype-dev`, `libasound2-dev` and `zlib1g-dev`. CI compiles the launcher and runs the unequal-panel tests. The Docker builder installs the cross-build dependencies itself.

`build/source` is generated from the clean pinned submodules, `patches/` and `overlay/`. Original menu files are downloaded at the BananaFront commit in `sources.json`; each file and its license are checked against SHA-256 before integration. Kernel support comes from the ROCKNIX revision recorded in the board's `SOURCES` file. Emulator and graphics recipes pin their versions separately.

After changing patches or overlay files, run `make clean-source && make prepare`. This removes only the generated source tree. Keep authored changes in the port, not in `build/source` or the upstream submodules. A fresh build output is appropriate after changing package recipes or major source pins; Buildroot incremental builds do not automatically rebuild every changed package.

Build work, downloaded archives and the compiler cache live in `build/work`. Final assets live in `dist`. `make check` verifies the built GPT/FAT/squashfs contents, native executables, release source, emulator assets and unchanged OpenABL files. `make release` also collects Buildroot legal information and bundles corresponding sources. No ROMs, BIOS files, network passwords or local bring-up logs are packaged.

SquashFS must retain target ownership through Buildroot's fakeroot step. An
extracted tree on the host has host ownership; repacking it directly can turn
setuid BusyBox into a non-root program and prevent startup. The image checker
now rejects non-root ownership on privileged startup paths and setuid files.
Preserve service-specific owners when making a local complete image.

If a source archive exceeds the release asset limit, it is split into numbered `.part000`, `.part001`, … files. Verify their checksums, concatenate them in order with `cat ...part* > sources.tar.gz`, then extract the gzip tar.

## Automation

The **Checks** workflow runs on main pushes and pull requests: source reconstruction, real updater tests against file-backed slots, the upstream A/B regression tests, hardware-policy tests, launcher compilation and panel tests.

The migration branch's **Firmware** workflow is artifact-only. It runs
when the named integration branch is pushed, nightly on the default branch
if merged, or via **Run workflow** on a branch. It cannot publish tags or
write release assets. The build, image checks, tests, source collection and
checksums are retained together as the `duolite-firmware` Actions artifact
for seven days. Branch artifacts are for development verification only; they
do not change the handheld's public release feed. Any later trial publication
must use the exact independently checked artifact after real-device
acceptance, never a fresh tag build substituted after testing.

The shared donor is the project's RG DS v0.8.0.38 commit
`760dc2ac87b16a6bfc1c7bbf57b1f8f165b02a32`, not upstream main. The
Duo release and updater read `buildroot/board/duolite/RELEASE`; the raw
donor's top-level `VERSION` is retained as shared source metadata.

Source packaging collects the pinned GCC runtime and glibc sources from Bootlin, alongside its SDK configuration and the Buildroot license manifests.

## Updating upstream

Update a submodule deliberately, update its matching commit in `sources.json`, then rebase the patch series and regenerate the prepared tree. Do not follow a moving upstream branch at build time. Run tests, build the image and validate it on hardware before tagging a release. Pinned Actions commits are listed with their upstream release versions in the workflow files.
