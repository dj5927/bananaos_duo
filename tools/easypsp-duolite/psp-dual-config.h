// SPDX-License-Identifier: GPL-2.0-or-later
#pragma once
#include "EasypspDuoLiteProfile.h"
#include <string_view>
namespace psp_dual_qa {
enum class Intent { SyntheticProof, Interactive };
enum class Transport { InMemory, Physical };
enum class Plan { Unchanged, InteractiveDisabled, Reject, SyntheticPair };
enum class Owner { Home, SyntheticPsp };
inline constexpr bool firmwareRegistration = false;
struct Endpoint { uint32_t fixture; std::string_view name; int pw,ph,lw,lh,rot; };
struct Request { std::string_view board,platform; Intent intent; Transport transport;
    bool raLease,raPipe; Endpoint upper,lower; };
struct Session { Owner owner = Owner::Home; uint64_t token = 0; uint32_t upper = 0,lower = 0; uint64_t lastToken = 0; };
constexpr bool Match(Endpoint e,easypsp_duolite::Panel role) {
    const auto p=easypsp_duolite::Profiles(role); return e.fixture && e.name==p.connector &&
      e.pw==p.physicalW && e.ph==p.physicalH && e.lw==p.logicalW && e.lh==p.logicalH && e.rot==p.rotation;
}
constexpr Plan Select(Request q) {
    using easypsp_duolite::Panel;
    if(q.board!="duolite" || q.platform!="psp") return Plan::Unchanged;
    if(q.intent!=Intent::SyntheticProof || q.transport!=Transport::InMemory) return Plan::InteractiveDisabled;
    if(q.raLease || q.raPipe || q.upper.fixture==q.lower.fixture ||
        !Match(q.upper,Panel::Upper) || !Match(q.lower,Panel::Lower)) return Plan::Reject;
    // Fixture IDs are not file descriptors and no code path can select physical transport.
    return Plan::SyntheticPair;
}
constexpr bool Begin(Session &s,Request q,uint64_t token) {
    if(s.owner!=Owner::Home || s.token || s.upper || s.lower || token<=s.lastToken || Select(q)!=Plan::SyntheticPair) return false;
    s={Owner::SyntheticPsp,token,q.upper.fixture,q.lower.fixture,token}; return true;
}
constexpr bool Finish(Session &s,uint64_t token) {
    if(s.owner!=Owner::SyntheticPsp || !s.token || s.token!=token || !s.upper || !s.lower) return false;
    s={Owner::Home,0,0,0,token}; return true;
}
}  // namespace psp_dual_qa
