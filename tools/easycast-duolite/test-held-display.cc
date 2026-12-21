// SPDX-License-Identifier: MIT
#include "held_display_contract.h"
#include "vmu_lower_frame.h"
#include "bovl.h"
#include <cerrno>
#include <cstdio>
#include <cassert>
#include <cstdlib>
#include <cstring>
#include <fcntl.h>
#include <string>
#include <sys/stat.h>
#include <sys/wait.h>
#include <unistd.h>
#include <vector>

using namespace easycast_duolite;

static constexpr uint32_t TOP = 42, LOWER = 71;
static constexpr HeldLayout topology{{80, TOP, 190, 1080,1920}, {104, LOWER, 220, 1280,960},
                                      199, true};
static std::vector<HeldObjects> observed;
static int grantDescriptor = -1, ownerDescriptor = -1;
static bool rejectOverlay = false;

struct Panel { uint32_t conn, crtc; };
struct Display {
    Panel p[2]{{topology.top.connector, TOP}, {topology.lower.connector, LOWER}};
    int fd = -1, leased = -1;
    int lease(int s);
};

static uint32_t primaryPlane(int fd, uint32_t crtc)
{
    assert(fd == ownerDescriptor && (crtc == TOP || crtc == LOWER));
    return crtc == TOP ? topology.top.primary : topology.lower.primary;
}
static uint32_t overlayPlane(int fd, uint32_t crtc)
{
    assert(fd == ownerDescriptor && (crtc == TOP || crtc == LOWER));
    return crtc == TOP ? topology.optionalTopOverlay : 0;
}
static int drmModeCreateLease(int fd, uint32_t* ids, int count, int flags, uint32_t* lessee)
{
    assert(fd == ownerDescriptor && flags == 0 && lessee && (count == 3 || count == 4));
    HeldObjects seen{};
    seen.count = count; seen.verifiedFromAuthorizedLease = true;
    for (int i=0;i<count;++i) seen.ids[i] = ids[i];
    observed.push_back(seen);
    if (count == 4 && rejectOverlay) return -1;
    *lessee = 753;
    return fcntl(grantDescriptor, F_DUPFD, 3);  // ordinary pipe, not a DRM object
}
#include "stock-lease.inc"

static HeldLaunch safeShape(HeldObjects v, bool lowerChannel)
{
    HeldLaunch s{};
    s.layout = topology; s.lease = v; s.ownerGeneration = 90372;
    s.ownerRetained = s.ownerCloexec = s.ownerModesUnchanged = true;
    s.onlyApprovedChildDescriptors = true;
    s.lowerOwned = true; s.lowerChannelReady = lowerChannel;
    return s;
}
static int awaitChild(pid_t p)
{
    int status;
    while (waitpid(p, &status, 0) == -1) assert(errno == EINTR);
    assert(WIFEXITED(status));
    return WEXITSTATUS(status);
}
static void sendByte(int fd, char data) { assert(write(fd,&data,1) == 1); }
static void expectByte(int fd,char expected)
{
    char data = 0;
    assert(read(fd,&data,1) == 1 && data == expected);
}

static void leases()
{
    int owner[2], grant[2];
    assert(pipe2(owner,O_CLOEXEC) == 0 && pipe2(grant,O_CLOEXEC) == 0);
    ownerDescriptor = owner[0]; grantDescriptor = grant[0];
    Display d; d.fd = owner[0];
    assert(d.lease(-1) < 0 && observed.empty());
    rejectOverlay = true;
    int top = d.lease(0);   // Portable stock code executed using only a pipe fixture.
    assert(top >= 3 && d.leased == 0);
    assert(observed.size() == 2 && observed[0].count == 4 && observed[1].count == 3);
    auto upper = observed.back();
    assert(isExactTopLease(topology, observed[0]) && isExactTopLease(topology, upper));
    assert(qualifyHeldLaunch(safeShape(upper,false)) == HeldResult::LowerRetainedNoChannel);
    int lower = d.lease(1); // real stock bookkeeping, but never a real lease or workaround
    assert(lower >= 3 && d.leased == 1);
    assert(observed.back().count == 3 && !isExactTopLease(topology,observed.back()));
    close(lower);
    auto allowed = safeShape(upper,true);
    assert(qualifyHeldLaunch(allowed) == HeldResult::ShapeOnly);
    auto bad = allowed; bad.lease.ids[2] = topology.lower.primary;
    assert(qualifyHeldLaunch(bad) == HeldResult::WrongLease);
    bad = allowed; bad.lease.ids[2] = bad.lease.ids[1];
    assert(qualifyHeldLaunch(bad) == HeldResult::WrongLease);
    bad = allowed; bad.onlyApprovedChildDescriptors = false;
    assert(qualifyHeldLaunch(bad) == HeldResult::UnexpectedDescriptor);
    bad = allowed; bad.flipPending = true;
    assert(qualifyHeldLaunch(bad) == HeldResult::Pending);
    bad = allowed; bad.layout.lower.crtc = bad.layout.top.crtc;
    assert(qualifyHeldLaunch(bad) == HeldResult::UnknownRoute);
    HeldExit after{};
    assert(qualifyHeldExit(allowed,after) == HeldResult::ExitNotConfirmed);
    after.childReaped = true; after.ownerGeneration = allowed.ownerGeneration;
    after.ownerRetained = after.ownerModesUnchanged = true;
    assert(qualifyHeldExit(allowed,after) == HeldResult::LeaseStillOpen);
    after.noLiveLesseeVerified = true;
    assert(qualifyHeldExit(allowed,after) == HeldResult::OverlayStillAttached);
    after.frameAndTouchDisconnected = after.staleFrameDiscarded = true;
    assert(qualifyHeldExit(allowed,after) == HeldResult::HomeUnproven);
    after.freshUpperHomeObserved = after.freshLowerHomeObserved = true;
    assert(qualifyHeldExit(allowed,after) == HeldResult::ShapeOnly);
    ++after.ownerGeneration;
    assert(qualifyHeldExit(allowed,after) == HeldResult::OwnerChanged);
    assert(fcntl(top,F_GETFD) == 0 && fcntl(ownerDescriptor,F_GETFD) == FD_CLOEXEC);

#if !defined(__aarch64__)
    // A real fork/exec demonstrates the original intentional CLOEXEC boundary
    // with our fixture descriptors. We do not use the production preload shim.
    sendByte(grant[1], 'V');
    pid_t pid = fork();
    assert(pid >= 0);
    if (pid == 0)
    {
        const std::string permit = std::to_string(top), deny = std::to_string(owner[0]);
        const std::string unrelated = std::to_string(grant[0]);
        execl("/proc/self/exe", "test-held-display", "--consume-local-pipe",
              permit.c_str(),deny.c_str(),unrelated.c_str(),(char*)nullptr);
        _exit(111);
    }
    close(top);
    assert(awaitChild(pid) == 0 && fcntl(ownerDescriptor,F_GETFD) == FD_CLOEXEC);
    puts("Stock mock lease: real exec inherited only its designated fixture descriptor, not the owner");
#else
    // Nested foreign exec depends on binfmt registration under QEMU.
    close(top);
#endif
    for (int n : owner) close(n);
    for (int n : grant) close(n);
    puts("Actual alpha.65 lease method: top objects/fallback only; second call overwrites one screen; same-owner checklist rejects lower, missing link, and incomplete exit");
}

static uint32_t expand(uint16_t p)
{
    unsigned r=(p>>11)&31,g=(p>>5)&63,b=p&31;
    return 0xff000000 | ((r<<3|r>>2)<<16) | ((g<<2|g>>4)<<8) | (b<<3|b>>2);
}
static uint16_t pack(uint32_t p)
{
    return (uint16_t)(((p >> 8) & 0xf800) | ((p >> 5) & 0x07e0) | ((p >> 3) & 0x001f));
}
static constexpr uint32_t COLOR = 0xff32ac7d;
static constexpr uint32_t COLOR2 = 0xff998271;

static void channels()
{
    char tmpl[]="/tmp/easycast-bovl-own.XXXXXX";
    const char* dir=mkdtemp(tmpl);
    assert(dir);
    const std::string f = std::string(dir)+"/local-only.shm";
    bovl_shm* owner = bovl_create(f.c_str(),640,480,3);
    assert(owner && owner->version == BOVL_VERSION && owner->format == BOVL_FMT_RGB565);
    assert(owner->total_size == 1908736 && owner->stride == 1280);
    bovl_presenter_ready(owner,1);
    bovl_set_open(owner,1);
    uint32_t start = bovl_open_seq(owner);
    int commands[2], replies[2];
    assert(pipe2(commands,O_CLOEXEC) == 0 && pipe2(replies,O_CLOEXEC) == 0);
    const pid_t child = fork();
    assert(child >= 0);
    if (!child)
    {
        close(commands[1]); close(replies[0]);
        bovl_unmap(owner);
        bovl_shm* publisher = nullptr;
        assert(bovl_attach(f.c_str(),&publisher) == 0);
        bovl_painter_start(publisher);
        std::vector<uint32_t> frame(CANVAS_PIXELS,COLOR);
        expectByte(commands[0],'A');
        assert(bovl_open_seq(publisher) == start);
        assert(bovl_paint_xrgb(publisher,frame.data(),640,{0,0,640,480},start) == 1);
        sendByte(replies[1],'a');
        expectByte(commands[0],'B');
        frame[72*640+33] = COLOR2;
        assert(bovl_paint_xrgb(publisher,frame.data(),640,{33,72,1,1},start) == 2);
        sendByte(replies[1],'b');
        expectByte(commands[0],'T');
        uint32_t tail=0,lost=0;
        bovl_touch touch;
        assert(bovl_touch_next(publisher,&tail,&touch,&lost) && touch.type == BOVL_TOUCH_DOWN && touch.x == 400 && touch.y == 345);
        assert(bovl_touch_next(publisher,&tail,&touch,&lost) && touch.type == BOVL_TOUCH_UP && touch.x == 400 && touch.y == 345);
        assert(!bovl_touch_next(publisher,&tail,&touch,&lost) && lost == 0);
        sendByte(replies[1],'t');
        expectByte(commands[0],'Q');
        bovl_painter_stop(publisher);
        bovl_unmap(publisher);
        _exit(0);
    }
    close(commands[0]); close(replies[1]);
    sendByte(commands[1],'A'); expectByte(replies[0],'a');
    bovl_slot header{};
    int held=bovl_claim(owner,0,&header);
    assert(held>=0 && header.frame==1 && header.open_seq==start && bovl_painting(owner));
    const uint16_t* old = bovl_pixels(owner,held);
    assert(old[72*640+33] == pack(COLOR));
    sendByte(commands[1],'B'); expectByte(replies[0],'b');
    assert(old[72*640+33] == pack(COLOR));  // real protocol never rewrites a claimed slot
    bovl_release(owner);
    int recent=bovl_claim(owner,1,&header);
    assert(recent>=0 && recent!=held && header.frame==2 && header.open_seq==start);
    assert(bovl_pixels(owner,recent)[72*640+33] == pack(COLOR2));
    std::vector<uint32_t> canvas(CANVAS_PIXELS);
    for (size_t i=0; i<canvas.size(); ++i) canvas[i]=expand(bovl_pixels(owner,recent)[i]);
    bovl_release(owner);
    std::vector<uint32_t> dp(PANEL_W*PANEL_H);
    assert(renderVmuLower(canvas.data(),canvas.size(),dp.data(),dp.size(),PANEL_W,PANEL_W,PANEL_H));
    for (int y=144; y<=145; ++y) for(int x=66;x<=67;++x)
        assert(dp[y*PANEL_W+x] == expand(pack(COLOR2)));
    assert(dp[144*PANEL_W+68] == expand(pack(COLOR)));

    int ux=-1,uy=-1;
    assert(lowerTouchPoint(801,691,ux,uy));
    bovl_touch_push(owner,BOVL_TOUCH_DOWN,ux,uy,100);
    bovl_touch_push(owner,BOVL_TOUCH_UP,ux,uy,125);
    sendByte(commands[1],'T'); expectByte(replies[0],'t');
    bovl_set_open(owner,0);
    bovl_set_open(owner,1);
    // BOVL claim itself still returns the old frame; a real caller must
    // discard mismatched open epochs and observe a fresh session instead.
    recent=bovl_claim(owner,0,&header);
    assert(recent>=0 && header.open_seq!=bovl_open_seq(owner));
    bovl_release(owner);
    sendByte(commands[1],'Q');
    assert(awaitChild(child)==0 && !bovl_painting(owner));
    close(commands[1]); close(replies[0]);
    // A separate observer verifies ready/open/reading actually clear before
    // the owner unlinks its disposable file; these are wire, not KMS events.
    auto* witness=bovl_open(f.c_str());
    assert(witness);
    bovl_detach(owner);
    assert(witness->presenter_state == BOVL_PRESENTER_NONE && !bovl_is_open(witness)
           && witness->reading == BOVL_NONE);
    bovl_unmap(witness);
    assert(unlink(f.c_str())==0 && rmdir(tmpl)==0);
    puts("Actual BOVL parent/child: DP-1 projection, two frames, safe held pixels, touch round-trip, stale epoch rejection evidence, detach/cleanup (no KMS)");
}

int main(int argc, char** argv)
{
    if (argc==5 && !std::strcmp(argv[1],"--consume-local-pipe"))
    {
        auto own = std::atoi(argv[2]), deny = std::atoi(argv[3]);
        auto unrelated = std::atoi(argv[4]);
        assert(fcntl(deny,F_GETFD)==-1 && errno==EBADF);
        assert(fcntl(unrelated,F_GETFD)==-1 && errno==EBADF);
        expectByte(own,'V');
        return 0;
    }
    assert(argc==1);
    leases();
    channels();
}
