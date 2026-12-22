# Duo Lite N64 scene-pacing diagnostic (review only)

This is opt-in instrumentation for the **native Mupen64Plus-Next** route,
not a speed fix or a firmware release. The same intermittent stutter was
reported at 1× and 3×. The trace separates first-use graphics work, framebuffer
readback, display submission and audio pacing without changing the game's
resolution, video sync, renderer, core options or controller configuration.
Other cores and the standalone RetroArch menu do not consume the marker.

## What is known, and what is not

- This tree's RetroArch is v1.22.2 and Mupen64Plus-Next is pinned to
  `12edd2c74a517ff86dfa8cfc71ad75e4c10486d5` with GLES3. The upstream
  Mupen “Cache GPU Shaders” option is not exposed in this GLES build.
  Do not add a hidden options-file entry or enable the cache globally.
- Mesa's independent GLES shader cache is supported. Actual cache hits,
  creation on the SD, and their connection to the reported stutter still
  need measurement. A cached Mesa variant does not guarantee that the
  frontend skips GL shader generation, status checks, or program linking.
- Slow GLES/DRM spans can make ALSA underruns happen downstream. Several
  events can overlap. The report does not infer a cause or add nested times.

## Run only on a future diagnostic build

The existing alpha.2 OTA does **not** include this branch. A normal launch
does not enable logging. On a build from this branch, these commands
arm exactly the next native N64 launch of the pinned Mupen core:

```sh
printf '%s\n' stock > /run/banana/n64-scene-next
```

Set the same resolution, core, save/checkpoint, scene route and settings
for all runs. Enter the same scene twice within that process. After
clean exit copy `/run/banana/n64-scene.log` and, if available, the
session stderr showing Mesa statistics. Do not share any unrelated
paths or ROM names that may appear in ordinary stderr. Preserve the
timing log before another diagnostic launch or reboot.

For an independent disk-cache comparison, use:

```sh
printf '%s\n' coldwarm > /run/banana/n64-scene-next
```

Use only the separate `/data/home/.cache/banana-n64-pace-trial` directory.
If it already exists, rename that **trial** directory before the first
cold sample; never delete or rename the regular game cache or saves.
Run the same scene twice, quit cleanly, rearm `coldwarm`, and repeat
without renaming the trial directory. If it can't be prepared, the
launcher starts the game without tracing, rather than accidentally
measuring the regular cache as cold/warm. To disarm before launching,
remove just `/run/banana/n64-scene-next`.

```sh
python3 tools/duolite-n64-pacing-report.py YOUR_SAVED_TRACE
```

The timing log contains monotonic microseconds, event names, elapsed
times and numeric status only. It caps output at 384 rows per instrumented
translation unit, writes to the existing tmpfs, and logs only measured
spans above their thresholds. File open/write overhead exists on an
armed run; reproduce the symptom with the same settings before comparing.

Potential discriminators, not diagnoses:
- Long combiner/GL status/link on first encounter, absent on repeat:
  supports dynamic shader or link work.
- Repeated color/depth readback spans without shader spans: narrows to
  framebuffer readback.
- ALSA error `-32` appearing after long GL spans: may be a consequence;
  long ALSA before a late video span merits separate playback analysis.
- Display waits with ordinary core timings: narrows to GPU submission
  or presentation. It does not by itself prove a display bug.

## Review checks

`python3 tests/test-n64-scene-pacing.py` tests the real launcher with
a fake emulator in a private temporary directory, plus host C/C++ logger
smokes. Set `DUOLITE_N64_A73_CC` and `DUOLITE_N64_A73_RUNNER` to include
the same logger test on AArch64. Clean/warm prepare and the six changed
RetroArch and Mupen source files were checked separately with the
Cortex-A73 SDK. No full firmware image, physical device, ROM or hardware
timing was used in these checks.
