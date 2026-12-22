from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

script = Path("scan-next/system/rootfs/usr/libexec/banana/wifi").read_text()
cache = ("bssid / frequency / signal level / flags / ssid\n"
         "02:00:00:00:00:00\t5180\t-48\t[WPA2-PSK-CCMP][ESS]\tFixture\n")
with TemporaryDirectory(prefix="mock-scan.", dir=".") as tmp:
    tmp = Path(tmp).absolute()
    t = tmp / "wifi"
    event = tmp / "duolite-wifi-event-scan"
    event.write_text("not executed; mocked python3")
    fixtures = {
        "cat": '#!/bin/sh\n[ "$*" = /etc/banana/board ] || exit 91\nprintf "duolite\\n"\n',
        "wpa_cli": '#!/bin/sh\n[ "$1 $2 $3 $4" = "-p /run/wpa_supplicant -i wlan0" ] || exit 92\nprintf "%s\\n" "$5" >> "$MOCK_LOG"\ncase "$5" in ping) printf "PONG\\n" ;; scan_results) printf "%s" "$MOCK_CACHE"; exit "$MOCK_CACHE_RC" ;; *) exit 93 ;; esac\n',
        "python3": '#!/bin/sh\n[ "$*" = "-B $MOCK_HELPER" ] || exit 94\nprintf "event-helper\\n" >> "$MOCK_LOG"\n[ "$MOCK_RESULT" = 0 ] && printf "%s" "$MOCK_CACHE"\nexit "$MOCK_RESULT"\n',
    }
    for name, data in fixtures.items():
        f=tmp/name
        f.write_text(data)
        f.chmod(0o700)
    t.write_text(script.replace("/run/banana/wifi.lock", str(tmp/"wifi.lock"))
                       .replace("/usr/libexec/banana/duolite-wifi-event-scan", str(event)))
    log=tmp/"commands"
    def check(helper_exit, cache_exit, expected_exit, expected_stdout, expected_log):
        log.write_text("")
        result = subprocess.run(["/bin/sh", str(t), "scan"], text=True,
            env={"PATH": str(tmp)+":/usr/bin:/bin", "MOCK_HELPER": str(event),
                 "MOCK_LOG": str(log), "MOCK_CACHE": cache, "MOCK_CACHE_RC": str(cache_exit),
                 "MOCK_RESULT": str(helper_exit)}, capture_output=True, timeout=4)
        assert result.stderr == ""
        assert result.returncode == expected_exit, result
        assert result.stdout == expected_stdout, repr(result.stdout)
        assert log.read_text().splitlines() == expected_log
    check(0, 0, 0, cache, ["ping", "event-helper"])
    check(3, 0, 0, cache + "banana_scan_cache_fallback=1\n", ["ping", "event-helper", "scan_results"])
    check(3, 42, 42, cache, ["ping", "event-helper", "scan_results"])
print("Wi-Fi scan shell routing: 3/3; no extra scan requested on cache-only")
