/* SPDX-License-Identifier: MIT */
/* Synthetic only: the temporary test header grants this one peer access.
 * An installed/production UI must not expose this peer. */
#include "kms.h"
#include <cassert>
#include <cstdio>
#include <fcntl.h>
#include <unistd.h>
#include <xf86drmMode.h>

namespace banana {
struct EasyCastFixturePeer {
    static void seed(Display& d, int fd)
    {
        d.fd = fd;
        d.p[0].crtc = 71; d.p[0].front = 0; d.p[0].buf[0].fb = 101;
        d.p[1].crtc = 72; d.p[1].front = 1; d.p[1].buf[1].fb = 102;
    }
    static void state(Display& d, int pending, int leased, int modeset, bool startup)
    { d.pending = pending; d.leased = leased; d.lightWaiting = modeset; d.handOver = startup; }
    static void stale(Display& d, bool yes) { d.p[0].front = yes ? 1 : 0; }
    static void disarm(Display& d) { d.fd = -1; } /* test pipes, not kernel-owned */
};
}

static const uint64_t modifier = UINT64_C(0x11223344);
static int owner_fd, renderer_fd, route_reads, qualifier_calls, route_kind, import_blocked;
static uint32_t ids[3] = {8, 9, 10};
static drmModePlaneRes resources = {3,ids};

extern "C" {
drmModePlaneResPtr drmModeGetPlaneResources(int fd)
{
    assert(fd == owner_fd);
    ++route_reads;
    return &resources;
}
void drmModeFreePlaneResources(drmModePlaneResPtr res) { assert(res == &resources); }
drmModePlanePtr drmModeGetPlane(int fd, uint32_t id)
{
    assert(fd == owner_fd && id >= 8 && id <= 10);
    static drmModePlane p{};
    p.plane_id = id;
    p.crtc_id = id==8 ? 71 : 72;
    p.fb_id = id==8 ? (route_kind==1 ? 999 : 101) : 102;
    return &p;
}
void drmModeFreePlane(drmModePlanePtr p) { assert(p); }
drmModeObjectPropertiesPtr drmModeObjectGetProperties(int fd, uint32_t object, uint32_t type)
{
    assert(fd == owner_fd && object >= 8 && object <= 10 && type == DRM_MODE_OBJECT_PLANE);
    static uint32_t prop_id = 40;
    static uint64_t value;
    value = object==10 && route_kind!=2 ? DRM_PLANE_TYPE_OVERLAY : DRM_PLANE_TYPE_PRIMARY;
    static drmModeObjectProperties info = {1,&prop_id,&value};
    return &info;
}
void drmModeFreeObjectProperties(drmModeObjectPropertiesPtr info) { assert(info); }
drmModePropertyPtr drmModeGetProperty(int fd, uint32_t id)
{
    assert(fd == owner_fd && id == 40);
    static drmModePropertyRes prop{};
    prop.name[0]='t'; prop.name[1]='y'; prop.name[2]='p'; prop.name[3]='e';
    return &prop;
}
void drmModeFreeProperty(drmModePropertyPtr p) { assert(p); }

int duo_qualify_owned_offscreen(const duo_owner_snapshot *s)
{
    ++qualifier_calls;
    assert(s && s->primary_fd == owner_fd && s->render_fd == renderer_fd);
    assert(s->top_plane==8 && s->top_crtc==71 && s->bottom_plane==9 && s->bottom_crtc==72);
    assert(!s->pending_flips && s->leased_screen==-1 && s->modifier==modifier);
    return import_blocked ? 2 : 0;
}
}

static void run(const banana::Display& d, int fd, bool enabled,
                duo_owner_result expected, int reads, int qualifiers)
{
    const int prior_reads = route_reads, prior_qualifier = qualifier_calls;
    const int before_owner = fcntl(owner_fd,F_GETFD), before_renderer = fcntl(renderer_fd,F_GETFD);
    assert(d.easyCastOffscreenTrial(fd, modifier, enabled) == expected);
    assert(route_reads == prior_reads+reads && qualifier_calls == prior_qualifier+qualifiers);
    assert(fcntl(owner_fd,F_GETFD) == before_owner && fcntl(renderer_fd,F_GETFD) == before_renderer);
}

int main()
{
    using Peer = banana::EasyCastFixturePeer;
    int p[2], r[2], unsafe[2];
    assert(pipe2(p,O_CLOEXEC)==0 && pipe2(r,O_CLOEXEC)==0 && pipe(unsafe)==0);
    owner_fd=p[0]; renderer_fd=r[0];
    banana::Display owner;
    Peer::seed(owner,owner_fd);
    run(owner,renderer_fd,false,DUO_OWNER_UNAVAILABLE,0,0);
    run(owner,-1,true,DUO_OWNER_UNAVAILABLE,0,0);
    run(owner,owner_fd,true,DUO_OWNER_UNQUALIFIED,0,0);
    run(owner,unsafe[0],true,DUO_OWNER_FD_POLICY,0,0);
    Peer::state(owner,1,-1,0,false); run(owner,renderer_fd,true,DUO_OWNER_DISPLAY_BUSY,0,0);
    Peer::state(owner,0,0,0,false); run(owner,renderer_fd,true,DUO_OWNER_DISPLAY_BUSY,0,0);
    Peer::state(owner,0,1,0,false); run(owner,renderer_fd,true,DUO_OWNER_DISPLAY_BUSY,0,0);
    Peer::state(owner,0,-1,1,false); run(owner,renderer_fd,true,DUO_OWNER_DISPLAY_BUSY,0,0);
    Peer::state(owner,0,-1,0,true); run(owner,renderer_fd,true,DUO_OWNER_DISPLAY_BUSY,0,0);
    Peer::state(owner,0,-1,0,false);
    Peer::stale(owner,true); run(owner,renderer_fd,true,DUO_OWNER_UNAVAILABLE,0,0);
    Peer::stale(owner,false);
    route_kind=1; run(owner,renderer_fd,true,DUO_OWNER_UNQUALIFIED,1,0);
    route_kind=2; run(owner,renderer_fd,true,DUO_OWNER_UNQUALIFIED,1,0);
    route_kind=0;
    import_blocked=1; run(owner,renderer_fd,true,DUO_OWNER_UNQUALIFIED,1,1);
    import_blocked=0; run(owner,renderer_fd,true,DUO_OWNER_OK,1,1);
    Peer::disarm(owner);
    assert(!close(p[0]) && !close(p[1]) && !close(r[0]) && !close(r[1]) &&
           !close(unsafe[0]) && !close(unsafe[1]));
    puts("EasyCast synthetic cohort: 14 Display-to-qualifier cases; no hardware or ROM");
}
