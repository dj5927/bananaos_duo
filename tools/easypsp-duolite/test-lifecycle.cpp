// SPDX-License-Identifier: GPL-2.0-or-later
#include "psp-dual-lifecycle.h"
#include <array>
#include <cassert>
#include <cstdio>
using namespace psp_dual_qa;
struct Fake {
    std::array<unsigned,32> log{};
    size_t count=0;
    int fail=-1;
    unsigned active=0;
    bool acquire(Resource r) noexcept {
        const auto i=static_cast<unsigned>(r);
        log[count++]=i;
        if(static_cast<int>(i)==fail)return false;
        assert((active&(1u<<i))==0);
        active|=1u<<i;
        return true;
    }
    void release(Resource r) noexcept {
        const auto i=static_cast<unsigned>(r);
        assert(active&(1u<<i));
        active &= ~(1u<<i);
        log[count++]=10+i;
    }
};
constexpr Request req{"duolite","psp",Intent::SyntheticProof,Transport::InMemory,false,false,
    {1,"DSI-1",1080,1920,1920,1080,270},{2,"DP-1",1280,960,1280,960,0}};
void orderCheck(const Fake &f,unsigned acquired,bool failed) {
    unsigned count=acquired+(failed?1u:0u);
    assert(f.count==count+acquired);
    for(unsigned i=0;i<count;++i)assert(f.log[i]==i);
    for(unsigned i=0;i<acquired;++i)assert(f.log[count+i]==10+acquired-1-i);
    assert(f.active==0);
}
int main(){
    for(int failure=0;failure<4;++failure){
        Fake f; f.fail=failure; Lifecycle<Fake> l(f);
        assert(!l.start(req,1)); assert(l.state().owner==Owner::Home && l.state().token==0);
        assert(!l.end(1)); assert(!l.start(req,1)); orderCheck(f,static_cast<unsigned>(failure),true);
        f.fail=-1; assert(l.start(req,2)); assert(l.end(2)); assert(f.active==0);
    }
    Fake f;
    {Lifecycle<Fake> l(f); auto bad=req; bad.transport=Transport::Physical;
     assert(!l.start(bad,1) && f.count==0);
     bad=req; bad.raPipe=true; assert(!l.start(bad,1) && f.count==0);
     assert(l.start(req,1) && f.active==15 && l.state().owner==Owner::SyntheticPsp);
     assert(!l.end(2) && !l.start(req,2) && f.active==15);
     assert(l.end(1)); assert(!l.end(1));}
    orderCheck(f,4,false);
    Fake automatic;
    { Lifecycle<Fake> l(automatic); assert(l.start(req,1)); }
    orderCheck(automatic,4,false);
    puts("PASS 4 ordered rollbacks, explicit exit, destructor fallback, stale/physical/RA rejection");
}
