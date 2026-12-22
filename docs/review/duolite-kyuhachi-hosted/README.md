# Proposal: native Kyuhachi hosted package lane
Not run or pushed. No firmware/OTA, physical system access, GPU authority,
additional privilege, copyrighted BIOS/ROM, or files from a user's SD card.

Exact alpha.3 parent is 2cabe0cdd7d4c7372960a8542e97284b9feccabb.
BananaLinux gitlink 760dc2ac87b16a6bfc1c7bbf57b1f8f165b02a32; Buildroot
679b9ead7620bbf193620d1ebf56f53c1764d37a. Official pinned wrapper prepare
checks both gitlinks and BananaFront pinned hashes. Source review
42db413a18aa86411335dd721ba3593e4a99204d, tree
d1444ad827009ecbeda68483dade433f46ef16d4; exact reviewed patch SHA-256
1a35eb3ef065e5d5a0774af0e54dac5d71ac52de28a009dea4d994022bf94a38.

Stock generated Buildroot config must leave native disabled and NP2kai
enabled. The isolated second config only enables the native pilot.
Correct package name is banana-kyuhachi. It needs the exact Bootlin
AArch64 glibc toolchain, host Python, SDL2/GLES/Mesa Adreno, ALSA,
FluidSynth, FreeType, PNG, Vorbis, Opus and zlib. Build only that package
and its dependencies, neither all, finalize, nor any image workflow.
Official source from BananaLinux v0.7.53 corresponding archive SHA-256
2af253f845b2a1c38f466a3f0588658c1a3cb33b624b58111256fcbd9aa0697a;
named license SHA-256
98a99e1b08e151cff3f48045c180d43b302397138298fc8445e6a41781ef2cb7.
Check exact symbol audit, AArch64 ELF, target-only dependencies, and
package-specific legal-info. The workflow never runs or copies a donor
RG DS ELF and retains text proof only, no compiled proprietary artifacts.

Installed SDL is tested against inherited-FD failures and existing
synthetic DSI-1-only, 270-degree rotation fixture, with one modeset and
zero master claims. Real candidate startup must refuse missing lease
before gameplay. No physical Adreno, gesture, sleep, audio or ROM claim.
Optional guest.py assembles the official tar's own guest-input.asm
(512 bare bytes plus zero-filled floppy geometry); SDL dummy uses no
external BIOS or ROM. It requires visible trace of press/release, mouse
motion/click, and clean Quit; not assumed to pass or record real gameplay.

Hosted floor: 25 GiB free before configuration/downloading, 2 jobs,
180-minute safety cap. If standard hosted runner has less, don't start
the package; request suitable unused runner capacity. No recovery cleanup.
Root can stage scripts in docs/review/duolite-kyuhachi-hosted on fresh
review/duolite-kyuhachi-package-only from exact 2cabe0c. Keep workflow
as .draft until separately approved to launch: one new workflow path
push to that exact branch would run the one job. No VERSION, default,
existing workflow, or release permission change.
