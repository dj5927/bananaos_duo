import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

script = Path("candidate/system/rootfs/usr/libexec/banana/wifi").read_text()
connected = "wpa_state=COMPLETED\nbssid=02:00:00:00:01:01\nssid=Local Fixture\nip_address=192.0.2.80\n"
stats = "Connected to 02:00:00:00:01:01 (on wlan0)\n\tSSID: Raw Name\n\tfreq: 5180.0\n\tsignal: -67 dBm\n"
with TemporaryDirectory(prefix="mock-duo.", dir=".") as tmp:
    tmp = Path(tmp).absolute()
    t = tmp / "wifi"
    fixtures = {
        "cat": '#!/bin/sh\n[ "$*" = /etc/banana/board ] || exit 91\nprintf "%s\\n" "$BOARD"\n',
        "wpa_cli": '#!/bin/sh\n[ "$*" = "-p /run/wpa_supplicant -i wlan0 status" ] || exit 92\nprintf "%s" "$WPA_STATUS"\n',
        "iw": '#!/bin/sh\n[ "$*" = "dev wlan0 link" ] || exit 93\nprintf "%s" "$IW_LINK"\nexit "$IW_EXIT"\n',
    }
    for name, data in fixtures.items():
        f=tmp/name
        f.write_text(data)
        f.chmod(0o700)
    # Neutralize only the /run pid-existence assertion. All status code is unchanged.
    t.write_text(script.replace("[ -f /run/banana/wpa.pid ] || exit 0",
                                f'[ -f "{tmp}/placeholder.pid" ] || exit 0'))
    (tmp / "placeholder.pid").touch()
    def check(expected, arg="radio", board="duolite", wpa=connected, iw=stats, fail="0"):
        result = subprocess.run(["/bin/sh", str(t), "status", arg], text=True,
            env={"PATH": str(tmp)+":/usr/bin:/bin", "BOARD": board, "WPA_STATUS": wpa,
                 "IW_LINK": iw, "IW_EXIT": fail}, capture_output=True, timeout=4, check=True)
        assert result.stderr == ""
        assert result.stdout == wpa + expected, repr(result.stdout)
    check("banana_link_mhz=5180\nbanana_link_dbm=-67\n")
    check("banana_link_mhz=5180\nbanana_link_dbm=-67\n", iw=stats.replace("5180.0", "5180"))
    check("", iw=stats.replace("5180.0", "5180.25"))
    check("banana_link_mhz=2437\nbanana_link_dbm=-67\n", iw=stats.replace("5180", "2437"))
    check("banana_link_mhz=5180\n", iw=stats.replace("\tsignal: -67 dBm\n", ""))
    check("banana_link_mhz=5180\n", iw=stats.replace("-67 dBm", "-170 dBm"))
    check("", iw=stats.replace("02:00:00:00:01:01", "02:00:00:00:01:02"))  # intentional roam
    check("", wpa=connected.replace("COMPLETED", "DISCONNECTED"))
    check("", iw="Not connected.\n")
    check("", iw=stats + "\tfreq: 5200\n")
    check("", iw=stats.replace("5180", "6055"))
    check("", iw=stats.replace("(on wlan0)", "(on wlan1)"))
    check("", fail="124")  # even partially valid output on timeout is not adopted
    check("", arg="")
    check("", board="rgds")
print("Wi-Fi shell status fixtures: 15/15")
