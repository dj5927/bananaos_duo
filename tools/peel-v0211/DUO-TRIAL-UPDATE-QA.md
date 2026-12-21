# Prevent the RG DS Peel updater from reaching a future Duo package

The source archive verified by this directory pins
`standalone/update.py` (same file as the
[official v0.2.11 repository's test-device/update.py](https://github.com/ievy3/Peel-3DS/blob/v0.2.11/test-device/update.py))
at SHA-256 `47eceec329ce1aae5b46c1258fdd4aac4816025eb9146942dea40156fc30ca60`.
Its release selector picks `Peel-3DS-{tag}-BananaOS-aarch64.zip` by
release channel, version, asset name, uploaded state, recorded size and
digest shape. There is no Duo board or Adreno renderer qualification in
that filter. The [official release](https://github.com/ievy3/Peel-3DS/releases/tag/v0.2.11)
targets RG DS Plus and its stock firmware; signature correctness does
not change this mismatch.

## Future Duo package policy

- Before any discovery, release notes, update offer, backend invocation
  or download, a future Duo frontend must use `duo_update_policy.decide`
  with OS-provided board identity and the immutable trial-only profile.
  Do not call the official updater first or include its worker in the
  Duo app. A package candidate passed from any external source is denied
  even if it claims to be a signed Duo trial.
- Only an explicit **local UI action** with no candidate yields a fixed
  navigation destination, `bananaos.settings.updates.trial`. This is a
  screen locator, not an executable command, download URL or install
  action. The BananaOS system OTA updater remains the sole owner of
  actual trial selection and normal authenticity and integrity checks.
  Do not point the Duo app at an upstream release feed or reuse the
  official RG DS settings slot for releases.
- The future package assembler must check its own canonical inventory
  with `valid_bundle_inventory`. It refuses updater/external artifact
  roles, known updater components and generic upstream installer names
  including detached signatures, wrong profile packaging, traversal,
  duplicate paths and unknown roles. This is not a code audit for
  disguised binaries or an OTA signature check. The full artifact
  still needs qualification; this rule cannot be used to approve it.

## What this development change tests

```sh
python3 -B ./test-duo-update-policy.py "$official_peel_v0211_source_archive"
```

The test compiles only the **pure, pinned upstream selector** and its
constants (no updater import, network, authenticity verifier or
installer). A hypothetical newer `v0.2.12` RG DS asset with the genuine
naming pattern reaches that selector in a mocked Beta feed. The Duo
pre-route gate refuses the resulting candidate even when its external
metadata claims Duo/trial/signature. Downloader and launcher callbacks
do not run, and a disposable cache and save tree remain byte- and
mtime-identical. No HTTP requests or GitHub release downloads are made.
The unchanged upstream pure selector still chooses the expected Beta
and Stable releases. This development contract does not alter the
official RG DS updater, trust roots, signatures or authenticity checks,
live alpha.65, stock Citra, any firmware updater or a live OTA feed.
