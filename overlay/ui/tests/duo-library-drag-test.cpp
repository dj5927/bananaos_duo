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
static void testRnds(const std::string& assets, int scale) {
 Source s;
 banana::SoftBackend be(640*scale,480*scale,scale==2 ? 1707 : 854);
 rnds::UI menu(&s,&be,assets,scale);
 auto touch = [&](int screen, int x, int y, bool down) { return menu.touch(screen,x*scale,y*scale,down); };
 auto move = [&](int screen, int x, int y) { return menu.touchMove(screen,x*scale,y*scale); };
 menu.setLibrary(0,3); menu.update(1000); menu.render();
 auto before = fingerprint(be);
 assert(touch(1,400,180,true));
 assert(!move(1,344,180) && menu.gameIndex()==3); // exact threshold
 assert(!move(1,342,280) && menu.gameIndex()==3); // predominately vertical
 assert(move(1,343,180) && menu.gameIndex()==4);
 menu.update(1300); menu.render(); assert(fingerprint(be)!=before);
 assert(move(1,283,180) && menu.gameIndex()==5);
 assert(move(1,350,180) && menu.gameIndex()==4);
 assert(touch(1,350,180,false) && menu.gameIndex()==4 && !menu.launchPending() && !s.launches);
 assert(menu.press(rnds::UI::RIGHT) && menu.gameIndex()==5);
 menu.jumpTo(0);
 touch(1,400,180,true); assert(move(1,465,180) && menu.gameIndex()==7); // existing wrap rules
 assert(move(1,400,180) && menu.gameIndex()==0);
 touch(1,400,180,false); assert(menu.gameIndex()==0);
 touch(1,400,180,true); assert(move(1,335,180)); menu.touchCancel();
 assert(!touch(1,335,180,false) && !menu.launchPending());
 assert(menu.press(rnds::UI::B) && menu.view()==rnds::UI::HOME && s.returns==1);
 touch(1,400,180,true); assert(!move(1,335,180)); touch(1,335,180,false); // old Home path untouched
}
static void testJson(const std::string& name, bool edge, int scale) {
 Source s; banana::SoftBackend be(640*scale,480*scale,scale==2 ? 1707 : 854);
 std::ofstream f(name);
 f << R"({"screens":{"library":{"bottom":[{"type":"rect","w":640,"h":480,"color":"#102030"},{"source":"games","x":80,"y":40,"w":320,"h":240,"direction":"column","itemH":60,"scrollMode":")"
   << (edge ? "edge" : "center") << R"(","loop":false,"item":{"type":"rect","w":320,"h":54,"color":"#4a9fe0"}}]}}})";
 f.close();
 banana::LayoutMenu menu(&s,&be,name,scale,"","");
 for (const auto& error : menu.errors()) std::cerr << error << "\n";
 assert(menu.errors().empty());
 auto touch = [&](int screen, int x, int y, bool down) { return menu.touch(screen,x*scale,y*scale,down); };
 auto move = [&](int screen, int x, int y) { return menu.touchMove(screen,x*scale,y*scale); };
 menu.setLibrary(0,0); menu.update(1000); menu.render();
 auto before = fingerprint(be);
 touch(1,160,135,true);
 assert(!move(1,160,111)); // threshold
 assert(!move(1,220,120)); // wrong axis
 assert(!move(0,160,100)); // wrong panel
 assert(move(1,160,108)); // start, no jump
 menu.update(1020); menu.render(); assert(fingerprint(be)==before);
 assert(move(1,160,28));
 menu.update(1050); menu.render(); assert(fingerprint(be)!=before);
 assert(menu.gameIndex()==0); // selection settles only on lift
 assert(touch(1,160,28,false)); assert(menu.gameIndex()==1 && !s.launches);
 menu.update(2000); menu.render();
 touch(1,160,160,true); assert(move(1,160,190)); assert(move(1,160,2000));
 assert(touch(1,160,2000,false)); assert(menu.gameIndex()==(edge ? 1 : 0) && !s.launches);
 menu.update(2200); menu.render();
 touch(1,160,100,true); assert(move(1,160,70)); assert(move(1,160,-2000));
 assert(touch(1,160,-2000,false)); assert(menu.gameIndex()==(edge ? 4 : 7) && !s.launches);
 menu.update(3000); menu.render();
 int last=menu.gameIndex();
 touch(1,160,100,true); assert(move(1,160,69)); move(1,160,39); menu.touchCancel();
 assert(!touch(1,160,39,false) && menu.gameIndex()==last);
 assert(menu.press(rnds::UI::B) && menu.view()==rnds::UI::HOME && s.returns==1);
 // Select a visible unselected row with an ordinary tap (no motion).
 menu.setLibrary(0,0); menu.update(4000); menu.render();
 bool picked=false;
 for (int y=45;y<275 && !picked;y+=10) {
  touch(1,160,y,true); touch(1,160,y,false); picked=menu.gameIndex()!=0;
  if (!picked && menu.view()!=rnds::UI::LIBRARY) { menu.setLibrary(0,0); menu.update(5000+y); menu.render(); }
 }
 assert(picked && !s.launches);
}
int main(int argc, char** argv) {
 assert(argc==3);
 for (int scale : {1, 2}) {
  testRnds(argv[1],scale);
  testJson(std::string(argv[2])+"/test-center.json",false,scale);
  testJson(std::string(argv[2])+"/test-edge.json",true,scale);
 }
 std::cout << "PASS at 640x480 and Duo 1280x960: Rnds direction/threshold/repeated steps/wrap/release, JSON center/edge live pixels/threshold/tap/return\n";
}
