// SPDX-License-Identifier: GPL-2.0-or-later
#include "psp-dual-config.h"
#include <cassert>
#include <cstdio>
#include <utility>
using namespace psp_dual_qa;
static_assert(!firmwareRegistration);
int main(){
    constexpr Request good{"duolite","psp",Intent::SyntheticProof,Transport::InMemory,false,false,
        {11,"DSI-1",1080,1920,1920,1080,270},{22,"DP-1",1280,960,1280,960,0}};
    static_assert(Select(good)==Plan::SyntheticPair);
    Session s;
    auto home=[&](){assert(s.owner==Owner::Home && !s.token && !s.upper && !s.lower);};
    auto guard=[&](Request q,Plan expected){assert(Select(q)==expected && !Begin(s,q,1));home();};
    auto q=good; q.board="rgds"; guard(q,Plan::Unchanged);
    q=good; q.platform="dreamcast"; guard(q,Plan::Unchanged);
    q=good; q.intent=Intent::Interactive; guard(q,Plan::InteractiveDisabled);
    q=good; q.transport=Transport::Physical; guard(q,Plan::InteractiveDisabled);
    q=good; q.raLease=true; guard(q,Plan::Reject);
    q=good; q.raPipe=true; guard(q,Plan::Reject);
    q=good; q.lower={}; guard(q,Plan::Reject);
    q=good; q.upper.fixture=q.lower.fixture; guard(q,Plan::Reject);
    q=good; q.upper.rot=90; guard(q,Plan::Reject);
    q=good; q.lower.lh=720; guard(q,Plan::Reject);
    q=good; std::swap(q.upper,q.lower); guard(q,Plan::Reject);
    assert(!Begin(s,good,0)); home();
    assert(Begin(s,good,1));
    assert(s.owner==Owner::SyntheticPsp && s.token==1 && s.upper==11 && s.lower==22);
    assert(!Begin(s,good,2) && !Finish(s,2) && s.token==1 && s.lower==22);
    assert(Finish(s,1)); home();
    assert(!Finish(s,1) && !Begin(s,good,1)); home();
    assert(Begin(s,good,2) && !Finish(s,1) && Finish(s,2)); home();
    puts("PASS inactive PSP-dual: Duo-only in-memory pair, 12 rejected inputs, stale-session rejection, isolation and Home restore");
}
