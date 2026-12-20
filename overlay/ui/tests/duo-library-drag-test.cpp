#include "layout.h"
#include "soft.h"
#include <cassert>
#include <fstream>
#include <iostream>
#include <numeric>
#include <stdexcept>
struct Source final : rnds::Source {
 int n = 8, selected = 0, returns = 0, launches = 0;
 int systemCount() override { return 2; }
 rnds::SysInfo system(int i) override { rnds::SysInfo s; s.name = "System " + std::to_string(i); return s; }
 int gameCount() override { return n; }
 rnds::GameInfo game(int i) override { rnds::GameInfo g; g.title = "Game " + std::to_string(i); return g; }
 std::string clockText() override { return "10:00"; }
 std::string dateText() override { return "12/20"; }
 float battery() override { return -1; }
 bool topMotion() override { return false; }
 bool online() override { return false; }
 void selectSystem(int) override {}
 void selectGame(int i) override { assert(i >= 0 && i < n); selected = i; }
 int openLibrary(int) override { return selected; }
 void backToHome() override { ++returns; }
 void launch(int) override { ++launches; }
 void toggleSystemFav(int) override {}
 void toggleGameFav(int) override {}
 int resumeGame(int) override { return -1; }
};
static uint64_t fingerprint(const banana::SoftBackend& be) {
 uint64_t hash = 1469598103934665603ull;
 for(int i = 0; i < be.width() * be.height(); ++i) hash = (hash ^ be.pixels(1)[i]) * 1099511628211ull;
 return hash;
}
static void testRnds(const std::string& assets) {
 Source s;
 banana::SoftBackend be(640,480,854);
 rnds::UI menu(&s,&be,assets,1);
 menu.setLibrary(0,3); menu.update(1000); menu.render();
 auto before = fingerprint(be);
 assert(menu.touch(1,400,180,true));
 assert(!menu.touchMove(1,344,180) && menu.gameIndex()==3); // exact threshold
 assert(!menu.touchMove(1,342,280) && menu.gameIndex()==3); // predominately vertical
 assert(menu.touchMove(1,343,180) && menu.gameIndex()==4);
 menu.update(1300); menu.render(); assert(fingerprint(be)!=before);
 assert(menu.touchMove(1,283,180) && menu.gameIndex()==5);
 assert(menu.touchMove(1,350,180) && menu.gameIndex()==4);
 assert(menu.touch(1,350,180,false) && menu.gameIndex()==4 && !menu.launchPending() && !s.launches);
 assert(menu.press(rnds::UI::RIGHT) && menu.gameIndex()==5);
 menu.jumpTo(0);
 menu.touch(1,400,180,true); assert(menu.touchMove(1,465,180) && menu.gameIndex()==7); // existing wrap rules
 assert(menu.touchMove(1,400,180) && menu.gameIndex()==0);
 menu.touch(1,400,180,false); assert(menu.gameIndex()==0);
 menu.touch(1,400,180,true); assert(menu.touchMove(1,335,180)); menu.touchCancel();
 assert(!menu.touch(1,335,180,false) && !menu.launchPending());
 assert(menu.press(rnds::UI::B) && menu.view()==rnds::UI::HOME && s.returns==1);
 menu.touch(1,400,180,true); assert(!menu.touchMove(1,335,180)); menu.touch(1,335,180,false); // old Home path untouched
}
static void testJson(const std::string& name, bool edge) {
 Source s; banana::SoftBackend be(640,480,854);
 std::ofstream f(name);
 f << R"({"screens":{"library":{"bottom":[{"type":"rect","w":640,"h":480,"color":"#102030"},{"source":"games","x":80,"y":40,"w":320,"h":240,"direction":"column","itemH":60,"scrollMode":")"
   << (edge ? "edge" : "center") << R"(","loop":false,"item":{"type":"rect","w":320,"h":54,"color":"#4a9fe0"}}]}}})";
 f.close();
 banana::LayoutMenu menu(&s,&be,name,1,"","");
 for (const auto& error : menu.errors()) std::cerr << error << "\n";
 assert(menu.errors().empty());
 menu.setLibrary(0,0); menu.update(1000); menu.render();
 auto before = fingerprint(be);
 menu.touch(1,160,135,true);
 assert(!menu.touchMove(1,160,111)); // threshold
 assert(!menu.touchMove(1,220,120)); // wrong axis
 assert(!menu.touchMove(0,160,100)); // wrong panel
 assert(menu.touchMove(1,160,108)); // start, no jump
 menu.update(1020); menu.render(); assert(fingerprint(be)==before);
 assert(menu.touchMove(1,160,28));
 menu.update(1050); menu.render(); assert(fingerprint(be)!=before);
 assert(menu.gameIndex()==0); // selection settles only on lift
 assert(menu.touch(1,160,28,false)); assert(menu.gameIndex()==1 && !s.launches);
 menu.update(2000); menu.render();
 menu.touch(1,160,160,true); assert(menu.touchMove(1,160,190)); assert(menu.touchMove(1,160,2000));
 assert(menu.touch(1,160,2000,false)); assert(menu.gameIndex()==(edge ? 1 : 0) && !s.launches);
 menu.update(2200); menu.render();
 menu.touch(1,160,100,true); assert(menu.touchMove(1,160,70)); assert(menu.touchMove(1,160,-2000));
 assert(menu.touch(1,160,-2000,false)); assert(menu.gameIndex()==(edge ? 4 : 7) && !s.launches);
 menu.update(3000); menu.render();
 int last=menu.gameIndex();
 menu.touch(1,160,100,true); assert(menu.touchMove(1,160,69)); menu.touchMove(1,160,39); menu.touchCancel();
 assert(!menu.touch(1,160,39,false) && menu.gameIndex()==last);
 assert(menu.press(rnds::UI::B) && menu.view()==rnds::UI::HOME && s.returns==1);
 // Select a visible unselected row with an ordinary tap (no motion).
 menu.setLibrary(0,0); menu.update(4000); menu.render();
 bool picked=false;
 for (int y=45;y<275 && !picked;y+=10) {
  menu.touch(1,160,y,true); menu.touch(1,160,y,false); picked=menu.gameIndex()!=0;
  if (!picked && menu.view()!=rnds::UI::LIBRARY) { menu.setLibrary(0,0); menu.update(5000+y); menu.render(); }
 }
 assert(picked && !s.launches);
}
int main(int argc, char** argv) {
 assert(argc==3);
 testRnds(argv[1]);
 testJson(std::string(argv[2])+"/test-center.json",false);
 testJson(std::string(argv[2])+"/test-edge.json",true);
 std::cout << "PASS: Rnds direction/threshold/repeated steps/wrap/release, JSON center/edge live pixels/threshold/tap/return\n";
}
