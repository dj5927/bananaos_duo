#include "wifi.h"
#include <cassert>
#include <string>
int main() {
    auto scan = [](const std::string& rows) { return banana::wifi::parseScan(rows); };
    const std::string bssid = "02:00:00:00:00:01";
    auto dual = scan(bssid + "\t2437\t-47\t[WPA2-PSK-CCMP]\tDuo\n" +
         bssid + "\t5745\t-65\t[WPA2-PSK-CCMP]\tD\\x75o\n");
    assert(dual.size()==1 && dual[0].secured && dual[0].dbm==-47);
    assert(banana::wifi::bandLabel(dual[0].bandsSeen)=="2.4/5 GHz");
    auto unsafe = scan(bssid + "\t2437\t-64\t[WPA2-PSK-CCMP]\tDuo\n" +
         bssid + "\t5180\t-20\t[ESS]\tDuo\n");
    assert(unsafe.size()==1 && unsafe[0].secured && unsafe[0].dbm==-64);
    assert(banana::wifi::bandLabel(unsafe[0].bandsSeen)=="2.4 GHz");
    auto bad = scan(bssid + "\t5180bad\t-55\t[ESS]\tDuo\n"+bssid+"\t5180\t-59\t[ESS]\t\n");
    assert(bad.size()==1 && banana::wifi::bandLabel(bad[0].bandsSeen).empty());
}
