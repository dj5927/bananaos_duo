/* SPDX-License-Identifier: MIT */
#define _GNU_SOURCE
#include "ui_owner_hook.h"
#include <assert.h>
#include <drm_fourcc.h>
#include <fcntl.h>
#include <stdio.h>
#include <unistd.h>
#include <xf86drmMode.h>

static int primary_fd, render_fd, mode, reads, runs;
static uint32_t plane_ids[] = { 11, 12, 13 };
static drmModePlaneRes resources = { .count_planes=3, .planes=plane_ids };

drmModePlaneResPtr drmModeGetPlaneResources(int fd)
{
    assert(fd == primary_fd);
    ++reads;
    resources.count_planes = mode==1 ? 129 : 3;
    return &resources;
}
void drmModeFreePlaneResources(drmModePlaneResPtr r) { assert(r==&resources); }
drmModePlanePtr drmModeGetPlane(int fd, uint32_t id)
{
    assert(fd == primary_fd && id >= 11 && id <= 13);
    static drmModePlane p;
    if (id == 12 && mode == 4) return NULL;
    const int top=id!=12;
    p=(drmModePlane){.plane_id=id,.crtc_id=top?71:72,.fb_id=top?101:102};
    if (top && mode==2) p.fb_id=999;
    if (id==11 && mode==7) p.plane_id=13;
    return &p;
}
void drmModeFreePlane(drmModePlanePtr p) { assert(p); }
drmModeObjectPropertiesPtr drmModeObjectGetProperties(int fd, uint32_t id, uint32_t type)
{
    assert(fd==primary_fd && id >= 11 && id <= 13 && type == DRM_MODE_OBJECT_PLANE);
    if (id==12 && mode==6) return NULL;
    static uint32_t key=90;
    static uint64_t value;
    value = (id==13 && mode!=5) || (id==12 && mode==3)
        ? DRM_PLANE_TYPE_OVERLAY : DRM_PLANE_TYPE_PRIMARY;
    static drmModeObjectProperties o;
    o=(drmModeObjectProperties){.count_props=1,.props=&key,.prop_values=&value};
    return &o;
}
void drmModeFreeObjectProperties(drmModeObjectPropertiesPtr p) { assert(p); }
drmModePropertyPtr drmModeGetProperty(int fd, uint32_t id)
{
    assert(fd==primary_fd && id==90);
    static drmModePropertyRes p={.name="type"};
    return &p;
}
void drmModeFreeProperty(drmModePropertyPtr p) { assert(p); }

enum duo_owner_result duo_try_owner_offscreen(const struct duo_owner_snapshot *s)
{
    assert(s->primary_fd == primary_fd && s->render_fd == render_fd &&
        s->top_plane==11 && s->bottom_plane==12 && s->top_crtc==71 && s->bottom_crtc==72 &&
        s->leased_screen==-1 && !s->pending_flips && s->modifier==DRM_FORMAT_MOD_LINEAR);
    ++runs;
    return DUO_OWNER_OK;
}

static void test(const struct duo_ui_owner_state *s, enum duo_owner_result expect, int reads_inc, int run_inc)
{
    const int r=reads, n=runs;
    assert(duo_ui_owner_try(s)==expect);
    assert(reads==r+reads_inc && runs==n+run_inc);
}
int main(void)
{
    int a[2], b[2], unsafe[2];
    assert(pipe2(a,O_CLOEXEC)==0 && pipe2(b,O_CLOEXEC)==0 && pipe(unsafe)==0);
    primary_fd=a[0]; render_fd=b[0];
    const struct duo_ui_owner_state s={.enable=1,.primary_fd=a[0],.render_fd=b[0],
        .leased_screen=-1,.top_crtc=71,.top_front_fb=101,.bottom_crtc=72,.bottom_front_fb=102,
        .modifier=DRM_FORMAT_MOD_LINEAR};
    struct duo_ui_owner_state q=s;
    q.enable=0; test(&q,DUO_OWNER_UNAVAILABLE,0,0);
    q=s; q.render_fd=-1; test(&q,DUO_OWNER_UNAVAILABLE,0,0);
    q=s; q.leased_screen=0; test(&q,DUO_OWNER_DISPLAY_BUSY,0,0);
    q=s; q.pending_flips=1; test(&q,DUO_OWNER_DISPLAY_BUSY,0,0);
    q=s; q.bottom_crtc=q.top_crtc; test(&q,DUO_OWNER_UNQUALIFIED,0,0);
    q=s; q.bottom_front_fb=q.top_front_fb; test(&q,DUO_OWNER_UNQUALIFIED,0,0);
    q=s; q.modifier=DRM_FORMAT_MOD_INVALID; test(&q,DUO_OWNER_UNQUALIFIED,0,0);
    q=s; q.render_fd=unsafe[0]; test(&q,DUO_OWNER_FD_POLICY,0,0);
    for(mode=1; mode<=7; ++mode)
        test(&s,DUO_OWNER_UNQUALIFIED,1,0);
    mode=0; test(&s,DUO_OWNER_OK,1,1);
    assert(!close(a[0]) && !close(a[1]) && !close(b[0]) && !close(b[1]) &&
           !close(unsafe[0]) && !close(unsafe[1]));
    puts("UI owner hook: 16 cases; no lease fallback or ownership changes");
    return 0;
}
