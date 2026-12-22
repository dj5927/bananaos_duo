#include "control-contract.h"
#include <cassert>
#include <iostream>
#include <vector>
using namespace easycast_duo_owner;
int main() {
  Commands s;
  std::vector<Action> out;
  auto feed=[&](std::string_view chunk){
    for (const char c:chunk) if (const auto a=s.byte(c);a!=Action::none) out.push_back(a);
  };
  feed("MENU_TO"); assert(out.empty());
  feed("GGLE\nTOGGLE_FPS\nSAVE_STATE 1\nLOAD_STATE 1\nRESET\nquit\n");
  assert((out==std::vector{Action::menu_toggle,Action::toggle_fps}));
  feed("this command is longer than the owner bufferQUIT\n");
  feed("QUIT\r\n"); feed(std::string_view("QUIT\0\n",6)); assert(out.size()==2);
  feed("QU"); assert(out.size()==2); feed("IT\nMENU_TOGGLE\nQUIT\n");
  assert((out==std::vector{Action::menu_toggle,Action::toggle_fps,Action::quit}));
  std::cout<<"PASS fragmented/coalesced commands, invalid bounds, state-write denial and quit finality\n";
}
