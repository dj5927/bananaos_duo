/* SPDX-License-Identifier: GPL-3.0-or-later
 * Fixture for exact function extracted from the patched BananaFront KMS C.
 * DRM functions return fabricated objects. No device is opened. */
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
typedef struct { uint32_t count,objects[8]; } *drmModeObjectListPtr;
typedef struct { uint32_t crtc_id; } *drmModePlanePtr;
enum { DRM_MODE_OBJECT_PLANE=1, DRM_PLANE_TYPE_OVERLAY=0, DRM_PLANE_TYPE_PRIMARY=1 };
static uint32_t sample[9], extra_plane_crtc;
static unsigned extra_type;
static bool lookup_missing,type_missing;
static int freed;
static drmModeObjectListPtr drmModeGetLease(int fd)
{
    if(fd!=9)return NULL;
    drmModeObjectListPtr p=malloc(sizeof *p);
    if (p) {
      p->count=sample[0];
      for(unsigned i=0;i<8;++i)p->objects[i]=sample[i+1];
    }
    return p;
}
static drmModePlanePtr drmModeGetPlane(int fd,uint32_t id)
{
    if(fd!=9 || id!=44 || lookup_missing)return NULL;
    drmModePlanePtr p=malloc(sizeof *p);
    if(p)p->crtc_id=extra_plane_crtc;
    return p;
}
static void drmModeFreePlane(drmModePlanePtr p) { free(p); ++freed; }
static void drmFree(void *p) { free(p); ++freed; }
static uint32_t prop(uint32_t id,uint32_t type,const char *name)
{ (void)id; (void)type; (void)name; return type_missing?0:99; }
static uint64_t propval(uint32_t id,uint32_t type,const char *name)
{ (void)id; (void)type; (void)name; return extra_type; }
#include "exact-bf-lease.inc"
#define CHECK(c) do{if(!(c)){fprintf(stderr,"line=%d\n",__LINE__);return 79;}}while(0)
int main(void)
{
    sample[0]=3; sample[1]=11; sample[2]=22; sample[3]=33;
    CHECK(duo_lease_matches(9,11,22,33) && freed==1);
    CHECK(!duo_lease_matches(8,11,22,33));
    CHECK(!duo_lease_matches(9,11,0,33));
    CHECK(!duo_lease_matches(9,11,22,22));
    CHECK(!duo_lease_matches(9,55,22,33));
    sample[0]=4;sample[4]=44;
    CHECK(duo_lease_matches(9,11,22,33));
    extra_plane_crtc=22;
    CHECK(duo_lease_matches(9,11,22,33));
    extra_plane_crtc=55;CHECK(!duo_lease_matches(9,11,22,33));
    extra_plane_crtc=0;extra_type=DRM_PLANE_TYPE_PRIMARY;
    CHECK(!duo_lease_matches(9,11,22,33));
    extra_type=DRM_PLANE_TYPE_OVERLAY;
    type_missing=true;CHECK(!duo_lease_matches(9,11,22,33));type_missing=false;
    lookup_missing=true;CHECK(!duo_lease_matches(9,11,22,33));lookup_missing=false;
    sample[4]=22;CHECK(!duo_lease_matches(9,11,22,33));
    sample[4]=0;CHECK(!duo_lease_matches(9,11,22,33));
    sample[0]=7;CHECK(!duo_lease_matches(9,11,22,33));
    puts("BANANAFRONT_DUO_LEASE_OBJECTS_OK cases=14 ioctl=mock");
    return 0;
}
