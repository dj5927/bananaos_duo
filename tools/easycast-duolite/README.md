# EasyCast native qualification for Retroid Pocket Duo Lite

Development-only preflight and layout reference. This does not run EasyCast,
take DRM ownership, install anything, enter OTA, or change the stock Flycast
route. It does not read or ship ROM, BIOS, save, cheat, shader-cache, firmware,
or vendor GPU data.

- Owned firmware base: `8276fb0caf3f8e19a5aa7bccd4183f92339c6db0`.
- Upstream: [EasyCast 0.3.3](https://github.com/artmanul7/easycast/releases/tag/v0.3.3),
  [GPL corresponding source](https://github.com/artmanul7/easycast/releases/expanded_assets/v0.3.3),
  SHA-256 `290194a5c07080b0c96b101b475ab784a2c816af8a51381142ad9b54fb2e24ee`.
- The old package named EasyCast 0.3.2 Duo refers to Anbernic RG DS Plus,
  not Retroid. The stock 0.3.3 launcher unloads Panfrost, loads Mali Kbase, checks
  /dev/mali0, and originally targets DSI-2. Never run it on Duo Lite or copy
  its libraries/config wholesale. The stock Duo image supplies a 64-bit
  Freedreno (Turnip Vulkan) ICD and system SDL2/EGL/GBM/DRM/Vulkan libraries.
  Stock Flycast is a different, unchanged libretro route.

`python3 preflight.py` checks CPU architecture, both firmware and DT board
identities, the shipped stock ARM64 libraries and exact local Turnip ICD, and
a unique connected same-card MSM DSI-1 + DP-1 pair in the expected native
modes. It reads sysfs only; it has no modprobe, shell-out, DRM open, ioctl,
game launch or equivalent operation. Exit 0 means *profile verified only* and
JSON always reports `launch_ready=false`. `--fixture-root` is offline. No
inherited GPU environment override is used. Do not wire it into a launcher or
read its output as a grant to access KMS.

`sh test-offline.sh` runs adversarial topology fixtures and builds a CPU-only
layout specification. The exact synthetic pixel tests assert the 4:3 top game
image fits without crop or warp, a single 270-degree presentation transform,
a nearest-neighbor integer-scaled 48x32 dedicated VMU grid on the bottom, and both framebuffer
row orders. The final shader/scanout will need to select the measured row order
for each connector; this is not a reorientation patch for the game itself.
If cross tools are present, the test also runs the same binary logic via
AArch64 QEMU. That proves the CPU algorithm, not physical display or Vulkan.

## Highest-value next hardware check before enabling standalone

On an explicitly authorized Duo Lite test session, use the stock native
menu release/restore flow (not the RetroArch-specific preload lease shim).
With a ROM-free pattern, query DRM format/modifier support and Turnip import
support on the same MSM device. Prove one matching GBM BO can be imported by
Vulkan, written with known colored corners, synchronized before a paired
KMS atomic test/commit, displayed upright on both actual connectors, and
released on exit so BananaOS returns. Exercise no module switch or imported
Mali runtime. Do not hard-code `card0` or infer displayed row order from memory
layout. Treat any mismatch as an experimental block with stock Flycast intact.

A successful one-frame qualification does not enable a release. Full standalone
build ABI, GPL source packaging, game/VMU/audio/input/hotkeys, lower touch,
frame pacing, timeout/driver error paths, resume/lid and cleanup still require
verification. Direct scanout/modifier results from EasyPSP or a GLES experiment
are not evidence that EasyCast's Vulkan import path works.

## Secondary staging: common-buffer and explicit-sync contract

Shipped EasyCast 0.3.3's `drm_presenter.h` opens card0, takes DRM master, and
allocates linear dumb BOs for its ABGR8888 DMA-BUF import. `duo_drm.h` selects
the other DSI connector, not the DP bottom panel. Its `adreno.cpp` is
Android-only; invoking it is not a substitute for Linux Turnip.

`shared_format.c` parses a bounded kernel `IN_FORMATS` blob and intersects the
two planes' explicit ABGR8888 modifiers; it never assumes linear is supported.
`native_caps.c` is an optional compiled diagnostic: it validates the native
Retroid board, pre-opened MSM primary/render FDs, supplied separate plane/CRTC
pairs, both IN/OUT fence properties, exact Turnip DRM device identity, 1-plane
DMA-BUF importable formats, and two-way semaphore SYNC_FD support. It refuses
to query if the launcher has not selected the exact stock Freedreno manifest.
It requests no DRM master, client caps, buffer allocation, queue submit, mode
set, commit, or flip. If a physical device exposes render and display as
different DRM devices, this check deliberately rejects it; do not assume PRIME
interop without a separate hardware qualification. It has no menu entry.

`fence_contract.c` is independent of DRM and Vulkan. The tests enforce that a
failed atomic request keeps both producer fences; a successful one releases
producer FDs and records the retirement fences for the **old** framebuffer;
failed semaphore import retains userspace ownership; missing or aliased
successful output quarantines the pair (no resubmit or reuse). An owner may
reinitialize only a new or fully settled pair, not an outstanding quarantine.
No real queue or display callback is called by these tests.

For a build host with libdrm and Vulkan development files, run
`sh test-native-contract.sh`. An isolated SDK can instead provide
`NATIVE_CFLAGS` and `NATIVE_LIBS`. This command only executes mocks and help/
denial modes. A program reporting common capabilities has not verified GBM BO
allocation, Vulkan memory import, submitted work, semaphore export, or paired
atomic test/presentation. The existing physical acceptance gate still applies.

## Third stage: import an unused GBM BO, without rendering or scanout

`offscreen_import.c` adds a private GBM-to-VkImage allocation/import helper;
there is no CLI/launcher entry. It takes an already qualified one-plane
ABGR8888 modifier, a borrowed GBM render-node object and a Vulkan device
created on that exact matching physical device. It rejects different DRM
render identities, fallback formats/modifiers, unexpected memory planes,
undersized or unbounded backing storage, and no common compatible memory
type. It verifies each returned GBM attribute independently before building
the explicit modifier and plane layout. It imports the DMA-BUF as dedicated
Vulkan image memory, binds at offset zero, and does not record or submit
any queue work. It has no KMS operation, including no AddFB, mode set,
commit or flip. It must not be called in the deployed launcher.

`sh test-offscreen-contract.sh` is separate from the query-only suite; use
a Linux glibc build host with GBM, libdrm and Vulkan development files.
It builds/links a metadata fixture that cannot allocate GPU resources and
a linker-isolated positive/failure-path mock. Wrong render node, rejected
GPU image/memory requests, bind failure after import, cleanup order and
single DMA FD ownership were tested with mocked OS/graphics operations.
The helper is not yet authorized for physical testing. Next, an owner can
authorize a ROM-free, no-KMS render-node-only allocation/import and export
one completion fence, before considering an actual paired presentation.

## Fourth stage: private off-screen producer SYNC_FD ownership

`queue_sync.c` is a private helper for a later authorized render-node-only
test. It accepts an already qualified device, externally synchronized queue,
and an optional pre-recorded command buffer. It records no commands itself
and uses no DRM/KMS. It submits the semaphore signal before requesting a
binary SYNC_FD export and tracks a separate completion fence; the caller may
receive one usable FD once. A Vulkan `-1` export is valid already-signaled
state but does not qualify as proof of a transferable FD. Pending work is
never destroyed, and any queue/device error quarantines resources. Only the
future owner may tear down the whole device after quarantine. No such owner
or graphics CLI is wired in.

The off-screen test script exercises this helper using only linker mocks
(including queue submit, Vulkan objects, and FD calls). A 0.3.3 integration
must substitute the Linux `EASYCAST_DRM_PRESENT` branch in
`source/core/rend/vulkan/vulkan_context.cpp`: the current
`EasycastDrmPresenter` is constructed at SDL surface creation, supplies the
three-image swapchain-equivalent array, provides ownership barriers around
each command buffer, and performs a blocking render-fence wait before legacy
presentation. Do not reuse that constructor or legacy present path on Duo.
The new helper alone does not implement composition, VMU, pacing, hotkeys,
or any supported emulator route.

References: [Vulkan SYNC_FD export](https://docs.vulkan.org/refpages/latest/refpages/source/VkSemaphoreGetFdInfoKHR.html)
and [Linux DMA-BUF](https://docs.kernel.org/driver-api/dma-buf.html).

The isolated C helpers expose C linkage to the future C++ EasyCast presenter.
`sh test-cpp-handoff.sh` links all four modules from a C++17 caller, exercising
only no-driver inputs. The as-built standalone emulator, game boot, real
Adreno images/fences and paired KMS output remain unverified.

## Fifth stage: wire the early gate into actual EasyCast 0.3.3 VulkanContext

`0001-v0.3.3-vulkan-context-duolite-route.patch` and
`easycast_native_duo_route.h` are a source-only upstream-seam adaptation,
not a complete or registered EasyCast build. They add the decision before
`SDL_WINDOW_VULKAN` is recreated in `VulkanContext::init` and prevent the
legacy `EasycastDrmPresenter` from being constructed on known Duo Lite
hardware. Native opt-in /`EASYCAST_DUOLITE_NATIVE=1` remains unavailable
until a qualified provider can supply the indexed imported buffers and
fences; it cannot silently enter the old Mali/DSI route. The firmware identity
comes from the board file or exact Device Tree token, not an environment
override. An ordinary SDL path and RG DS legacy `EASYCAST_SCREEN` selection
are unchanged. There is no edit to the stock BananaOS Flycast route.

`python3 verify_upstream_route.py /path/to/easycast-0.3.3-gpl-sources.tar.gz`
validates the archive and original renderer hashes, applies the patch with
zero fuzz to a temporary copy, then compiles the actual patched initialization
prefix with controlled SDL/constructor/logging stubs. This covers native
blocked on/off target, conflicting flags, previous top/bottom selection,
legacy SDL failures and ordinary SDL. To execute the same fixtures in QEMU:
`--cxx aarch64-linux-gnu-g++ --cxx-flag=-static --runner qemu-aarch64 --runner-arg=-cpu --runner-arg=cortex-a72`.
This is not a full upstream emulator build or a physical qualification.
The patch requires copying its new header to the same upstream renderer
directory before any future full-source compile. None of these files is wired
into the firmware package or a deployed launcher.

The audited 0.3.3 `VulkanContext::EndFrame` submits the optional overlay
command first, then the main command, on `graphicsQueue`, using the renderer's
already-reset `drawFences[currentImage]`. A later native provider can hand
that exact pair to `duo_queue_start_frame` without submitting either command
twice or creating a second fence for the slot. The helper never resets or
destroys a borrowed fence. The renderer must have waited for the previous
slot generation and must drain the export ticket before resetting the
fence again. Malformed or repeated command-buffer handles are rejected.
The mock verifies command order and the borrowed-fence ownership; this
call is deliberately not installed in the actual renderer yet.

The qualification tool and private importer share a query for the exact Vulkan
ABGR8888 modifier, image usage and DMA-BUF importability. The importer rechecks
the GBM file descriptor's actual render major/minor and returned image limits
before allocating a BO. Failure does not select another GPU or modifier.
This only qualifies advertised support, not real import/scanout or a release.

### Optional off-screen two-panel proof

Build the existing diagnostic with `-DDUO_WITH_OFFSCREEN_IMPORT`, adding
`offscreen_import.c`, `offscreen_pair.c` and libgbm to the native_caps link.
`sh test-offscreen-pair.sh` compiles that executable and runs host-only mocks;
it never opens a GPU or display. On a verified Duo Lite session only, an
explicit `--check-offscreen-buffers PRIMARY_FD RENDER_FD TOP_PLANE TOP_CRTC BOTTOM_PLANE BOTTOM_CRTC 0xMODIFIER`
can use the stock display owner's already authorized descriptors and one exact
modifier printed by `--query-borrowed-fds`. The caller must already supply both
active panels. No standalone display session or fallback is attempted.

The tool binds both 1080x1920 and 1280x960 GBM BOs concurrently on the matched
Turnip device, then destroys them in reverse order even if the second fails.
It does not write a display, modeset, create a lease, submit a queue, read game
files, or install anything. It temporarily allocates GPU memory, so it is an
explicit diagnostic, not part of read-only query mode or the stock launcher.
Success proves import/binding for those buffers only, not scanout or gameplay.

### Stock owner boundary (alpha.65)

The fork pins BananaLinux `54123092f4cb8195d01b82ad12c880d35de059d0` plus
`patches/0001-duo-lite.patch`. In the pinned `ui/src/kms.cpp`,
`Display::open` opens the owning KMS FD with `O_CLOEXEC`. The Duo configuration
names DSI-1 and DP-1 separately. The owner maintains both display routes in
its private `Display` state but does not keep a DRM render-node FD. A normal
`Display::lease(int)` gives the child only one connector/CRTC/primary-plane
set (optionally an overlay); the Duo `ui/src/main.cpp` patch leases screen 0.
Its inherited `BANANA_DRM_LEASE_FD` is **not** a two-panel owner handoff.
The non-panel launch closes the display object before starting the game.

`owner_bridge.c` is an inactive integration contract, not a menu feature.
With `DUO_IN_PROCESS_OWNER` and `DUO_WITH_OFFSCREEN_IMPORT`, the qualifier
has no CLI entry and is called synchronously within an already-authorized
owner with both verified display routes and an already-open render FD.
Only a quiescent, unleased snapshot with existing close-on-exec on both FDs
reaches the existing physical-panel/MSM/Turnip qualifier. The bridge does not
open, duplicate, transmit, or close the owner's descriptors, does not parse
an environment lease, and never acquires master or a DRM lease.

Stock alpha.65 has no entry point providing this snapshot or holding the
required render FD, so this contract stays inactive there. Do not unseal the
UI's primary FD or convert the one-panel game lease. A future trusted owner
integration must supply both FDs and current plane/CRTC IDs within its normal
display transition guard. Link this only into that owner, not its game launcher.
`sh test-owner-bridge.sh` verifies the boundary with pipe FDs and mocks off-device.

### Opt-in UI owner hook dry run

`0002-opt-in-ui-owner-trial.patch` is an **unapplied** development patch for
`ui/src/kms.cpp` and `ui/src/kms.h`, after the pinned upstream source has the
normal Duo patch applied. It has no caller, menu entry, service, or package.
Without `BANANA_DUO_EASYCAST_OWNER_TRIAL` the stock Display exposes no trial
method. The optional method also requires an explicit true opt-in from trusted
UI code and an already-owned valid render FD; there is no FD environment option.

The hook uses read-only KMS plane queries with the owner's existing settings.
Both planes must currently be primary, attached to the right CRTC, and showing
that CRTC's last settled owner framebuffer. No eligible plane is substituted for
a current one, and failure to see a primary plane does not set client caps.
The existing qualifier also rejects missing fence properties rather than
changing the owner's client caps to make atomic-only properties visible.
Pending flips, any leased panel, a missing FD, or close-on-exec disabled stop
before KMS plane reads. No device open, descriptor transfer, lease creation,
modeset, or scanout is added. Existing Flycast and the game lease are unchanged.

For a separate test build only, apply the patch after `patches/0001-duo-lite.patch`.
Compile the patched UI with `BANANA_DUO_EASYCAST_OWNER_TRIAL`, and add this
folder to its include path. Build `native_caps.c` as C with
`DUO_IN_PROCESS_OWNER` and `DUO_WITH_OFFSCREEN_IMPORT`; also link
`shared_format.c offscreen_import.c offscreen_pair.c owner_bridge.c ui_owner_hook.c`
with libdrm, libvulkan and libgbm from its Linux SDK. The existing owner must
supply the already-authorized FD and the fixed stock Turnip ICD at session entry;
this patch does not add either to alpha.65. Only then can the trusted owner call
`Display::easyCastOffscreenTrial(renderFd, modifier, true)` while quiescent.

`test-ui-owner-hook.sh /local/path/to/BananaLinux.git` reconstructs the patched
KMS after checking the pinned commit and compiles both default and opt-in builds.
The synthetic fixture must not be mistaken for testing either screen on hardware.

### Composed owner test and next device evidence

Run `sh test-ui-owner-cohort.sh --synthetic-only /local/path/to/BananaLinux.git`.
This explicit developer test reconstructs the pinned KMS under a temporary
directory, then checks the real patched Display method through the two read-only
plane matches, the actual owner bridge, and the qualifier boundary. Pipes
represent pre-opened descriptor lifetimes, and fixture functions replace KMS
reads and the final hardware qualifier. It neither claims Vulkan import nor
contains an installation action. The fixture peer is injected only into the
disposable copy, not the UI patch. Build with a C11/C++17 toolchain and libdrm;
use `CC`, `CXX`, `NATIVE_CFLAGS`, `NATIVE_LIBS`, and optionally an executable
`UI_TEST_RUNNER` to cross-compile and run the fixture under an emulator.

Stock alpha.65's UI session has its original primary descriptor, but does not
supply a same-process render descriptor or a fixed Turnip ICD for this trial.
The game launcher inherits a probe-ineligible one-panel lease, not the UI's
primary. A future authorized developer build can register a manual diagnostic
callback running **on the current UI owner thread**. It should show
`not available: owner has no eligible render FD` unless its renderer has already
provided an authorized, matching, close-on-exec render FD. It must not obtain
an FD via environment, command-line number, IPC or a game lease, change process
privileges, acquire a lease, or open a device in the diagnostic. After the owner
is idle and both panels are unleased, only the explicit trial may call the
opt-in Display method, passing a known common modifier and fixed stock Turnip
ICD selected before Vulkan initialization. Do not install a privileged launcher.

Example expected **device evidence** (not recorded): both verified panel routes,
one exact modifier, both native-sized images bound and released, and a diagnostic
line reporting no queue submission or scanout. Example of the successful log:
```text
off-screen import bound both panels: modifier=0x<qualified> top=1080x1920 pitch=<n> bottom=1280x960 pitch=<n>
off-screen only: both imports released; no queue submission or scanout
```
If ownership, fence properties,
render identity, or either import fails, the trial stops; the regular launcher
should stay active and retain ownership. No hardware test or OTA is part of this
source package.
