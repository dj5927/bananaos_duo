# One-time exact alpha.2 trial publication
Source branch push `release/duolite-080-alpha2-ota-50941054996` is the explicit
trigger. Do not push during review. This branch does not match any firmware
build push filters and does not change the built commit or package.

The hosted read-only job allows only original GitHub build 50941054996 and
artifact ID 17501824637, 2,755,131,507 bytes, with its GitHub outer ZIP hash,
originating source commit, and three successful packaging/verification steps.
It independently hashes the OTA tar and the inner arm64 Image before looking
at declared values and compares both checksum inventories and the commit
manifest. The exact alpha.1 archive/boot verifier, PMF-only kernel source,
native rebuilt Image+same effective .config, correspondence, and file-backed
A/B/fault gates must succeed before publication job receives either pin.

The separate write job re-fetches the same immutable artifact and reproduces
both accepted pins. It creates a fresh prerelease draft, verifies every draft
upload's size, digest, state and exact public endpoint, creates a new exact
commit tag atomically without forcing, then publishes prerelease-only
(make_latest=false). It verifies every asset through the unauthenticated
release endpoint and hashes the served OTA and checksum file. The stable
latest release is not touched. No factory image is attached. If a run stops
mid-publication, it intentionally does not delete or overwrite an existing
draft or tag. Review its exact state before any release recovery.

Preflight:
```sh
python3 -B scripts/release-alpha2/acceptance.py --source-only
python3 -B -m unittest discover -s scripts/release-alpha2 -v
bash -n scripts/release-alpha2/fetch.sh scripts/release-alpha2/publish.sh
```
