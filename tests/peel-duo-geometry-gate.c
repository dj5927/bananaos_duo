/* SPDX-License-Identifier: MIT
 * Offline synthetic GLES3 test of the exact dual-panel compositor. No KMS,
 * device, content, or ABI stubs. Native output readback uses GL row order.
 */
#include <EGL/egl.h>
#include <GLES3/gl3.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "duo-peel-compose.h"

#define CHECK(x) do { if (!(x)) { fprintf(stderr, \
    "%s:%d: %s (EGL=0x%x GL=0x%x)\n", __FILE__, __LINE__, #x, \
    eglGetError(), glGetError()); exit(1); } } while (0)
enum { SURFACELESS_MESA = 0x31DD };
struct rect { int x,y,w,h; };
struct frame { int w,h; struct rect src[2]; };
static const struct frame sequence[] = {
    {400,480,{{0,240,400,240},{40,0,320,240}}},
    /* At 2x the top crop begins at x=200; unused margins are sentinel black.
     * Forces logical size and origin changes rather than merely doubling pixels. */
    {800,960,{{200,480,600,360},{56,12,624,468}}},
    {600,720,{{36,360,480,288},{140,60,400,300}}},
    {400,480,{{0,240,400,240},{40,0,320,240}}}
};
static const uint8_t palette[8][3]={
    {219,34,51},{40,196,92},{44,75,200},{229,208,36},
    {115,41,218},{37,195,215},{242,124,39},{163,179,199}
};
static const uint8_t black[]={0,0,0};
static unsigned nframes, nsamples;

static void tex_image(GLuint id,int w,int h) {
    glBindTexture(GL_TEXTURE_2D,id);
    glTexParameteri(GL_TEXTURE_2D,GL_TEXTURE_MIN_FILTER,GL_NEAREST);
    glTexParameteri(GL_TEXTURE_2D,GL_TEXTURE_MAG_FILTER,GL_NEAREST);
    glTexParameteri(GL_TEXTURE_2D,GL_TEXTURE_WRAP_S,GL_CLAMP_TO_EDGE);
    glTexParameteri(GL_TEXTURE_2D,GL_TEXTURE_WRAP_T,GL_CLAMP_TO_EDGE);
    glTexImage2D(GL_TEXTURE_2D,0,GL_RGBA8,w,h,0,GL_RGBA,GL_UNSIGNED_BYTE,NULL);
    CHECK(glGetError()==GL_NO_ERROR);
}
static void attach(GLuint fb,GLuint texture) {
    glBindFramebuffer(GL_FRAMEBUFFER,fb);
    glFramebufferTexture2D(GL_FRAMEBUFFER,GL_COLOR_ATTACHMENT0,GL_TEXTURE_2D,texture,0);
    CHECK(glCheckFramebufferStatus(GL_FRAMEBUFFER)==GL_FRAMEBUFFER_COMPLETE);
}
static const uint8_t *color(int screen,int quadrant,int phase) {
    return palette[screen*4+(quadrant+phase)%4];
}
static void paint(GLuint fb,GLuint src,const struct frame *f,int phase) {
    attach(fb,src);
    glDisable(GL_DITHER);glDisable(GL_SCISSOR_TEST);
    glColorMask(GL_TRUE,GL_TRUE,GL_TRUE,GL_TRUE);
    glClearColor(0,0,0,1); glClear(GL_COLOR_BUFFER_BIT);
    glEnable(GL_SCISSOR_TEST);
    for(int screen=0;screen<2;screen++) {
        const struct rect *r=&f->src[screen];
        for(int q=0;q<4;q++) {
            const uint8_t *c=color(screen,q,phase);
            const int x=r->x+(q&1)*r->w/2, y=r->y+(q/2)*r->h/2;
            glScissor(x,y,r->w/2,r->h/2);
            glClearColor(c[0]/255.f,c[1]/255.f,c[2]/255.f,1);
            glClear(GL_COLOR_BUFFER_BIT);
        }
    }
    /* Distinct caller state: compositing must not mutate it. */
    glViewport(5,7,37,29); glScissor(9,8,7,6);
    glColorMask(GL_FALSE,GL_TRUE,GL_FALSE,GL_TRUE);
    CHECK(glGetError()==GL_NO_ERROR);
}
static void restored(EGLContext producer,GLuint fb) {
    GLint actual=0,vp[4]={0},sc[4]={0};
    GLboolean mask[4]={0};
    CHECK(eglGetCurrentContext()==producer && glIsEnabled(GL_SCISSOR_TEST));
    glGetIntegerv(GL_FRAMEBUFFER_BINDING,&actual); CHECK((GLuint)actual==fb);
    glGetIntegerv(GL_VIEWPORT,vp); CHECK(vp[0]==5&&vp[1]==7&&vp[2]==37&&vp[3]==29);
    glGetIntegerv(GL_SCISSOR_BOX,sc); CHECK(sc[0]==9&&sc[1]==8&&sc[2]==7&&sc[3]==6);
    glGetBooleanv(GL_COLOR_WRITEMASK,mask); CHECK(!mask[0]&&mask[1]&&!mask[2]&&mask[3]);
    CHECK(glGetError()==GL_NO_ERROR);
}
static void sample(int x,int y,const uint8_t *want,int screen) {
    uint8_t got[4]={0};
    glReadPixels(x,y,1,1,GL_RGBA,GL_UNSIGNED_BYTE,got);
    CHECK(glGetError()==GL_NO_ERROR);
    for(int k=0;k<3;k++) if(abs((int)got[k]-want[k])>1) {
        fprintf(stderr,"frame %u target %d at (%d,%d): %u,%u,%u != %u,%u,%u\n",
            nframes,screen,x,y,got[0],got[1],got[2],want[0],want[1],want[2]); exit(1);
    }
    ++nsamples;
}
static void verify(GLuint readfb,const GLuint out[2],const int w[2],const int h[2],
                   const int flip[2],int phase) {
    for(int s=0;s<2;s++) {
        /* Expected values derived from the four marked corners, not from duo_fit/duo_inverse. */
        attach(readfb,out[s]);
        for(int row=0;row<2;row++) for(int col=0;col<2;col++) {
            int q;
            if(s==0) q=(flip[s]?1-row:row)+2*(1-col);  /* native portrait, 270 degrees */
            else q=col+2*(flip[s]?1-row:row);           /* native landscape */
            sample((1+2*col)*w[s]/4,(1+2*row)*h[s]/4,color(s,q,phase),s);
        }
        if(!s) {sample(w[s]/2,0,black,0);sample(w[s]/2,h[s]-1,black,0);}
    }
}
static int draw(GLuint src,const struct frame *f,const GLuint out[2],
                const int w[2],const int h[2],const int flip[2],int bad) {
    const struct rect a=f->src[0],b=f->src[1];
    return peel_duo_draw(src,f->w,f->h,out,w,h,flip,a.x,a.y,a.w,a.h,
        bad ? f->w-b.w+1 : b.x,b.y,b.w,b.h);
}
static void exercise(EGLDisplay d,EGLContext ctx,int full) {
    const int denom=full?1:10;
    const int w[]={1080/denom,1280/denom},h[]={1920/denom,960/denom};
    GLuint tex[4],fb[2];
    glGenTextures(4,tex); glGenFramebuffers(2,fb);
    GLuint out[2]={tex[2],tex[3]};
    for(int s=0;s<2;s++) tex_image(out[s],w[s],h[s]);
    CHECK(peel_duo_gl_init(d,ctx)); CHECK(eglGetCurrentContext()==ctx);
    for(int bits=0;bits<4;bits++) {
        int flip[]={bits&1,(bits>>1)&1};
        for(size_t t=0;t<sizeof(sequence)/sizeof(sequence[0]);t++) {
            const struct frame *f=&sequence[t];
            /* Reallocate current producer texture, then independently replace it. */
            GLuint source=tex[(t>=2)?1:0]; const int phase=(int)(nframes%4);
            tex_image(source,f->w,f->h); paint(fb[0],source,f,phase);
            CHECK(draw(source,f,out,w,h,flip,0)); restored(ctx,fb[0]);
            verify(fb[1],out,w,h,flip,phase);
            /* Seed a different source: invalid lower bounds must not leave either panel
             * partially updated, and the next good frame must still succeed. */
            paint(fb[0],source,f,phase+1);
            CHECK(!draw(source,f,out,w,h,flip,1)); restored(ctx,fb[0]);
            verify(fb[1],out,w,h,flip,phase);
            ++nframes;
        }
    }
    glBindFramebuffer(GL_FRAMEBUFFER,fb[0]);
    peel_duo_gl_close(); restored(ctx,fb[0]);
    peel_duo_gl_close(); restored(ctx,fb[0]);
    glDeleteFramebuffers(2,fb); glDeleteTextures(4,tex);
}
int main(void) {
    EGLDisplay d=eglGetPlatformDisplay(SURFACELESS_MESA,EGL_DEFAULT_DISPLAY,NULL);
    CHECK(d!=EGL_NO_DISPLAY);
    EGLint maj,min; CHECK(eglInitialize(d,&maj,&min)); CHECK(eglBindAPI(EGL_OPENGL_ES_API));
    const EGLint attr[]={EGL_CONTEXT_CLIENT_VERSION,3,EGL_NONE};
    EGLContext ctx=eglCreateContext(d,(EGLConfig)0,EGL_NO_CONTEXT,attr);
    CHECK(ctx!=EGL_NO_CONTEXT); CHECK(eglMakeCurrent(d,EGL_NO_SURFACE,EGL_NO_SURFACE,ctx));
    printf("EGL %d.%d; %s; %s\n",maj,min,glGetString(GL_RENDERER),glGetString(GL_VERSION));
    exercise(d,ctx,0); exercise(d,ctx,1);
    CHECK(eglMakeCurrent(d,EGL_NO_SURFACE,EGL_NO_SURFACE,EGL_NO_CONTEXT));
    CHECK(eglDestroyContext(d,ctx)); CHECK(eglTerminate(d));
    printf("PASS: %u synthetic frames, %u pixel checks; reallocation, 270/0 rotation, "
           "4 row-order pairs, rejected crop, context/state restoration and close/reinit\n",nframes,nsamples);
    return 0;
}
