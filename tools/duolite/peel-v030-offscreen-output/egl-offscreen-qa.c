/* SPDX-License-Identifier: MIT
 * Mesa software-only lab probe, no core, no production/display handoff.
 */
#define _GNU_SOURCE
#include <EGL/egl.h>
#include <EGL/eglext.h>
#include <GLES3/gl3.h>
#include "readback.h"
#include "owned_pair_api.h"
#include <errno.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/wait.h>
#include <unistd.h>

static const uint32_t colors[2][4] = {
    {0x1970af,0xa20c1e,0xc27c03,0xffcdab}, {0xd77ec9,0x59be1a,0x2287d8,0xcae2ef}
};
static void clear_rgb(uint32_t color) {
    glClearColor(((color>>16)&255)/255.0f,((color>>8)&255)/255.0f,(color&255)/255.0f, 0.25f);
    glClear(GL_COLOR_BUFFER_BIT);
}
static int draw(const struct peel_rect p[2],struct duo_ring *ring) {
    EGLDisplay d=EGL_NO_DISPLAY;
    EGLContext ctx=EGL_NO_CONTEXT;
    EGLSurface s=EGL_NO_SURFACE;
    EGLConfig cfg=NULL;
    EGLint n=0;
    GLuint fbo=0, tex=0, depth=0;
    int ok=0, current=0;
    unsigned char *rgba=malloc(PEEL_DUO_RGBA_BYTES);
    const EGLint attrib[]={EGL_SURFACE_TYPE,EGL_PBUFFER_BIT,EGL_RENDERABLE_TYPE,EGL_OPENGL_ES3_BIT,
        EGL_RED_SIZE,8,EGL_GREEN_SIZE,8,EGL_BLUE_SIZE,8,EGL_ALPHA_SIZE,8,EGL_NONE};
    const EGLint tiny[]={EGL_WIDTH,1,EGL_HEIGHT,1,EGL_NONE};
    const EGLint es3[]={EGL_CONTEXT_CLIENT_VERSION,3,EGL_NONE};
    if (!rgba || setenv("LIBGL_ALWAYS_SOFTWARE","1",1)) goto out;
    d=eglGetPlatformDisplay(EGL_PLATFORM_SURFACELESS_MESA,EGL_DEFAULT_DISPLAY,NULL);
    if (d==EGL_NO_DISPLAY || !eglInitialize(d,NULL,NULL) || !eglBindAPI(EGL_OPENGL_ES_API) ||
        !eglChooseConfig(d,attrib,&cfg,1,&n) || n!=1) goto out;
    s=eglCreatePbufferSurface(d,cfg,tiny);
    ctx=eglCreateContext(d,cfg,EGL_NO_CONTEXT,es3);
    if (s==EGL_NO_SURFACE || ctx==EGL_NO_CONTEXT || !eglMakeCurrent(d,s,s,ctx)) goto out;
    current=1;
    const char *renderer=(const char *)glGetString(GL_RENDERER);
    if (!renderer || (!strstr(renderer,"llvmpipe") && !strstr(renderer,"softpipe"))) goto out;

    glGenTextures(1,&tex); glBindTexture(GL_TEXTURE_2D,tex);
    glTexImage2D(GL_TEXTURE_2D,0,GL_RGBA8,PEEL_DUO_W,PEEL_DUO_H,0,GL_RGBA,GL_UNSIGNED_BYTE,NULL);
    glTexParameteri(GL_TEXTURE_2D,GL_TEXTURE_MIN_FILTER,GL_NEAREST);
    glTexParameteri(GL_TEXTURE_2D,GL_TEXTURE_MAG_FILTER,GL_NEAREST);
    glGenRenderbuffers(1,&depth); glBindRenderbuffer(GL_RENDERBUFFER,depth);
    glRenderbufferStorage(GL_RENDERBUFFER,GL_DEPTH24_STENCIL8,PEEL_DUO_W,PEEL_DUO_H);
    glGenFramebuffers(1,&fbo); glBindFramebuffer(GL_FRAMEBUFFER,fbo);
    glFramebufferTexture2D(GL_FRAMEBUFFER,GL_COLOR_ATTACHMENT0,GL_TEXTURE_2D,tex,0);
    glFramebufferRenderbuffer(GL_FRAMEBUFFER,GL_DEPTH_STENCIL_ATTACHMENT,GL_RENDERBUFFER,depth);
    if (glCheckFramebufferStatus(GL_FRAMEBUFFER)!=GL_FRAMEBUFFER_COMPLETE) goto out;

    glDisable(GL_DITHER);
    glDisable(GL_SCISSOR_TEST);
    glClearDepthf(1.0f);
    glClearStencil(0);
    glClear(GL_DEPTH_BUFFER_BIT|GL_STENCIL_BUFFER_BIT);
    clear_rgb(0x010203); /* outside official logical lower rectangle */
    glEnable(GL_SCISSOR_TEST);
    for (int panel=0; panel<2; ++panel) for (int i=0; i<4; ++i) {
        int hw=p[panel].w/2, hh=p[panel].h/2;
        int logical_y=p[panel].y+(i>>1)*hh;
        glScissor(p[panel].x+(i&1)*hw,PEEL_DUO_H-logical_y-hh,hw,hh);
        clear_rgb(colors[panel][i]);
    }
    glBindBuffer(GL_PIXEL_PACK_BUFFER,0);
    glPixelStorei(GL_PACK_ALIGNMENT,1);
    glReadPixels(0,0,PEEL_DUO_W,PEEL_DUO_H,GL_RGBA,GL_UNSIGNED_BYTE,rgba);
    if (glGetError()!=GL_NO_ERROR || rgba[0]!=1 || rgba[1]!=2 || rgba[2]!=3 || rgba[3]!=64) goto out;
    if (!peel_duo_submit_readback(ring,p,rgba,PEEL_DUO_RGBA_BYTES,1)) goto out;
    fprintf(stderr,"PEEL030_EGL_FBO_OK renderer=%s alpha=64 depth_stencil=complete\n",renderer);
    ok=1;
out:
    if (current) {
        glDeleteFramebuffers(1,&fbo); glDeleteRenderbuffers(1,&depth); glDeleteTextures(1,&tex);
        eglMakeCurrent(d,EGL_NO_SURFACE,EGL_NO_SURFACE,EGL_NO_CONTEXT);
    }
    if (d!=EGL_NO_DISPLAY) {
        if (ctx!=EGL_NO_CONTEXT) eglDestroyContext(d,ctx);
        if (s!=EGL_NO_SURFACE) eglDestroySurface(d,s);
        eglTerminate(d);
    }
    eglReleaseThread();
    free(rgba);
    return ok;
}
int peel_duo_offscreen_qatest(const struct peel_rect p[2]) {
    if (!peel_duo_rects_valid(p)) return 79;
    const size_t bytes=duo_pair_bytes();
    void *memory=mmap(NULL,bytes,PROT_READ|PROT_WRITE,MAP_SHARED|MAP_ANONYMOUS,-1,0);
    if (memory==MAP_FAILED) return 79;
    struct duo_ring *ring=duo_pair_new(memory,bytes);
    pid_t child=ring ? fork() : -1;
    if (child==0) _exit(draw(p,ring)?0:79);
    int status=0, rc=79;
    pid_t waited=-1;
    if (child>0) do { waited=waitpid(child,&status,0); } while (waited<0 && errno==EINTR);
    uint32_t *top=NULL,*bottom=NULL;
    if (waited!=child || child<=0 || !WIFEXITED(status) || WEXITSTATUS(status)) goto out;
    top=malloc(PEEL_TOP_COUNT*sizeof *top);
    bottom=malloc(PEEL_BOTTOM_COUNT*sizeof *bottom);
    uint64_t last=0;
    if (!top || !bottom || !duo_pair_copy(ring,&last,0,top,PEEL_TOP_COUNT,bottom,PEEL_BOTTOM_COUNT) ||
        last!=1 || duo_pair_copy(ring,&last,0,top,PEEL_TOP_COUNT,bottom,PEEL_BOTTOM_COUNT)) goto out;
    for (int panel=0;panel<2;++panel) {
        const uint32_t *pixels=panel?bottom:top;
        int w=p[panel].w,h=p[panel].h;
        for (int y=0;y<h;++y) for (int x=0;x<w;++x)
            if (pixels[y*w+x]!=colors[panel][2*(y>=h/2)+(x>=w/2)]) goto out;
    }
    puts("PEEL030_OWNER_READBACK_OK official_main=1 official_rects=2 xrgb_pixels=172800 owner_generation=1 core=no kms=no rom=no");
    rc=0;
out:
    free(top); free(bottom); munmap(memory,bytes);
    return rc;
}
