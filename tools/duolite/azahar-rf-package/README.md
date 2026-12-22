# Azahar RF standalone source package (Duo Lite QA)

This adds a disabled-by-default Buildroot package for RF at
`b36570a5ad88ab60a60714a3f1634e0df85a6371`, with Git submodules, matched SDK
Qt modules and one exact-apply compiler compatibility patch from Duo Lite
ROCKNIX. It installs the frontend and a guarded QA launcher only when
selected. No emulator binary, game, firmware or external runtime files are
included. Review bundled dependency licenses and corresponding sources
before distributing a binary.

This is a Vulkan + Qt/Wayland baseline. Citra and the stock display session
are unchanged. It leaves out the ROCKNIX NCE runner, performance patches,
GLES/OpenGL and the FPS overlay. Actual presentation still needs a suitable
Wayland compositor and WSI-enabled loader/ICD. Do not use the stock Ports
wrapper for this test; no system-wide compositor or Home tile is added.

## Package-only check

Run `make prepare` in a disposable source checkout. Prepare the matched
host/target Qt SDK with Widgets, Concurrent, DBus, Multimedia, private GUI
headers and Wayland QPA. The 6.12.1 common SDK is a separate candidate.
Append `tools/duolite/azahar-rf-package/config.fragment` to the QA
defconfig, regenerate defconfig, and check `BR2_PACKAGE_AZAHAR_RF=y`.
Use `make -C /absolute/qa-buildroot O=/absolute/qa-output azahar-rf`
rather than a full image build. Check the output with readelf.

For a first no-ROM run in a disposable runtime, start a private Wayland
session explicitly (not the live BananaUI display) and run:

```sh
qa_state="$(mktemp -d)"
DUO_AZAHAR_RF_QA=1 DUO_RF_QA_STATE="$qa_state" \
    /usr/libexec/banana/run-azahar-rf-qa
```

The launcher validates the provided Wayland socket and rejects inherited
display leases and connected Wayland descriptors. It does not start or stop
display services and gives each run new config, cache and state directories.

```sh
python3 tools/duolite/azahar-rf-package/test-launch.py
```

Validated: disabled stock and enabled QA Kconfig, package metadata, exact
patch application and mock launch paths. Actual RF compilation, private
Wayland startup, physical panels, lower touch, menu return and gameplay
are separate gates. Keep this draft opt-in until these are established.
