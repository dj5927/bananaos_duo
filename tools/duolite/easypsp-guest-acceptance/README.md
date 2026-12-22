# EasyPSP Duo Lite: source-only playable acceptance kit

This is a test fixture, **not** an EasyPSP install script or feature enablement. No binary,
Cube ELF, EBOOT, screenshots, ROMs, keys or bundled SDK in this kit.

## Reproduce the cloud evidence

* PPSSPP base tag [v2.0.1](https://github.com/hrydgard/ppsspp/releases/tag/v2.0.1)
  resolves to commit `267700baf996270cbc17dc8df31d6f817f6a25b2`. EasyPSP [v0.0.5](https://github.com/artmanul7/easypsp/releases/tag/v0.0.5) is
  `eb88ca9615a9cc9a2692dc9ef70681592031cfd3` (GPL source archive SHA256
  `765326a78fd4632bb141cd008f06c0f8ec9336eea7c9198d1ecaa953ccd4ca06`).
  The retained ARM test uses [BananaLinux .32 corresponding source](https://github.com/dj5927/BananaLinux/releases/tag/v0.8.0.32) archive SHA256
  `1b117644369e3db61c1c6b32b354bb611440e34abf975d91328516b88f91dfcb`
  plus existing ARM objects and the headless-only cast fixes. The RG DS binary and legacy
  Mali supervisor are **not** a Duo SDK or runtime. These checksums establish observed
  identity, not detached signatures or permission to redistribute the provider's files.
  GitHub reports the PPSSPP annotated tag/commit and EasyPSP tagged commit unsigned.
* Provider [Cube test program](https://www.ppsspp.org/legacybuilds/#cube-test-program)
  links [cube.elf](https://www.ppsspp.org/files/cube.elf): observed SHA256
  `15fa6f30d2fdc70a67b1cae646f82e6a4187d473ca4882c4631dc5b3fb43fc1d`.
  Fetch from that publisher in isolated QA, verify it is ELF32 LE PSP/MIPS and exact
  observed bytes; fail a differing digest pending review. Standalone fixture is CPU
  framebuffer + input; this vendor cube separately exercises real guest GE geometry.
* Use a disposable directory and HOME/config/data/cache/memstick in it. A matching
  PPSSPPHeadless 2.0.1 + software renderer (for the retained ARM lab, stock alpha.1
  glibc, SDL 3.4.22, SDL_ttf 3.2.2, QEMU Cortex-A72; ARM executable SHA256
  `fa4dce17d56b6b117d79a2e815053da73ebe78d3ebc6dbd178b70ec1116926f1`)
  used the following parameters. Use absolute paths to the inputs and output.
  `timeout` is in addition to the emulator deadlines. Exit 0 with emulated
  timeout is expected for the endless Cube and is **not** guest exit proof.

```sh
timeout 15 "$PPSSPP_HEADLESS" --memstick="$PRIVATE/memstick" --graphics=software \
  --timeout-emulated=3 --timeout-wall=8 \
  "--screenshot-at=0.75:$PRIVATE/075.png,2.25:$PRIVATE/225.png" "$PRIVATE/cube.elf"
python3 check-cube-frames.py "$PRIVATE/075.png" "$PRIVATE/225.png"
```

The separate frame check requires Python 3 and Pillow, returns 0 for two nonblank,
different active rasters, 1 for invalid/missing/blank/static images, 2 for usage errors.
Actual recorded ARM output: 384/208 distinct RGB colors, 35,811/130,560 changed
active pixels. No inference about SDL/KMS/Turnip display, local pad, sound, or fps.

For the original input witness:
```sh
build=$(mktemp -d)
trap 'rm -rf -- "$build"' EXIT
cc -std=c11 -Wall -Wextra -Werror -fsanitize=undefined -O2 pattern-test.c -o "$build/pattern-test"
"$build/pattern-test"
```
The same test passed statically linked AArch64 using the Duo ARMv8-A/A73 SDK and
Cortex-A72 user QEMU. On a separate host with [PSPDEV release v20261203](https://github.com/pspdev/pspdev/releases/tag/v20261203) already present
(commit `99dee465c534679f16cc7e0d9fc6a5b92d759d7d`), use `make clean && make`
in a disposable copy of this directory to produce EBOOT.PBP. Record tool/outputs
and verify that this new guest boots before device use. PSPDEV was not installed
in this cloud lab; neither PSP EBOOT build nor PSP guest run of this fixture is
claimed. No built artifact belongs in the release or in source control.

## Strict acceptance order on a real Duo Lite

| Gate | Required receipt (a prior failure stops later gates) |
|---|---|
| Source/build | Rebuild native EasyPSP from pinned corresponding sources for the **exact test firmware** with its own SDK, matching Vulkan loader, Freedreno Turnip, SDL3/SDL_ttf, notices and associated build manifests. Existing standalone/top experimental binary is alpha.1-derived, not alpha.3 proof. Baseline source with alpha.3 head `5c02e3e424d928e505e6f3c35af9b9bb376fa87f` routes PSP to libretro (do not modify production) and published `657f4d5fdc0d6b060dbed4ba570a331b90d15519` source diagnoses *import only*. |
| Admission | Explicit opt-in on a temporary QA image/entry, no stock registry replacement; use BananaUI owner-granted single upper-screen lease only. Reject absent/wrong/stale descriptor, non-Duo build/platform, non-Adreno/Turnip, wrong connector/geometry and lower-panel resources before child start. Pair the approved lease objects on physical DSI-1 (1080×1920, 270° exactly once) with the same kernel DRM render-node family and validated device identity. No acquiring DRM master, blind card open, AUX/Mali path, or raw SSH start. Leave release/default behavior and older saves alone. |
| Import then visible ROM-free flip | Complete the existing ABGR8888 + LINEAR import check in the genuine leased context. On real hardware separately verify submitted pixels, fence/object cleanup, actual oriented upper-panel flips and lower BananaUI still live; import alone cannot substitute for observing flips. Include a cancel and failed-child teardown proving owner lease release and front restoration. |
| Legal guest / Vulkan | Run provider Cube with the SDL **native** binary and positive Vulkan renderer/Adreno receipt (not fallback). Identify upper-panel cube motion/placement with two distinct frames, lower panel unchanged; do not infer this from cloud captures or a splash. Use a per-session temporary config and memstick path (`--config=<path>`, `--memstick=<dir>` verified in the pinned parser), HOME/XDG private directories; no copying/syncing old saves. |
| Real PSP input | Run the fresh original EBOOT. Visually confirm red short wide top-left, green tall top-right, blue bottom-left, yellow wide bottom-right. Bead and binary row advance; pad Up, Right, Down, Left, Cross, Circle brighten center cells left-to-right only while held, analog dot traverses box. Held Cross increments orange binary edge counter once until release and re-press. No guest key handles F/Home. |
| F / B / exit | First implement/review a native Duo bridge: existing BananaUI FIFO and the shell’s menu/quit markers are not connected, and the donor supervisor invokes Mali. Use per-session private IPC, explicit acknowledged pause and resume (not blind duplicate toggles); F opens actual lower emulator menu, frame counter frozen across observation; B resumes the same guest, counter advances, next tap produces exactly one edge. F→cancel→resume, F→quit→Home (both displays), and two consecutive native launches. Explicit input-grab release, no stale overlay/frame/IPC; timeout/early child crash unwind to front. Keep guest and host teardown evidence distinct. |
| Device-only outcomes | Actual screen orientation/refresh, real buttons/axes, audio, suspend/wake, latency, crash restore and lower/upper cross-effects require physical verification. This fixture intentionally emits no audio and tests neither retail compatibility nor saved-state migration. Add a separate approved sound fixture if audio is evaluated. |

Do not arm the retained `run-easypsp-duolite --game-test` launcher: it deliberately
returns 78 for game tests. A real bridge and an independently qualified target binary
are required first. An import pass or a version string never counts as playable.
