# EasyCast Duo Lite: standalone package bring-up, no game launch

Source candidate derived from the [official GPL EasyCast v0.3.3 archive](https://github.com/artmanul7/easycast/releases/expanded_assets/v0.3.3),
SHA-256 `290194a5c07080b0c96b101b475ab784a2c816af8a51381142ad9b54fb2e24ee`.
Its archive CMake and Unix main SHA-256 are
`a57f9a7d0d5a871633f4c20f6151336c3a91df05c6e81a874b0b9be1ea878171` and
`3c958e7bbf9469c0a3bad24f6003fddc00408560a6c70fcad58784ca3473c147`.
Keep GPL and component notices/corresponding sources; no BIOS, flash, donor
binary or original runtime assets copied. The archived PNG/BIOS/etc. resource
tree is not preapproved for any future distribution.

## Concrete package-only route

1. Verify and apply `0001-easycast-duolite-package-probe.patch` to a
   disposable extraction of that official archive. Preserve upstream code
   paths unless explicit Duo package QA is selected. This first route
   returns before upstream config, SDL, input, Vulkan or ROM startup.
   The only success argument is `--duo-package-probe`; no other arguments,
   environment flags, marker or owned FD can unblock a game in this target.
2. Prepare a dedicated ARM64 Duo SDK (Bootlin GCC 14.3, CMake >=3.22.1
   and exact stock sysroot). Stage SDL2 >=2.0.18, ALSA, curl, zlib and stock
   Vulkan loader/Freedreno; vendored glslang and archive dependencies stay
   at the exact official source versions, not system x86 paths.
   `EASYCAST_DUO_PACKAGE_QA=1 sh configure-isolated.sh /archive/source /new/output /sdk/host /sdk/host/.../sysroot`
   requires the exact target/SDK; then in a separate suitable builder
   compile only the standalone target. The patched CMake requires staged
   SDL2 (no fallback bundled SDL), ALSA, Vulkan-only, cross AArch64, Linux;
   `LIBRETRO` or legacy direct DRM cannot be used. Qt is not a dependency.
3. Verify exact ELF needed libraries/GLIBC on the released stock runtime.
   On isolated ARM64 QEMU, require the ROM-free package marker and exit 78
   for ordinary args. Reject any unknown executable; no installation,
   menu registration or test-game download based on that proof.

## Real upper handoff still needed

Upstream `VulkanContext::init` first recreates an SDL Vulkan window then
possibly creates the RG DS direct presenter, and later skips the SDL surface
only for that route. A real future **separate** Duo branch must choose a
qualified presenter *before* SDL creates any KMS window, and own an existing
single DSI-1 lease from BananaUI. Do not let an init failure attempt GL,
SDL KMS, DRM master, other connectors, Mali or the stock libretro backend.
The previously verified [A1 VMU IPC](https://github.com/dj5927/bananaos_duo/commit/5b0662be53adee6254411d0d3a97ddca28f1c00e)
can publish at most 20 Hz only after the upper owner validates the
MSM lease/import/modifier and gives a separate lower VMU sink fd/token.
BananaUI retains DP-1, lower touch and Home.

The first practical hardware milestone is an actual asymmetric upper frame,
with Adreno import, color order, exactly-once rotation and fence/flip tested
with no lower screen side effects. Then use one licensed homebrew test and
isolated new config/data, never existing saves. Validate SDL physical
buttons, ALSA, lower VMU/touch and normal/cancel/Home. The fixture
`control-contract.h` parses exact existing BananaUI QUIT, MENU_TOGGLE and
TOGGLE_FPS safely (bounded split/coalesced packets). It does not open a FIFO
or affect gameplay, and is **not linked** into the candidate. Save/load and
reset are declined in this first fixture; old-save compatibility is not a
gate. The real qualified presenter/launcher still needs explicit control
and audio integration; this patch does not implement it or a gameplay route.

Verified: exact source apply check; 7 tests of the actual inserted CMake
policy in a small CMake fixture; host UBSan + AArch64 QEMU launch-entry and
control fixtures; legacy macro compilation reject; ARM game-argument
denial trace has no openat/ioctl. No full EasyCast binary, exact whole SDK
configuration, Vulkan, gameplay or physical display tested. Existing
alpha.3 artifact and stock routes are untouched.
