/* SPDX-License-Identifier: MIT */
#define _POSIX_C_SOURCE 200809L
#include "duo_blit.h"
#include <EGL/egl.h>
#include <stdio.h>
#include <string.h>
#define CHECK(x) do { if(!(x)){fprintf(stderr,"check failed at line %d: %s\n",__LINE__,#x);return 1;} }while(0)
static int pixel(int x,int y,const unsigned char *want) {
    unsigned char out[4]={0}; glReadPixels(x,y,1,1,GL_RGBA,GL_UNSIGNED_BYTE,out);
    if(memcmp(out,want,4)==0) return 1;
    fprintf(stderr,"pixel %d,%d: %u,%u,%u,%u; expected %u,%u,%u,%u\n",x,y,
        out[0],out[1],out[2],out[3],want[0],want[1],want[2],want[3]);return 0;
}
int main(void) {
    struct duo_rect r;
    CHECK(duo_fit(400,240,1080,1920,270,&r) && r.x==0 && r.y==60 && r.w==1080 && r.h==1800);
    CHECK(duo_fit(320,240,1280,960,0,&r) && r.x==0 && r.y==0 && r.w==1280 && r.h==960);
    CHECK(!duo_fit(1,1,16,16,45,&r));
    float x,y;
    CHECK(duo_inverse(270,0,0,&x,&y) && x==1 && y==0);
    CHECK(duo_inverse(90,0,0,&x,&y) && x==0 && y==1);
    EGLDisplay d=eglGetDisplay(EGL_DEFAULT_DISPLAY);
    CHECK(d!=EGL_NO_DISPLAY && eglInitialize(d,NULL,NULL) && eglBindAPI(EGL_OPENGL_ES_API));
    EGLint n=0;
    const EGLint conf[]={EGL_SURFACE_TYPE,EGL_PBUFFER_BIT,EGL_RENDERABLE_TYPE,EGL_OPENGL_ES3_BIT,
        EGL_RED_SIZE,8,EGL_GREEN_SIZE,8,EGL_BLUE_SIZE,8,EGL_ALPHA_SIZE,8,EGL_NONE};
    EGLConfig cfg; CHECK(eglChooseConfig(d,conf,&cfg,1,&n) && n==1);
    const EGLint size[]={EGL_WIDTH,16,EGL_HEIGHT,16,EGL_NONE};
    const EGLint es[]={EGL_CONTEXT_CLIENT_VERSION,3,EGL_NONE};
    EGLSurface surf=eglCreatePbufferSurface(d,cfg,size);
    EGLContext ctx=eglCreateContext(d,cfg,EGL_NO_CONTEXT,es);
    CHECK(surf!=EGL_NO_SURFACE && ctx!=EGL_NO_CONTEXT && eglMakeCurrent(d,surf,surf,ctx));
    static const unsigned char black[]={0,0,0,255}, red[]={255,0,0,255},green[]={0,255,0,255},
        blue[]={0,0,255,255},white[]={255,255,255,255},gray[]={85,85,85,255};
    /* Two different crops in the same source; top colors, bottom gray. Row zero is GL bottom. */
    const unsigned char atlas[]={85,85,85,255,85,85,85,255,85,85,85,255,85,85,85,255,
        255,0,0,255,0,255,0,255,0,0,255,255,255,255,255,255};
    GLuint tex; glGenTextures(1,&tex); glBindTexture(GL_TEXTURE_2D,tex);
    glTexImage2D(GL_TEXTURE_2D,0,GL_RGBA8,2,4,0,GL_RGBA,GL_UNSIGNED_BYTE,atlas);
    glTexParameteri(GL_TEXTURE_2D,GL_TEXTURE_MIN_FILTER,GL_NEAREST);
    glTexParameteri(GL_TEXTURE_2D,GL_TEXTURE_MAG_FILTER,GL_NEAREST);
    EGLContext worker=eglCreateContext(d,cfg,ctx,es);
    CHECK(worker!=EGL_NO_CONTEXT && eglMakeCurrent(d,surf,surf,worker));
    struct duo_blit blit;
    CHECK(duo_blit_init(&blit));
    glDeleteVertexArrays(1,&blit.vao); blit.vao=0; glFinish();
    CHECK(eglMakeCurrent(d,surf,surf,ctx) && glIsProgram(blit.program));
    glGenVertexArrays(1,&blit.vao);
    CHECK(blit.vao && eglDestroyContext(d,worker));
    CHECK(!duo_blit_draw(&blit,tex,2,4,(struct duo_rect){0,3,2,2},0,16,12,0));
    CHECK(duo_blit_draw(&blit,tex,2,4,(struct duo_rect){0,2,2,2},0,16,12,0));
    CHECK(pixel(0,0,black)&&pixel(2,0,red)&&pixel(13,0,green)&&pixel(2,11,blue)&&pixel(13,11,white));
    CHECK(duo_blit_draw(&blit,tex,2,4,(struct duo_rect){0,2,2,2},0,12,16,270));
    CHECK(pixel(0,0,black)&&pixel(0,2,blue)&&pixel(11,2,red)&&pixel(0,13,white)&&pixel(11,13,green));
    CHECK(duo_blit_draw(&blit,tex,2,4,(struct duo_rect){0,0,2,2},0,16,12,0));
    CHECK(pixel(2,0,gray)&&pixel(13,11,gray)&&pixel(0,0,black));
    printf("Peel Duo GLES draw, letterbox, crop isolation and rotation passed (%s)\n",glGetString(GL_RENDERER));
    duo_blit_destroy(&blit); glDeleteTextures(1,&tex);
    eglMakeCurrent(d,EGL_NO_SURFACE,EGL_NO_SURFACE,EGL_NO_CONTEXT);
    eglDestroySurface(d,surf); eglDestroyContext(d,ctx); eglTerminate(d);
    return 0;
}
