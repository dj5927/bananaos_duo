// SPDX-License-Identifier: MIT
#include "lang.h"
#include <algorithm>
#include <iostream>
#include <string>
#include <vector>
namespace lang = banana::lang;
static int failures;
static void expect(const std::string& actual, const std::string& expected) {
    if (actual != expected) { std::cerr << "Expected [" << expected << "] got [" << actual << "]\n"; ++failures; }
}
int main(int argc, char** argv) {
    if (argc != 2) return 2;
    const std::string dir=argv[1];
    const auto languages=lang::available(dir);
    const auto ko=std::find_if(languages.begin(), languages.end(), [](const auto& l) { return l.code=="ko"; });
    if (ko==languages.end()) { std::cerr << "Korean not in language selector\n"; return 1; }
    expect(ko->name,"한국어");
    if (!lang::load(dir,"ko",{"menu","settings","systems"}) || !lang::active()) return 1;
    expect(lang::tr("SSH password"),"SSH 비밀번호");
    expect(lang::tr("Confirm password"),"비밀번호 확인");
    expect(lang::tr("Microphone test"),"마이크 테스트");
    expect(lang::tr("Fast shut down"),"빠른 종료");
    expect(lang::tr("Duo Lite updates come from github.com/dj5927/bananaos_duo/releases. Test versions are controlled in System settings."),
           "Duo Lite 업데이트는 github.com/dj5927/bananaos_duo/releases에서 받습니다. 시스템 설정에서 시험 버전 수신 여부를 바꿀 수 있습니다.");
    expect(lang::tr("PortMaster"),"PortMaster"); expect(lang::tr("Ports"),"Ports");
    expect(lang::tr("Nintendo DS"),"Nintendo DS"); expect(lang::tr("Slopetanium"),"Slopetanium");
    expect(lang::tr("PC Engine CD"),"PC Engine CD");
    expect(lang::trIn(dir,"ko","Fan"),"팬");
    lang::load(dir,"en",{"menu","settings","systems"});
    expect(lang::tr("SSH password"),"SSH password");
    if(!failures) std::cout << "Duo locale menu, exact settings copy, platform names and English fallback passed\n";
    return failures ? 1 : 0;
}
