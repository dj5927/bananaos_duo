/* SPDX-License-Identifier: MIT */
#include "easycast_native_duo_route.h"
#include <cassert>
#include <cstdio>
#include <cstring>
#include <initializer_list>

using namespace easycast_native;
int main()
{
    const char duo[]="duolite\n";
    const char dt[]="qcom,sm6125\0retroidpocket,duolite\0";
    const char other_dt[]="other,retroidpocket,duolite\0qcom,sm6125\0";
    const char partial[]="retroidpocket,duolite";
    assert(board_identity(duo,sizeof(duo)-1,nullptr,0)==Board::duo_lite);
    assert(board_identity(nullptr,0,dt,sizeof(dt)-1)==Board::duo_lite);
    assert(board_identity(nullptr,0,other_dt,sizeof(other_dt)-1)==Board::ordinary_linux);
    assert(board_identity(nullptr,0,partial,sizeof(partial)-1)==Board::ordinary_linux);
    assert(board_identity("duolite-x",9,nullptr,0)==Board::ordinary_linux);

    assert(select(Board::ordinary_linux,nullptr,nullptr,false)==Outcome::sdl);
    assert(select(Board::ordinary_linux,"1","0",false)==Outcome::legacy_direct);
    assert(select(Board::ordinary_linux,"0","1",true)==Outcome::wrong_board);
    assert(select(Board::duo_lite,"1",nullptr,false)==Outcome::block_duo);
    assert(select(Board::duo_lite,"1","1",true)==Outcome::block_duo);
    assert(select(Board::duo_lite,"0","1",false)==Outcome::block_duo);
    assert(select(Board::duo_lite,nullptr,nullptr,false)==Outcome::sdl);
    assert(select(Board::duo_lite,"0","1",true)==Outcome::native_duo);
    assert(select(Board::duo_lite,"0","True",true)==Outcome::invalid_request);
    for (auto blocked: {Outcome::block_duo,Outcome::wrong_board,Outcome::invalid_request})
        assert(blocking_reason(blocked));
    assert(!blocking_reason(Outcome::legacy_direct));
    std::puts("EasyCast VulkanContext route fixture: stock routes preserved, Duo native/RK cross-entry refused");
}
