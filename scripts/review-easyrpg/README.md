# Exact EasyRPG + compact menu package-only QA (not a firmware artifact)

Wait until baseline Actions 50960948317 succeeds, including its cache post
step. Root reviews these five executable/source files, then fast-forwards
the current `review/duolite-alpha3-artifact-only` branch onto exact combined
source ed73856b and this dedicated QA workflow. Existing stock firmware
workflow has push paths VERSION and its own workflow only; keep both
unchanged. Actions scope is read-only and emits only a job summary receipt.
This checkout does not restart the baseline or upload downloadable files.

Cold means a new Buildroot output directory with no source/object/install
stamps reused, restoring only existing source tar/zip downloads and ccache
on the same branch. Only the EasyRPG dependency closure is built. No Linux
kernel, complete firmware rootfs, factory image, update tar, tag or release
is built by the package-only trigger. The package target gets a scratch
Duo board fixture and the exact launch wrapper to exercise the prepared
stager. This is not the production rootfs.

The official [TestGame fixture source](https://github.com/EasyRPG/TestGame/tree/4bbedb73492c80b79d8290e0b06ea86875b0bdc8)
is fetched from codeload at that commit, verified against the prior exact
archive SHA-256 and excluded from all deliverables. QEMU uses isolated
save paths and the actual new target libraries, including the private SDL;
a host relocalization of the real wrapper substitutes only the dummy
video/audio side of its KMS handoff for the RESET fixture.

For eventual combined image acceptance, keep stock path-inventory policy
unchanged. Use this verified immutable dependency/owner inventory and
fresh candidate proof as input, compare against the actual accepted stock
rootfs, and explicitly review each added system dependency path. Require
both exact read-only version receipts, no SDK or TestGame in image, no MKXP,
Qt or experimental added runtime, and no volatile device opt-in marker
or commands in default startup. Package-only never proves that whole-image
inventory or image boot. An approved tester later may use a separate SD,
verify default has no runtime opt-in, set the approved temporary marker,
then prove upper DSI-1 orientation, lower DP-1 menu/touch, real game
controls/audio, pause/resume, reset, quit/forced exit and Home restoration.
Remove the marker and restart the UI; recheck normal mode. No physical
claim or public release until all user-agreed items pass.
