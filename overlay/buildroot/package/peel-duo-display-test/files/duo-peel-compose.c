/* SPDX-License-Identifier: GPL-3.0-or-later */
#include <EGL/egl.h>
#include "duo_blit.h"
#include "duo-peel-compose.h"
static EGLDisplay d;
static EGLContext main_ctx, work;
static struct duo_blit shader;
static GLuint fbo[2];
int peel_duo_gl_init(void *display,void *producer) {
    d=display;main_ctx=producer;
    const EGLint ca[]={EGL_CONTEXT_CLIENT_VERSION,3,EGL_NONE};
    if (!(work=eglCreateContext(d,(EGLConfig)0,main_ctx,ca))) return 0;
    if (!eglMakeCurrent(d,0,0,work)) {eglDestroyContext(d,work);work=0;return 0;}
    int ok=duo_blit_init(&shader);
    glGenFramebuffers(2,fbo);
    int restored=eglMakeCurrent(d,0,0,main_ctx);
    return ok && fbo[0] && fbo[1] && restored;
}
int peel_duo_draw(unsigned src,int fw,int fh,const unsigned tex[2],const int w[2],const int h[2],
                 const int flip[2],int sx,int sy,int sw,int sh,int bx,int by,int bw,int bh) {
    if (!work || eglGetCurrentContext()!=main_ctx) return 0;
    /* Conservative bring-up fence: never present partially produced buffers. */
    glFinish();
    if (!eglMakeCurrent(d,0,0,work)) return 0;
    for(int i=0;i<2;i++){
        glBindFramebuffer(GL_FRAMEBUFFER,fbo[i]);
        glFramebufferTexture2D(GL_FRAMEBUFFER,GL_COLOR_ATTACHMENT0,GL_TEXTURE_2D,tex[i],0);
    }
    struct duo_target target[2]={
        {fbo[0],w[0],h[0],270,flip[0],{sx,sy,sw,sh}},
        {fbo[1],w[1],h[1],0,flip[1],{bx,by,bw,bh}}
    };
    int ok=duo_blit_pair(&shader,src,fw,fh,target);
    glFinish();
    return eglMakeCurrent(d,0,0,main_ctx) && ok;
}
void peel_duo_gl_close(void) {
    if (!work) return;
    if (eglMakeCurrent(d,0,0,work)) {
        glDeleteFramebuffers(2,fbo);duo_blit_destroy(&shader);
        eglMakeCurrent(d,0,0,main_ctx);
    }
    eglDestroyContext(d,work);work=0;
}
