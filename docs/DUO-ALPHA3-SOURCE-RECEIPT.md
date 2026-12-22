# Non-Qt Alpha.3 immutable source review origins

All are source-only review inputs; none is an earlier binary, firmware, claim of
physical correctness, or authority to publish.

- Safe baseline: 2cabe0cdd7d4c7372960a8542e97284b9feccabb
- SFTP-only subsystem: 2c333603a2249fce775897a02e92c5f8eece57b9
- OTA result reader and explicit check: e37e8416dea14c8188d93c5b686e0098c1075366
- Opt-in display/audio trace: 798c7dddb7d4c14a8d6af2e094156e9a8c2bc322
- PCE-CD ISO: 59c0e3df5bad39a3039dd3a81708ecb685a5a001
- RA controller layout: 4bea280ac0542816311a635c3dfedaf7d3eb6fa7
- PCE-CD System Card follow-up: 020eccb92e7f5402966b1a547b3d67199de0200b
- GB/NES scan formats (activated under top-level patch 0019): c73a15eab6bd5e4dc0ae336b942daca920028de5
- Game start/quit and first-fresh scanout safety: 274dc5c4b30c93a7ddf44b853648a44093dad679
- Audio transitions (activated under top-level patch 0021): 6f24369d32718cf76207e03a593e2743fba59928
- Independent Home and library: 1e775680650c47d83dbf2b8e637312a666a93716
- Ozone-only portrait and explicit BananaFront top lease: bba6c4dde955d454cd2f9791ac2bf516d890d592
- Tied Wi-Fi scan ID and status: e68468dc21174a94822a0fec7a85d294685f6127

The native Duo wrapper enables only the checked Ozone rendering transform;
RGUI and games are not rotated by it. N64 diagnostic source was moved one
patch number without changing its bytes, preserving its position after this
Ozone hook. No changes to the board DT or kernel patches, Wi-Fi blobs,
country settings, SATA/OpenABL metadata or Android/eMMC.
