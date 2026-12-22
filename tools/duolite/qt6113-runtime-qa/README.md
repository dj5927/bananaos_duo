# Draft: internal package-only Qt 6.11.3 runtime QA

**Not triggered or installed.** This uses exactly the [reviewed source
commit 232860e8](https://github.com/dj5927/bananaos_duo/commit/232860e8adfcc3e77dfda7886c162dcc9974eb77)
as the firmware-side input. It never edits that checkout, changes A/B,
boots a firmware image, launches an emulator, or opens DRM/physical input.
Use only a disposable trusted runner; this is not a security sandbox for
untrusted programs or a reason to run vendor binaries.

## Requirements before opting in

- After separate approval, only `review/duolite-qt6113-runtime-qa`
  may place the draft at `.github/workflows/duolite-qt6113-runtime-qa.yml`.
  It is an exact branch + path push trigger, scoped to `dj5927/bananaos_duo`;
  no workflow_dispatch, default branch change, tags, OTA or release.
  Put the script files in `tools/duolite/qt6113-runtime-qa/`.
- Draft starts on standard Ubuntu 24.04 GitHub-hosted only. If disk is
  short, only the four known unnecessary system SDK directories of the
  verified disposable hosted VM can be removed. The package script
  rechecks **40 GiB free** after apt and before large downloads, or fails
  without starting the build; 60+ GiB is recommended. This is a budget,
  not a measurement. Use an approved larger GitHub-hosted runner if the
  standard runner cannot make the gate. See [GitHub hosted runner specs](https://docs.github.com/en/actions/reference/runners/github-hosted-runners).
- Ubuntu's official qemu-user-static, cross GCC/glibc for the **small host
  capability probe only**, and Buildroot host tools. No unknown CI cache,
  old Qt SDK, external apt source, local WSL, or vendor software is used.
  The script checks the QEMU binary is static. The package test itself
  uses the matching Duo SDK/toolchain and its target loader/libraries.
- [QEMU user-mode](https://qemu.readthedocs.io/en/v9.0.4/user/main.html)
  translates system calls to the host kernel; a package install does not
  grant host socket rights. The first 10-second AArch64 probe requires
  AF_UNIX bind/listen/socketpair, memfd and SCM_RIGHTS end-to-end. Failure
  here blocks before the Qt download/build. It diagnoses runner capability
  separately from a missing Qt QPA or Weston failure. An actual pass on a
  new hosted runner has not been observed.

## Bounded build and runtime evidence

1. Weak or hanging network: apt HTTP timeout/retries, Git minimum throughput
   and 25-minute source preparation; 10-minute metadata preparation;
   package-only make capped at 235 minutes with a kill deadline. Do not
   substitute a mirror with an unverified payload or disable hashes/TLS.
2. Build literal make targets `qt6base qt6wayland weston` only (including
   package-implied matching Qt 6.11.3 host tools); add `host-qt6tools` only
   when checked. Save planner, Kconfig, SDK/QPA and ELF evidence. Height
   and widget pixel checks are for client-local readback. The optional
   reported byte count is the uncompressed package-only staging tree,
   not the final compressed rootfs/A-B overhead.
3. A fresh throwaway chroot uses a non-root UID, no /dev or /proc passthrough
   and no DRM or input node; only null/zero/urandom are available from
   the host. Weston headless/pixman and kiosk get a unique 0700 runtime
   directory, no global compositor config and a max 60-second lifetime.
   The Qt probe uses the exact target plugin, named Wayland socket, no
   fallback, 20 seconds max, and confirms Qt plugin load log, actual
   xdg_surface configure and all 48 QWidget pixels (moc/rcc included).
   These are not proof of KMS, compositor screenshot, Adreno scanout,
   lower touch, user game, audio, controller, or HOME recovery.
4. Preserve **logs only**, never publish or attach package executables or
   rootfs. The private QA job has only contents read and no release step.
   This does not authorize a public release, change the user's all-before-public
   condition, or merge the independent 6.12.1 watcher/app work.

## Checks completed without hosted work

- AArch64 socket preflight built from source with existing scratch Bootlin
  SDK. It starts under QEMU but the current local helper kernel returns
  EPERM on the first AF_UNIX socket syscall. No socket capability is inferred
  for a different hosted runner from this denial.
- Both runner entrypoints deny absent explicit opt-in; Bash syntax and
  proposed YAML shape checked (single exact branch/path, read-only permissions, exact pin).
- No apt install, package download or Qt compile, chroot setup, hosted job,
  remote push or GitHub action was launched while writing this draft.
