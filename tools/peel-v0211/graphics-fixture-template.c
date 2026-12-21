/* SPDX-License-Identifier: GPL-3.0-or-later
 * Headless Libretro callback startup using only the installed synthetic pattern.
 * No emulator core, game input file, DRM device, or real panel is used.
 */
#include <EGL/egl.h>
#include <GLES3/gl3.h>
#include <dlfcn.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include "libretro.h"
#include "duo-peel-compose.h"

#define CHECK(x) do { if (!(x)) { fprintf(stderr, "%s:%d: %s\n", __FILE__, __LINE__, #x); exit(1); } } while (0)

/* Link the exact patched public frontend display callbacks without
 * letting the test acquire a display, interpret any content or open DRM. */
static struct screen { struct { int hdisplay,vdisplay; } mode;
    unsigned plane,crtc,p_crtc,p_sx,p_sy,p_sw,p_sh,p_cx,p_cy,p_cw,p_ch,p_rot,rot_0;
} scr[2];
static struct { unsigned tex; } bufs[1],top_panel[1],duo_lower_panel[1];
static int PW=1080,PH=1920,FW=400,FH=480,duo_rows[2],panel_fit[1];
enum { FIT_ASPECT=2 };
typedef struct { uint64_t prop[2][11]; } drmModeAtomicReq;
static int drmModeAtomicAddProperty(drmModeAtomicReq *r,unsigned object,unsigned property,uint64_t value) {
    CHECK(object>0 && object<3 && property>0 && property<11);
    r->prop[object-1][property]=value;
    return 0;
}
static void die(const char *why) { fprintf(stderr,"%s\n",why); exit(1); }

/* FRONTEND_EXACT_CALLBACKS */
static GLuint fbo;
static unsigned nframes, polls;
static bool pressed;
static struct retro_hw_render_callback hooks;
static uintptr_t get_fbo(void) { return fbo; }
static bool env(unsigned cmd, void *arg) {
    if (cmd != RETRO_ENVIRONMENT_SET_HW_RENDER) return false;
    struct retro_hw_render_callback *h = arg;
    CHECK(h->context_type == RETRO_HW_CONTEXT_OPENGLES3 && h->bottom_left_origin);
    CHECK(h->context_reset && h->context_destroy);
    h->get_current_framebuffer = get_fbo;
    h->get_proc_address = (retro_hw_get_proc_address_t)eglGetProcAddress;
    hooks = *h;
    return true;
}
static void poll_input(void) { ++polls; }
static int16_t input(unsigned port, unsigned device, unsigned index, unsigned id) {
    CHECK(port == 0 && device == RETRO_DEVICE_POINTER && index == 0);
    if (id == RETRO_DEVICE_ID_POINTER_PRESSED) return pressed;
    if (id == RETRO_DEVICE_ID_POINTER_X) return 0;
    if (id == RETRO_DEVICE_ID_POINTER_Y) return 16384;
    return 0;
}
static void video(const void *p, unsigned w, unsigned h, size_t pitch) {
    CHECK(p == RETRO_HW_FRAME_BUFFER_VALID && w == 400 && h == 480 && pitch == 0);
    ++nframes;
}
static void pixel(int x,int y,int r,int g,int b) {
    unsigned char rgba[4]={0};
    glReadPixels(x,y,1,1,GL_RGBA,GL_UNSIGNED_BYTE,rgba);
    CHECK(glGetError() == GL_NO_ERROR);
    CHECK(abs(rgba[0]-r)<=1 && abs(rgba[1]-g)<=1 && abs(rgba[2]-b)<=1);
}
static void image(GLuint tex,int w,int h) {
    glBindTexture(GL_TEXTURE_2D,tex);
    glTexParameteri(GL_TEXTURE_2D,GL_TEXTURE_MIN_FILTER,GL_NEAREST);
    glTexParameteri(GL_TEXTURE_2D,GL_TEXTURE_MAG_FILTER,GL_NEAREST);
    glTexImage2D(GL_TEXTURE_2D,0,GL_RGBA8,w,h,0,GL_RGBA,GL_UNSIGNED_BYTE,NULL);
}
static void use(GLuint fb,GLuint tex) {
    glBindFramebuffer(GL_FRAMEBUFFER,fb);
    glFramebufferTexture2D(GL_FRAMEBUFFER,GL_COLOR_ATTACHMENT0,GL_TEXTURE_2D,tex,0);
    CHECK(glCheckFramebufferStatus(GL_FRAMEBUFFER) == GL_FRAMEBUFFER_COMPLETE);
}
#define LOAD(sym,type) type *sym = (type *)dlsym(plugin,#sym); CHECK(sym)
typedef void fn0(void);
typedef void set_env(retro_environment_t);
typedef void set_video(retro_video_refresh_t);
typedef void set_poll(retro_input_poll_t);
typedef void set_input(retro_input_state_t);
typedef bool fn_load(const struct retro_game_info *);
typedef void fn_info(struct retro_system_av_info *);

int main(int argc,char **argv) {
    CHECK(argc == 2);
    EGLDisplay d=eglGetPlatformDisplay(0x31DD,EGL_DEFAULT_DISPLAY,NULL);
    EGLint attrs[]={EGL_CONTEXT_CLIENT_VERSION,3,EGL_NONE};
    CHECK(d != EGL_NO_DISPLAY && eglInitialize(d,NULL,NULL) && eglBindAPI(EGL_OPENGL_ES_API));
    EGLContext context=eglCreateContext(d,(EGLConfig)0,EGL_NO_CONTEXT,attrs);
    CHECK(context != EGL_NO_CONTEXT && eglMakeCurrent(d,EGL_NO_SURFACE,EGL_NO_SURFACE,context));
    CHECK(peel_duo_gl_init(d,context));
    printf("surfaceless GLES: %s\n",glGetString(GL_RENDERER));
    void *plugin=dlopen(argv[1],RTLD_NOW|RTLD_LOCAL);
    CHECK(plugin);
    LOAD(retro_set_environment,set_env);
    LOAD(retro_set_video_refresh,set_video);
    LOAD(retro_set_input_poll,set_poll);
    LOAD(retro_set_input_state,set_input);
    LOAD(retro_init,fn0);
    LOAD(retro_load_game,fn_load);
    LOAD(retro_run,fn0);
    LOAD(retro_get_system_av_info,fn_info);
    LOAD(retro_unload_game,fn0);
    LOAD(retro_deinit,fn0);
    retro_set_environment(env);
    retro_set_video_refresh(video);
    retro_set_input_poll(poll_input);
    retro_set_input_state(input);
    retro_init();
    CHECK(retro_load_game(NULL));
    hooks.context_reset();
    struct retro_system_av_info v={0};
    retro_get_system_av_info(&v);
    CHECK(v.geometry.base_width==400 && v.geometry.base_height==480);
    GLuint tex[3], fb[2];
    glGenTextures(3,tex); glGenFramebuffers(2,fb); fbo=fb[0];
    int w[]={1080,1280}, h[]={1920,960}, flip[]={0,0};
    image(tex[0],400,480); image(tex[1],w[0],h[0]); image(tex[2],w[1],h[1]);
    use(fbo,tex[0]);
    retro_run();
    CHECK(nframes==1 && polls==1);
    pixel(199,120,15,46,71);
    pressed=true;
    retro_run();
    CHECK(nframes==2 && polls==2);
    pixel(199,120,255,255,255);

    /* FRONTEND_TEST_CALL */
    CHECK(eglGetCurrentContext()==context);
    use(fb[1],tex[1]);
    pixel(270,480,255,0,0); pixel(810,480,0,0,255);
    pixel(270,1440,0,255,0); pixel(810,1440,255,255,0);
    use(fb[1],tex[2]);
    pixel(80,40,255,0,255); pixel(1200,920,0,255,255); pixel(640,480,255,255,255);
    hooks.context_destroy();
    retro_unload_game(); retro_deinit(); CHECK(dlclose(plugin)==0);
    peel_duo_gl_close();
    glDeleteFramebuffers(2,fb); glDeleteTextures(3,tex);
    CHECK(eglMakeCurrent(d,EGL_NO_SURFACE,EGL_NO_SURFACE,EGL_NO_CONTEXT));
    CHECK(eglDestroyContext(d,context)); CHECK(eglTerminate(d));
    puts("PEEL0211_GRAPHICS_CALLBACK_OK exact_frontend=yes synthetic_frames=2 physical_adreno=not_tested");
    return 0;
}
