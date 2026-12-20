/* SPDX-License-Identifier: MIT */
#include "duo_blit.h"
#include <stdint.h>
#include <stdio.h>
#include <string.h>

int duo_inverse(int cw,float u,float v,float *x,float *y) {
    if (!x || !y) return 0;
    switch(cw) {
    case 0: *x=u; *y=v; return 1;
    case 90: *x=v; *y=1-u; return 1;
    case 180: *x=1-u; *y=1-v; return 1;
    case 270: *x=1-v; *y=u; return 1;
    default: return 0;
    }
}
int duo_fit(int sw,int sh,int dw,int dh,int cw,struct duo_rect *r) {
    if (!r || sw<=0 || sh<=0 || dw<=0 || dh<=0 ||
        (cw!=0 && cw!=90 && cw!=180 && cw!=270)) return 0;
    if(cw==90 || cw==270) { int t=sw; sw=sh; sh=t; }
    int w=dw,h=(int)(((int64_t)dw*sh/sw)>dh ? dh : (int64_t)dw*sh/sw);
    if((int64_t)dw*sh>(int64_t)dh*sw) w=(int)((int64_t)dh*sw/sh);
    if(w<1 || h<1) return 0;
    *r=(struct duo_rect){(dw-w)/2,(dh-h)/2,w,h};
    return 1;
}
static GLuint shader(GLenum kind,const char *src) {
    GLuint id=glCreateShader(kind);
    if(!id) return 0;
    glShaderSource(id,1,&src,NULL);
    glCompileShader(id);
    GLint ok=0;
    glGetShaderiv(id,GL_COMPILE_STATUS,&ok);
    if(ok) return id;
    char log[1024]={0}; glGetShaderInfoLog(id,sizeof log,NULL,log);
    fprintf(stderr,"Duo panel shader: %s\n",log);
    glDeleteShader(id); return 0;
}
int duo_blit_init(struct duo_blit *b) {
    static const char *vs="#version 300 es\nout vec2 uv; void main(){"
        "uv=vec2((gl_VertexID<<1)&2,gl_VertexID&2); gl_Position=vec4(uv*2.-1.,0,1);}";
    static const char *fs="#version 300 es\nprecision highp float; in vec2 uv;"
        "uniform sampler2D tex; uniform vec2 origin,dx,dy; out vec4 rgba;"
        "void main(){rgba=vec4(texture(tex,origin+uv.x*dx+uv.y*dy).rgb,1.);}";
    if(!b) return 0;
    memset(b,0,sizeof *b);
    GLuint v=shader(GL_VERTEX_SHADER,vs),f=shader(GL_FRAGMENT_SHADER,fs);
    if(v && f) {
        GLuint p=glCreateProgram();
        if(p) {
            glAttachShader(p,v); glAttachShader(p,f); glLinkProgram(p);
            GLint ok=0; glGetProgramiv(p,GL_LINK_STATUS,&ok);
            if(ok) {
                b->program=p; glGenVertexArrays(1,&b->vao);
                b->tex=glGetUniformLocation(p,"tex"); b->origin=glGetUniformLocation(p,"origin");
                b->dx=glGetUniformLocation(p,"dx"); b->dy=glGetUniformLocation(p,"dy");
            } else { char log[1024]={0}; glGetProgramInfoLog(p,sizeof log,NULL,log);
                     fprintf(stderr,"Duo panel link: %s\n",log); glDeleteProgram(p); }
        }
    }
    if(v) glDeleteShader(v);
    if(f) glDeleteShader(f);
    if(b->program && b->vao && b->tex>=0 && b->origin>=0 && b->dx>=0 && b->dy>=0) return 1;
    duo_blit_destroy(b); return 0;
}
void duo_blit_destroy(struct duo_blit *b) {
    if(!b) return;
    if(b->vao) glDeleteVertexArrays(1,&b->vao);
    if(b->program) glDeleteProgram(b->program);
    memset(b,0,sizeof *b);
}
/* GL state belongs to the presentation context; do not call on the emulator's context. */
static int draw(const struct duo_blit *b,GLuint texture,int tw,int th,
                  struct duo_rect s,GLuint dst,int dw,int dh,int cw,int flip_y) {
    struct duo_rect r;
    if(!b || !b->program || !texture || tw<=0 || th<=0 || s.x<0 || s.y<0 ||
       s.w<=0 || s.h<=0 || s.x>tw-s.w || s.y>th-s.h || !duo_fit(s.w,s.h,dw,dh,cw,&r)) return 0;
    float a,b0,c,d,e,f;
    float base=flip_y?0:1;
    if(!duo_inverse(cw,0,base,&a,&b0)||!duo_inverse(cw,1,base,&c,&d)||!duo_inverse(cw,0,1-base,&e,&f)) return 0;
    /* Clamp samples to the crop, so filtering cannot bleed across the other panel. */
    float sx=s.x+0.5f,sy=s.y+0.5f,span_x=s.w-1.0f,span_y=s.h-1.0f;
    glBindFramebuffer(GL_FRAMEBUFFER,dst);
    if(glCheckFramebufferStatus(GL_FRAMEBUFFER)!=GL_FRAMEBUFFER_COMPLETE) return 0;
    glDisable(GL_SCISSOR_TEST); glDisable(GL_DEPTH_TEST); glDisable(GL_STENCIL_TEST);
    glDisable(GL_BLEND); glDisable(GL_CULL_FACE); glDisable(GL_DITHER);
    glColorMask(GL_TRUE,GL_TRUE,GL_TRUE,GL_TRUE);
    glClearColor(0,0,0,1); glClear(GL_COLOR_BUFFER_BIT);
    glViewport(r.x,flip_y?r.y:dh-r.y-r.h,r.w,r.h);
    glUseProgram(b->program); glBindVertexArray(b->vao);
    glActiveTexture(GL_TEXTURE0); glBindTexture(GL_TEXTURE_2D,texture); glBindSampler(0,0);
    glUniform1i(b->tex,0);
    glUniform2f(b->origin,(sx+a*span_x)/tw,(sy+(1-b0)*span_y)/th);
    glUniform2f(b->dx,(c-a)*span_x/tw,(b0-d)*span_y/th);
    glUniform2f(b->dy,(e-a)*span_x/tw,(b0-f)*span_y/th);
    glDrawArrays(GL_TRIANGLES,0,3);
    return glGetError()==GL_NO_ERROR;
}

int duo_blit_draw(const struct duo_blit *b,GLuint texture,int tw,int th,
                  struct duo_rect source,GLuint dst,int dw,int dh,int cw) {
    return draw(b,texture,tw,th,source,dst,dw,dh,cw,0);
}
int duo_blit_pair(const struct duo_blit *b,GLuint texture,int tw,int th,const struct duo_target p[2]) {
    if (!p || !p[0].fbo || !p[1].fbo || p[0].fbo==p[1].fbo) return 0;
    for(int i=0;i<2;i++){
        struct duo_rect fit,s=p[i].source;
        if(s.x<0 || s.y<0 || s.w<1 || s.h<1 || tw<s.w || th<s.h ||
           s.x>tw-s.w || s.y>th-s.h || p[i].flip_y<0 || p[i].flip_y>1 ||
           !duo_fit(s.w,s.h,p[i].w,p[i].h,p[i].cw,&fit)) return 0;
    }
    for(int i=0;i<2;i++)
        if(!draw(b,texture,tw,th,p[i].source,p[i].fbo,p[i].w,p[i].h,p[i].cw,p[i].flip_y)) return 0;
    return 1;
}
