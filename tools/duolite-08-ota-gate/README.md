# Duo Lite 0.8 trial OTA preflight

This is a release-candidate rejection gate, not an OTA, firmware builder or
permission to install. It reads local archives and an exact release manifest.
It never touches a device, partition, updater state or GitHub release.

```sh
python3 -B tools/duolite-08-ota-gate/check-duolite08-update.py \
  --stock /path/to/published-alpha65.update.tar \
  --candidate /path/to/duo08.update.tar --manifest /path/to/release-manifest.json \
  --version <0.8.x-trial-version> --port-commit <reviewed-duo-source-commit> \
  --frontend-sha256 <digest-from-independently-tested-build> \
  --unsquashfs /path/to/unsquashfs
```

It rejects an incorrect board, donor, port source, version, archive structure,
component checksum or manifest; the selected Duo kernel and device tree must
be byte-identical to published alpha.65. The rootfs must report Duo Lite and
the actual candidate version, use the independently accepted ARM64 frontend
rather than stock UI or a post-hoc rename, and include its ALSA and display
inputs. The preserved .65 update is referenced by SHA-256, never rewritten.

`python3 -B tools/duolite-08-ota-gate/test_gate.py` tests the positive tar
case and rejection of old pins, other boards, bad hashes and unexpected files.
The optional pre-existing local alpha.65 archive test rejects it as a new
0.8 candidate while confirming the actual published payload.

A pass is not release signoff. Also require the native image/ownership check,
matching source archive, trusted ARM64 runtime/menus tests, adversarial offline
A/B transaction and rollback, and actual target boot and physical interaction
results. Without those, keep the existing release/feed intact.
