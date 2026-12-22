/* AArch64 protocol fixture, not hardware: a fake raw-DRM lease with two advertised connectors. */
#define _GNU_SOURCE
#include <assert.h>
#include <dlfcn.h>
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <sys/syscall.h>
#include <unistd.h>
#include <drm/drm.h>
#include <drm/drm_mode.h>
#include "SDL.h"
static int fixture, writes, master, width=1080, height=1920;
int ioctl(int fd,unsigned long req,...) {
    va_list args; va_start(args,req); void *ptr=va_arg(args,void*); va_end(args);
    struct stat a,b;
    if (fstat(fd,&a)||fstat(fixture,&b)||a.st_dev!=b.st_dev||a.st_ino!=b.st_ino)
        return syscall(SYS_ioctl,fd,req,ptr);
    switch (req) {
    case DRM_IOCTL_MODE_GET_LEASE: ((struct drm_mode_get_lease*)ptr)->count_objects=3; return 0;
    case DRM_IOCTL_MODE_GETRESOURCES: {
        struct drm_mode_card_res *res=ptr; res->count_connectors=2;
        if (res->connector_id_ptr) {
            unsigned *outs=(void*)(uintptr_t)res->connector_id_ptr; outs[0]=41; outs[1]=42;
        }
        return 0;
    }
    case DRM_IOCTL_MODE_GETCONNECTOR: {
        struct drm_mode_get_connector *c=ptr; c->connection=1; c->connector_type=DRM_MODE_CONNECTOR_DSI;
        c->connector_type_id=c->connector_id-40; c->encoder_id=c->connector_id+10; return 0;
    }
    case DRM_IOCTL_MODE_GETENCODER: {
        struct drm_mode_get_encoder *e=ptr; e->crtc_id=e->encoder_id+10; return 0;
    }
    case DRM_IOCTL_MODE_GETCRTC: {
        struct drm_mode_crtc *c=ptr; c->mode_valid=1; c->mode.hdisplay=width;
        c->mode.vdisplay=height; return 0;
    }
    case DRM_IOCTL_MODE_CREATE_DUMB: {
        struct drm_mode_create_dumb *d=ptr; static int id=5;
        d->handle=++id; d->pitch=d->width*4; d->size=(unsigned long)d->pitch*d->height;
        assert(ftruncate(fd,d->size)==0); return 0;
    }
    case DRM_IOCTL_MODE_MAP_DUMB: ((struct drm_mode_map_dumb*)ptr)->offset=0; return 0;
    case DRM_IOCTL_MODE_ADDFB2: ((struct drm_mode_fb_cmd2*)ptr)->fb_id=77; return 0;
    case DRM_IOCTL_MODE_ADDFB: ((struct drm_mode_fb_cmd*)ptr)->fb_id=77; return 0;
    case DRM_IOCTL_MODE_SETCRTC: {
        struct drm_mode_crtc *c=ptr; assert(c->crtc_id==61 && c->count_connectors==1);
        assert(*(unsigned*)(uintptr_t)c->set_connectors_ptr==41); writes++; return 0;
    }
    case DRM_IOCTL_SET_MASTER: master++; return -1;
    case DRM_IOCTL_MODE_RMFB: case DRM_IOCTL_MODE_DESTROY_DUMB: return 0;
    default: fprintf(stderr,"unhandled DRM ioctl 0x%lx\n",req); abort();
    }
}
int main(void) {
    fixture=memfd_create("simulated-drm-fd",0); assert(fixture>=3);
    void *lib=dlopen("libSDL2-2.0.so.0",RTLD_NOW|RTLD_LOCAL);
    if (!lib) { fprintf(stderr,"%s\n",dlerror()); return 2; }
    int (*init)(unsigned)=dlsym(lib,"SDL_Init");
    int (*mode)(int,SDL_DisplayMode*)=dlsym(lib,"SDL_GetCurrentDisplayMode");
    const char* (*err)(void)=dlsym(lib,"SDL_GetError");
    void (*quit)(void)=dlsym(lib,"SDL_Quit");
    assert(init&&mode&&err&&quit);
    setenv("SDL_VIDEODRIVER","offscreen",1);
    setenv("SDL_BANANA_PANELS","top",1);
    setenv("SDL_BANANA_TOP","DSI-1",1);
    setenv("SDL_BANANA_TOP_ROTATION","270",1);
    setenv("BANANA_SDL_LEASED_TOP","1",1);
    char id[24]; snprintf(id,sizeof id,"%d",fixture); setenv("BANANA_DRM_LEASE_FD",id,1);
    if (init(SDL_INIT_VIDEO)!=0) { fprintf(stderr,"%s\n",err()); return 3; }
    SDL_DisplayMode dm={0}; assert(mode(0,&dm)==0);
    assert(dm.w==1920&&dm.h==1080&&writes==1&&master==0);
    quit(); close(fixture); dlclose(lib);
    puts("PASS synthetic DRM lease: DSI-1 only (1 modeset, 0 full-master claims), 1080x1920 physical → 1920x1080 logical.");
}
