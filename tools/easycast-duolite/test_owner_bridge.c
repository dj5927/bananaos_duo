/* SPDX-License-Identifier: MIT */
#define _GNU_SOURCE
#include "owner_bridge.h"
#include <assert.h>
#include <drm_fourcc.h>
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>

#ifndef TEST_REAL_OWNER_ENTRY
static int calls, rc, expected_primary, expected_render;
int duo_qualify_owned_offscreen(const struct duo_owner_snapshot *s)
{
    ++calls;
    assert(s->primary_fd == expected_primary && s->render_fd == expected_render);
    assert(s->top_plane == 31 && s->top_crtc == 71 && s->bottom_plane == 32 && s->bottom_crtc == 72);
    assert(s->modifier == 0 && s->leased_screen == -1 && s->pending_flips == 0);
    return rc;
}
static void check(const struct duo_owner_snapshot *s, enum duo_owner_result r, int delta)
{
    const int old = calls;
    const int a = s ? fcntl(s->primary_fd,F_GETFD) : -1;
    const int b = s ? fcntl(s->render_fd,F_GETFD) : -1;
    assert(duo_try_owner_offscreen(s) == r);
    assert(calls == old+delta);
    if (s) assert(fcntl(s->primary_fd,F_GETFD) == a && fcntl(s->render_fd,F_GETFD) == b);
}
#endif

int main(void)
{
    int primary[2], render[2];
    assert(pipe2(primary,O_CLOEXEC)==0 && pipe2(render,O_CLOEXEC)==0);
    const struct duo_owner_snapshot b = {.primary_fd=primary[0],.render_fd=render[0],
        .leased_screen=-1,.top_plane=31,.top_crtc=71,.bottom_plane=32,.bottom_crtc=72,
        .modifier=DRM_FORMAT_MOD_LINEAR};
#ifdef TEST_REAL_OWNER_ENTRY
    assert(duo_try_owner_offscreen(&b) == DUO_OWNER_UNQUALIFIED);
    puts("owner-linked diagnostic entry rejected non-target board");
#else
    expected_primary=primary[0]; expected_render=render[0];
    check(NULL,DUO_OWNER_UNAVAILABLE,0);
    check(&b,DUO_OWNER_OK,1);
    rc=2; check(&b,DUO_OWNER_UNQUALIFIED,1); rc=0;
    int insecure[2]; assert(pipe(insecure)==0);
    assert(setenv("BANANA_DRM_LEASE_FD","3",1)==0);
    struct duo_owner_snapshot s=b;
    s.render_fd=-1; check(&s,DUO_OWNER_UNAVAILABLE,0);
    s=b; s.bottom_crtc=0; check(&s,DUO_OWNER_UNAVAILABLE,0);
    s=b; s.leased_screen=0; check(&s,DUO_OWNER_DISPLAY_BUSY,0);
    s.leased_screen=1; check(&s,DUO_OWNER_DISPLAY_BUSY,0);
    s=b; s.pending_flips=1; check(&s,DUO_OWNER_DISPLAY_BUSY,0);
    s=b; s.render_fd=s.primary_fd; check(&s,DUO_OWNER_UNQUALIFIED,0);
    s=b; s.bottom_plane=s.top_plane; check(&s,DUO_OWNER_UNQUALIFIED,0);
    s=b; s.bottom_crtc=s.top_crtc; check(&s,DUO_OWNER_UNQUALIFIED,0);
    s=b; s.modifier=DRM_FORMAT_MOD_INVALID; check(&s,DUO_OWNER_UNQUALIFIED,0);
    s=b; s.render_fd=insecure[0]; check(&s,DUO_OWNER_FD_POLICY,0);
    assert(close(insecure[0])==0);
    check(&s,DUO_OWNER_FD_POLICY,0);
    assert(close(insecure[1])==0);
    puts("owner bridge fixtures: 14 cases, scoped handoff and unchanged borrowed descriptors");
#endif
    assert(close(primary[0])==0 && close(primary[1])==0 &&
           close(render[0])==0 && close(render[1])==0);
    return 0;
}
