#include <cassert>
#include <cstdint>
#include <cstdlib>
#include <string>
#include <vector>
#include <cstring>
#include <algorithm>
#include <xf86drm.h>
#include <xf86drmMode.h>
#define private public
#include "kms.h"
#undef private
#include <iostream>

struct Flip { uint32_t crtc, fb; void* result; };
static std::vector<Flip> flips, queued, modesets;
static int master = 1;
static bool refuse_flip = false, roster_fails = false, lease_alive = false;
extern "C" int drmModePageFlip(int, uint32_t crtc, uint32_t fb, uint32_t, void* result) {
    if (refuse_flip) return -1;
    queued.push_back({crtc,fb,result});
    flips.push_back(queued.back());
    return 0;
}
extern "C" int drmHandleEvent(int, drmEventContextPtr ev) {
    for (auto f : queued) ev->page_flip_handler(10,0,0,0,f.result);
    queued.clear();
    return 0;
}
extern "C" int drmModeSetCrtc(int, uint32_t crtc, uint32_t fb, uint32_t, uint32_t, uint32_t*, int, drmModeModeInfoPtr) {
    modesets.push_back({crtc,fb,nullptr}); return 0;
}
extern "C" int drmIsMaster(int) { return master; }
extern "C" int drmSetMaster(int) { return 0; }
extern "C" drmModeLesseeListPtr drmModeListLessees(int) {
    if (roster_fails) return nullptr;
    auto *r=(drmModeLesseeListPtr)std::malloc(sizeof(drmModeLesseeListRes)+sizeof(uint32_t));
    r->count=lease_alive?1:0;
    if (lease_alive) r->lessees[0]=77;
    return r;
}

struct MockDisplay {
    banana::Display real;
    std::vector<uint32_t> pixels[6], content[2];
    explicit MockDisplay(bool isolate) {
        flips.clear(); queued.clear(); modesets.clear();
        real.fd=10; real.W=2; real.H=2;
        real.leased=0; real.singleLessee=77;
        real.trialIsolateOriginalMenu(isolate);
        for (int s=0;s<3;s++) {
            auto &pn=s==2?real.originalPanel:real.p[s];
            pn.crtc=s==1?2:1;
            pn.width=2; pn.height=2; pn.front=0;
            if(s<2) { real.canvasW[s]=2; content[s].resize(4); }
            for (int b=0;b<2;b++) {
                pixels[s*2+b].resize(4,s==0?0x1111u:0x2222u);
                auto& buf=pn.buf[b];
                buf.fb=(s+1)*10+b;
                buf.map=(uint8_t*)pixels[s*2+b].data();
                buf.pitch=8; buf.size=16;
            }
        }
    }
    ~MockDisplay() {real.fd=-1;}
    void frame(uint32_t top, uint32_t bottom, bool finish=true) {
        std::fill(content[0].begin(),content[0].end(),top);
        std::fill(content[1].begin(),content[1].end(),bottom);
        const uint32_t* p[2]={content[0].data(),content[1].data()};
        const banana::Damage d[2]={{0,0,2,2},{0,0,2,2}};
        real.present(p,d);
        if (finish) real.handleEvents();
    }
};
int main() {
  { MockDisplay m(false);
    unsigned captured_fb = m.real.p[0].buf[m.real.p[0].front].fb;
    m.real.originalMenu(true);
    m.frame(0xfada,0x2000);
    m.frame(0xfada,0x2000);
    m.real.originalMenu(false);
    assert(captured_fb==10);
    assert(m.pixels[0][0]==0xfada);
    assert(!m.real.reclaimAfterOriginalMenu());
    std::cout << "PASS legacy alias: after F twice, original top FB 10 contains F-menu pixels\n";
  }
  { MockDisplay m(true);
    m.frame(0xfada,0x2000);
    assert(!m.real.reclaimAfterOriginalMenu());
    assert(m.pixels[0][0]==0x1111);
    assert(flips.size()==1 && flips[0].crtc==2);
    std::cout << "PASS F never opened: lower control still paints; no special return\n";
  }
  { MockDisplay m(true);
    m.real.originalMenu(true);
    m.frame(0xfada,0x2000);
    m.frame(0xfada,0x2000);
    m.real.originalMenu(false);
    assert(flips.size()==2 && flips[0].fb==31 && flips[1].fb==30);
    assert(m.pixels[0][0]==0x1111 && m.pixels[1][0]==0x1111);
    assert(m.pixels[2][0]==0x2222 && m.pixels[3][0]==0x2222);
    assert(m.pixels[4][0]==0xfada && m.pixels[5][0]==0xfada);
    m.frame(0xab,0x2981,false);
    assert(!m.real.reclaimAfterOriginalMenu());
    m.real.handleEvents();
    lease_alive=true; assert(!m.real.reclaimAfterOriginalMenu());
    lease_alive=false; roster_fails=true; assert(!m.real.reclaimAfterOriginalMenu());
    roster_fails=false; master=0; assert(!m.real.reclaimAfterOriginalMenu());
    master=1; m.real.rpgFd=90; assert(!m.real.reclaimAfterOriginalMenu());
    m.real.rpgFd=-1; m.real.duoLeased=true; assert(!m.real.reclaimAfterOriginalMenu());
    m.real.duoLeased=false;
    assert(m.real.reclaimAfterOriginalMenu());
    assert(flips.size()==3 && modesets.empty());
    m.frame(0x5151,0x6161);
    assert(flips.size()==5 && modesets.empty());
    assert(flips[3].crtc==1 && flips[4].crtc==2);
    assert(m.pixels[1][0]==0x5151 && m.pixels[2][0]==0x6161);
    std::cout << "PASS dedicated F buffers stay off stock IDs; guarded lower retention and clean Home flips\n";
  }
  { MockDisplay m(true);
    m.real.originalMenu(true);
    refuse_flip = true;
    m.frame(0xfade,0x2000);
    refuse_flip = false;
    assert(modesets.size()==1 && modesets[0].fb==31 && modesets[0].crtc==1);
    assert(m.real.originalFrameWasIsolated());
    assert(m.pixels[0][0]==0x1111);
    std::cout << "PASS pageflip fallback shows dedicated F buffer with top-only modeset\n";
  }
}
