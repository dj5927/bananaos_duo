# Peel 3DS on Duo Lite: Adreno bring-up (source only)

This is an experimental component, **not** a Peel app or a firmware update.
It does not replace Citra, change the OTA channel, alter saves, or support Duo Lite Plus.

## Verified inputs

- Target base: [BananaOS Duo Lite alpha.63](https://github.com/dj5927/bananaos_duo/releases/tag/v0.1.0-alpha.63).
- Peel base: [v0.2.10 release and exact corresponding source](https://github.com/ievy3/Peel-3DS/releases/tag/v0.2.10). Source SHA-256: `5a3d09b866f3db5ff977f45cba433994964ba39c40b3e7e1dc040b5208bad4e7`. The current development branch was consulted for documentation; its runtime is not used.
- Board descriptors: top DSI-1, 270° clockwise, effective 1920×1080; bottom DP-1, unrotated, 1280×960. Bottom touch is `4c80000.i2c`; the other touchscreen must not feed the guest lower screen.
- Peel draws both guest screens into one FBO. Its current scanout expects a common destination size and a DRM plane with reflect-y. Copying its ARM64 executable and private Panfrost driver does not resolve either assumption.

## Components

- `duo_blit` is a GLES3 pass that crops the guest atlas separately into two panel-sized targets, rotates only the top target and letterboxes without stretching. The inverse geometry is reusable for touch. The presenter owns the GLES context; production will need explicit producer/consumer synchronization.
- `peel-adreno-env.sh` is a board-gated adapter for later integration. It removes the app's Panfrost library directory and board-specific variables without replacing system Mesa, keeps Peel core shader lookahead and shared-context async compilation (mode 2 waits rather than skipping draws), honors explicit opt-outs, and uses a separate Mesa driver cache. The accompanying Peel core patch also isolates compiled GL programs while preserving transferable raw shader data. It is not wired into the stock launcher.
- `probe_adreno` checks both connector modes, actual Adreno 610 GLES, a shader linked in a shared EGL context, and per-panel GBM/dma-buf FBO draws. It does **not** acquire DRM master, commit a modeset or display test frames. It does not test real game shader timing.
- In the source, `PEEL_GL_SHADER_AHEAD` and `AZAHAR_GL_ASYNC_SHADERS` are implemented by the Peel OpenGL core; they are not a Vulkan dependency. Mesa patches to Panfrost buffer allocation, job overlap, fences and index-range reuse are separate. Do not carry those patches or compiled Mali shader binaries over to Freedreno. Preserve native Mesa shader disk caching and measure first and second visits separately.

The optional front touch patch applies after the official v0.2.10 play-card front patch. Copy duo_touch.h into the patched front directory. It uses the lower panel native dimensions only when the Duo environment is enabled, rejects touches in the bezel, and keeps the upstream menu-release touch guard. This still needs the production lower panel output to use the same aspect fit.

## Checks

On Ubuntu 24.04, with EGL/GLES/GBM/libdrm development packages installed for host and AArch64, run `bash test.sh /absolute/output-directory`. This exercises separate crops of a texture, corner colors after 270° rotation, black bars, two distinct panel aspect ratios, invalid inputs, shader program sharing between EGL contexts, and the environment adapter. An ARM64 device probe and a host/ARM64 GLES test executable are built separately. On Duo Lite, the probe takes the actual display card (typically `/dev/dri/card0`); run it with the system default library environment. It allocates scratch GPU buffers, runs a smoke draw and exits. No ROM, keys, NAND, or updater is needed.

Still required before a trial OTA: attach the two targets to the real Peel game and menu presenters with correct fence/flip lifetime, keep Citra available, route the lower touchscreen and F hotkeys (L1 load, L2 FPS, R1 save, R2 fast-forward), then verify the input-test homebrew and representative game warm/cold shader performance on physical hardware. Also check exit, lower-menu return, standby and save continuity. No physical device test or runtime package is claimed here.
