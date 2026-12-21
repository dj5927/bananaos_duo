# Duo Lite PSP dual-panel capability preflight

This is optional, query-only evidence for future EasyPSP development. It is not installed by the firmware and is not a replacement PSP launcher. Default PSP remains PPSSPP libretro. The probe accepts no game files. There is no lease request, framebuffer allocation, buffer import, modeset, or GPU submission. The KMS descriptor is opened read-only; one descriptor-local flag exposes universal planes for enumeration. The Vulkan loader creates only an instance and queries advertised properties for the requested render node.

## Repeat the software fixture

On a Linux build host with a C compiler and libdrm/Vulkan development headers installed, run:

```sh
cc -std=c11 -O2 -Wall -Wextra -Werror duolite-psp-cohort-probe.c \
  $(pkg-config --cflags --libs libdrm vulkan) -o probe-host
./probe-host --self-test
```

The fixture must print `PASS dual-cohort topology/format fixture (not hardware)`. The same source was built for AArch64 (`-march=armv8-a -mtune=cortex-a73`) and passed that fixture in QEMU using the stock Duo Lite userspace, including explicit opt-in and missing-node fallback. The separately staged executable is not included here.

## One optional handheld run (after approval)

With both panels already on in the BananaOS Home screen, use the known Duo Lite MSM card node and matching Qualcomm render node. Do not guess device numbers, unlock more permissions, change the graphics driver, or turn Home off. If either node is unknown or unreadable, stop and keep the fallback. Run only the pre-verified ARM64 probe:

```sh
./probe-a73 --probe-only "$CARD_NODE" "$RENDER_NODE"
```

Use absolute `/dev/dri/cardN` and `/dev/dri/renderDN` node names. Return the three printed lines, or the one-line fallback. Execution requires neither a ROM nor a restart.

An **example** capability-pass output (the active IDs and upper current rotation mask can differ):

```text
connector=DSI-1 mode=1080x1920 crtc=11 plane=33 current_rotation_mask=1 rot270=advertised linear_abgr=advertised vulkan_import=advertised-only
connector=DP-1 mode=1280x960 crtc=22 plane=44 current_rotation_mask=1 linear_xrgb=advertised vulkan_import=not-requested cpu_canvas=required
cohort=advertised-only lease=not-requested scanout=unverified touch=untested fallback=ppsspp-libretro
```

Exit status **0** is advertised capability only. If nodes are missing, the exact line is `candidate=no reason=missing-drm-nodes fallback=ppsspp-libretro` and the status is **3**. Status **4** gives the connector evidence ending `cohort=not-confirmed lease=not-requested scanout=unverified touch=untested fallback=ppsspp-libretro`. Status **2** means the invocation was not the explicit probe form. None of these changes the PSP route.

## Remaining real-render checks

Verify the selected card/render pair belongs to the intended GPU/display path and confirm real image import reports the expected format, stride/offset, memory type and ownership. Then, only in separately authorized work, exercise an exclusive temporary two-panel route with an asymmetric synthetic image: test the actual atomic presentation path, upper 270° orientation, lower touch mapping, a partial-failure rollback, and restoration to Home on both normal and interrupted exit. Validate suspend/resume and performance after that. Do not register the standalone default or publish an OTA based on this probe.
