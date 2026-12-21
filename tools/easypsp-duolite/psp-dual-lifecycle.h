// SPDX-License-Identifier: GPL-2.0-or-later
#pragma once
#include "psp-dual-config.h"
#include <array>
namespace psp_dual_qa {
enum class Resource { Upper, Lower, LowerTouch, FrameRoute };
constexpr std::array<Resource,4> order{Resource::Upper,Resource::Lower,Resource::LowerTouch,Resource::FrameRoute};
// QA-only logical model. No production backend, leases, descriptors or hooks are exposed.
template<class Fake> class Lifecycle {
    Fake &fake_;
    Session s_{};
    size_t acquired_ = 0;
    void release() noexcept {
        while(acquired_) fake_.release(order[--acquired_]);
    }
public:
    explicit Lifecycle(Fake &fake):fake_(fake) {}
    Lifecycle(const Lifecycle&)=delete;
    Lifecycle &operator=(const Lifecycle&)=delete;
    ~Lifecycle(){ if(s_.token) end(s_.token); }
    bool start(Request req,uint64_t token) noexcept {
        Session staged=s_;
        if(!Begin(staged,req,token)) return false;
        // Consume the attempt token even if no resource was acquired; do not publish ownership.
        s_.lastToken=token;
        for(Resource res:order){
            if(!fake_.acquire(res)){
                release();
                return false;
            }
            ++acquired_;
        }
        s_=staged;
        return true;
    }
    bool end(uint64_t token) noexcept {
        Session staged=s_;
        if(!Finish(staged,token)) return false;
        release();
        s_=staged;
        return true;
    }
    Session state() const noexcept {return s_;}
};
}
