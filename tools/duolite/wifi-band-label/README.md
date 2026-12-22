# Duo Lite Wi-Fi band display review

Standalone review patch for the prepared UI tree of [alpha.2](https://github.com/dj5927/bananaos_duo/commit/35b612d94d88a90bc1039cb5980eef37e9087487). Apply only after review; not sourced by the build or installer. One row per SSID is retained. On each row the badge lists bands seen for the selected security profile, not the connected band. The existing status keeps its localization. Connection choices, signal display/measurement, background behavior, country/channel policy, credentials and radio/driver defaults are unchanged.

## Checks

- Patch dry-applied against the prepared alpha.2 UI. C++17 parser test checks shared-name bands, escape-equivalent SSIDs, stronger open duplicates and hidden/malformed rows.
- Cross-compiled the complete UI for AArch64 and rendered the synthetic-only network page via QEMU at 320×240, 640×480 and 1280×960. Fixture SSID length reached 32 bytes, and saved/connected actions retained their state. The upper screen was pixel-identical between band-present and control; lower diffs stayed in the intended row bounds. No live scan, device access, firmware or measured RSSI improvement.

Parser test from this folder (after applying the patch in a temporary prepared source):

```sh
c++ -std=c++17 -pthread -Wall -Wextra -Werror -I /path/to/prepared/ui/src \
  wifi-band-test.cpp /path/to/prepared/ui/src/wifi.cpp -o /tmp/duo-wifi-band-test
/tmp/duo-wifi-band-test
```
