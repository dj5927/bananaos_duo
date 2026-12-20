/* SPDX-License-Identifier: MIT */
#define _GNU_SOURCE
#include "duo_blit.h"
#include <EGL/egl.h>
#include <EGL/eglext.h>
#include <GLES2/gl2ext.h>
#include <fcntl.h>
#include <gbm.h>
#include <drm_fourcc.h>
#include <xf86drmMode.h>
#include <stdio.h>
#include <stdint.h>
#include <string.h>
#include <unistd.h>

struct panel { const char *name; int turn; drmModeModeInfo mode; };
static int find_panels(int fd, struct panel p[2]) {
    drmModeRes *rs=drmModeGetResources(fd);
    if(!rs) return 0;
    for(int i=0;i<rs->count_connectors;i++) {
        drmModeConnector *c=drmModeGetConnector(fd,rs->connectors[i]);
        if(!c) continue;
        const char *type=drmModeGetConnectorTypeName(c->connector_type);
        char name[32]; snprintf(name,sizeof name,"%s-%u",type?type:"unknown",c->connector_type_id);
        if(c->connection==DRM_MODE_CONNECTED && c->count_modes>0) {
            for(int k=0;k<2;k++) if(!strcmp(name,p[k].name)) {
                int mode=0;
                for(int j=0;j<c->count_modes;j++) if(c->modes[j].type&DRM_MODE_TYPE_PREFERRED) {mode=j;break;}
                p[k].mode=c->modes[mode];
            }
        }
        drmModeFreeConnector(c);
    }
    drmModeFreeResources(rs);
    return p[0].mode.hdisplay && p[0].mode.vdisplay && p[1].mode.hdisplay && p[1].mode.vdisplay;
}
/* Render into a linear, exportable BO at physical mode size. No KMS commit or page flip. */
static int panel_bo(struct gbm_device *gbm,EGLDisplay d,const struct duo_blit *blit,
                    const struct panel *p,GLuint input,int row) {
    int w=p->mode.hdisplay,h=p->mode.vdisplay,ok=0,fd=-1;
    GLuint tex=0,fbo=0;
    EGLImageKHR image=EGL_NO_IMAGE_KHR;
    struct gbm_bo *bo=gbm_bo_create(gbm,w,h,GBM_FORMAT_XRGB8888,
        GBM_BO_USE_SCANOUT|GBM_BO_USE_RENDERING|GBM_BO_USE_LINEAR);
    PFNEGLCREATEIMAGEKHRPROC create=(PFNEGLCREATEIMAGEKHRPROC)eglGetProcAddress("eglCreateImageKHR");
    PFNEGLDESTROYIMAGEKHRPROC destroy=(PFNEGLDESTROYIMAGEKHRPROC)eglGetProcAddress("eglDestroyImageKHR");
    PFNGLEGLIMAGETARGETTEXTURE2DOESPROC bind=(PFNGLEGLIMAGETARGETTEXTURE2DOESPROC)eglGetProcAddress("glEGLImageTargetTexture2DOES");
    if(!bo || !create || !destroy || !bind || gbm_bo_get_plane_count(bo)!=1) goto out;
    uint64_t mod=gbm_bo_get_modifier(bo);
    if(mod!=DRM_FORMAT_MOD_LINEAR && mod!=DRM_FORMAT_MOD_INVALID) goto out;
    fd=gbm_bo_get_fd(bo);
    if(fd<0) goto out;
    const EGLint attr[]={EGL_WIDTH,w,EGL_HEIGHT,h,EGL_LINUX_DRM_FOURCC_EXT,DRM_FORMAT_XRGB8888,
        EGL_DMA_BUF_PLANE0_FD_EXT,fd,EGL_DMA_BUF_PLANE0_PITCH_EXT,(EGLint)gbm_bo_get_stride(bo),
        EGL_DMA_BUF_PLANE0_OFFSET_EXT,(EGLint)gbm_bo_get_offset(bo,0),EGL_NONE};
    image=create(d,EGL_NO_CONTEXT,EGL_LINUX_DMA_BUF_EXT,NULL,attr);
    if(image==EGL_NO_IMAGE_KHR) goto out;
    glGenTextures(1,&tex); glBindTexture(GL_TEXTURE_2D,tex); bind(GL_TEXTURE_2D,image);
    glGenFramebuffers(1,&fbo); glBindFramebuffer(GL_FRAMEBUFFER,fbo);
    glFramebufferTexture2D(GL_FRAMEBUFFER,GL_COLOR_ATTACHMENT0,GL_TEXTURE_2D,tex,0);
    ok=duo_blit_draw(blit,input,4,4,(struct duo_rect){0,row,4,2},fbo,w,h,p->turn);
    if(ok) {
        struct duo_rect fit;
        ok=duo_fit(4,2,w,h,p->turn,&fit);
        if(ok) {
            int x=fit.x+fit.w/4,y=fit.y+fit.h/4;
            unsigned char high[4]={0},low[4]={0};
            glReadPixels(x,h-1-y,1,1,GL_RGBA,GL_UNSIGNED_BYTE,high);
            glReadPixels(x,y,1,1,GL_RGBA,GL_UNSIGNED_BYTE,low);
            /* The lower crop tests varying Y; the rotated upper crop varies its source X. */
            uint32_t hval=(uint32_t)high[0]<<16 | (uint32_t)high[1]<<8 | high[2];
            uint32_t lval=(uint32_t)low[0]<<16 | (uint32_t)low[1]<<8 | low[2];
            uint32_t stride=0; void *token=NULL;
            const unsigned char *mapped=gbm_bo_map(bo,0,0,(uint32_t)w,(uint32_t)h,GBM_BO_TRANSFER_READ,&stride,&token);
            ok=glGetError()==GL_NO_ERROR && hval!=lval && mapped && stride>=(uint32_t)w*4;
            if(ok) {
                uint32_t native;
                memcpy(&native,mapped+(size_t)y*stride+(size_t)x*4,4);
                native&=0xffffff;
                const char *order=native==hval?"logical-top-first":native==lval?"logical-bottom-first":"unknown";
                printf("%s: scanout row order=%s\n",p->name,order);
                ok=native==hval || native==lval;
            }
            if(mapped) gbm_bo_unmap(bo,token);
        }
    }
out:
    printf("%s %dx%d rotation=%d: GBM/dma-buf/GLES=%s\n",p->name,w,h,p->turn,ok?"pass":"fail");
    if(fbo) glDeleteFramebuffers(1,&fbo);
    if(tex) glDeleteTextures(1,&tex);
    if(image!=EGL_NO_IMAGE_KHR) destroy(d,image);
    if(fd>=0) close(fd);
    if(bo) gbm_bo_destroy(bo);
    return ok;
}
int main(int argc,char **argv) {
    if(argc!=2 || strncmp(argv[1],"/dev/dri/card",13) || !argv[1][13] ||
       strspn(argv[1]+13,"0123456789")!=strlen(argv[1]+13)) {
        fprintf(stderr,"Usage on Duo Lite: %s /dev/dri/card0\n",argv[0]);
        return 2;
    }
    struct panel p[2]={{.name="DSI-1",.turn=270},{.name="DP-1",.turn=0}};
    int fd=open(argv[1],O_RDWR|O_CLOEXEC),ok=0;
    if(fd<0) {perror(argv[1]);return 2;}
    struct gbm_device *g=NULL;
    EGLDisplay d=EGL_NO_DISPLAY;
    EGLContext ctx=EGL_NO_CONTEXT,compile=EGL_NO_CONTEXT;
    struct duo_blit blit={0};
    GLuint input=0;
    if(!find_panels(fd,p)) {fprintf(stderr,"Connected DSI-1 and DP-1 not found\n");goto out;}
    g=gbm_create_device(fd);
    if(!g) goto out;
    d=eglGetPlatformDisplay(EGL_PLATFORM_GBM_KHR,g,NULL);
    if(d==EGL_NO_DISPLAY || !eglInitialize(d,NULL,NULL) || !eglBindAPI(EGL_OPENGL_ES_API)) goto out;
    const EGLint attr[]={EGL_CONTEXT_CLIENT_VERSION,3,EGL_NONE};
    ctx=eglCreateContext(d,EGL_NO_CONFIG_KHR,EGL_NO_CONTEXT,attr);
    if(ctx==EGL_NO_CONTEXT || !eglMakeCurrent(d,EGL_NO_SURFACE,EGL_NO_SURFACE,ctx)) goto out;
    const char *renderer=(const char *)glGetString(GL_RENDERER);
    printf("EGL driver=%s GLES renderer=%s\n",eglQueryString(d,EGL_VENDOR),renderer?renderer:"(unknown)");
    if(!renderer || (!strstr(renderer,"FD610") && !strstr(renderer,"Adreno 610") && !strstr(renderer,"Adreno (TM) 610"))) {
        fprintf(stderr,"Not an Adreno 610 renderer\n");goto out;
    }
    compile=eglCreateContext(d,EGL_NO_CONFIG_KHR,ctx,attr);
    if(compile==EGL_NO_CONTEXT || !eglMakeCurrent(d,EGL_NO_SURFACE,EGL_NO_SURFACE,compile) || !duo_blit_init(&blit)) goto out;
    /* A VAO belongs to its context. Only the shader program crosses this boundary. */
    glDeleteVertexArrays(1,&blit.vao); blit.vao=0;
    glFinish();
    if(!eglMakeCurrent(d,EGL_NO_SURFACE,EGL_NO_SURFACE,ctx) || !glIsProgram(blit.program)) goto out;
    glGenVertexArrays(1,&blit.vao);
    unsigned char pixels[64];
    for(int i=0;i<16;i++) {
        pixels[i*4]=(i>=8 && (i%4)<2)?255:0;
        pixels[i*4+1]=(i<4)?255:0;
        pixels[i*4+2]=(i>=12)?60:0;
        pixels[i*4+3]=255;
    }
    glGenTextures(1,&input); glBindTexture(GL_TEXTURE_2D,input);
    glTexImage2D(GL_TEXTURE_2D,0,GL_RGBA8,4,4,0,GL_RGBA,GL_UNSIGNED_BYTE,pixels);
    glTexParameteri(GL_TEXTURE_2D,GL_TEXTURE_MIN_FILTER,GL_NEAREST);
    glTexParameteri(GL_TEXTURE_2D,GL_TEXTURE_MAG_FILTER,GL_NEAREST);
    int top=panel_bo(g,d,&blit,&p[0],input,2);
    int bottom=panel_bo(g,d,&blit,&p[1],input,0);
    ok=top && bottom;
out:
    if(!ok) fprintf(stderr,"Duo GPU probe did not pass (EGL 0x%x). No display state changed.\n",eglGetError());
    if(eglGetCurrentContext()!=EGL_NO_CONTEXT) {
        duo_blit_destroy(&blit); if(input) glDeleteTextures(1,&input);
        eglMakeCurrent(d,EGL_NO_SURFACE,EGL_NO_SURFACE,EGL_NO_CONTEXT);
    }
    if(compile!=EGL_NO_CONTEXT) eglDestroyContext(d,compile);
    if(ctx!=EGL_NO_CONTEXT) eglDestroyContext(d,ctx);
    if(d!=EGL_NO_DISPLAY) eglTerminate(d);
    if(g) gbm_device_destroy(g);
    close(fd); return ok?0:1;
}
