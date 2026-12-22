#include "wifi.h"
#include <cassert>
#include <iostream>
using namespace banana::wifi;
int main() {
    const std::string header = "bssid / frequency / signal level / flags / ssid\n";
    const std::string same = "02:00:00:00:01:01\t2437\t-42\t[WPA2-PSK-CCMP][ESS]\tShared\n"
                             "02:00:00:00:01:02\t5180\t-61\t[WPA2-PSK-CCMP][ESS]\tShared\n"
                             "02:00:00:00:01:03\t5500\t-71\t[ESS]\t\\x00\n"
                             "02:00:00:00:01:04\t5180foo\t-5\t[ESS]\tMalformed\n";
    const auto counts = scanBands(header + same);
    assert(counts.known && counts.lower == 1 && counts.upper == 2);
    assert(!counts.fallback);
    const auto cached = scanBands(header + same + "banana_scan_cache_fallback=1\n");
    assert(cached.known && cached.fallback && cached.lower == 1 && cached.upper == 2);
    const auto empty = scanBands(header);
    assert(empty.known && empty.lower == 0 && empty.upper == 0);
    assert(!scanBands("FAIL\n"+same).known);
    assert(!scanBands(header + std::string(65538, 'a')).known);
    const auto five = parseStatus("wpa_state=COMPLETED\nbanana_link_mhz=5180\nbanana_link_dbm=-70\n");
    assert(five.connected && five.linkMhz == 5180 && five.linkDbm == -70);
    const auto low = parseStatus("wpa_state=COMPLETED\nbanana_link_mhz=2437\n");
    assert(low.connected && low.linkMhz == 2437 && low.linkDbm == 0);
    for (const auto& value : {std::string(""), std::string("banana_link_mhz=5180x\nbanana_link_dbm=-1\n"),
                             std::string("banana_link_mhz=6095\nbanana_link_dbm=-63\n")}) {
        const auto invalid = parseStatus("wpa_state=COMPLETED\n"+value);
        assert(invalid.connected && invalid.linkMhz == 0 && invalid.linkDbm == 0);
    }
    const auto invalid = parseStatus("wpa_state=COMPLETED\nbanana_link_mhz=5180\nbanana_link_dbm=0\n");
    assert(invalid.linkMhz == 5180 && invalid.linkDbm == 0);
    const auto disconnected = parseStatus("wpa_state=DISCONNECTED\nbanana_link_mhz=5180\nbanana_link_dbm=-72\n");
    assert(!disconnected.connected && disconnected.linkMhz == 0 && disconnected.linkDbm == 0);
    std::cout << "Wi-Fi status/cache parser fixtures passed\n";
}
