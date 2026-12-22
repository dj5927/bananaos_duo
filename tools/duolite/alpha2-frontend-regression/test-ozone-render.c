/* SPDX-License-Identifier: GPL-3.0-or-later
 * Includes exact patched RetroArch GL2 implementation. No RA core, KMS or ROM. */
#include "gfx/drivers/gl2.c"
#include <EGL/egl.h>
#include <EGL/eglext.h>
#include <stdio.h>

#define CHECK(c) do { if (!(c)) { fprintf(stderr,"check failed at %d\n",__LINE__); return 79; } } while (0)
/* An accidental outside-menu viewport calculation here fails the fixture. */
float video_driver_get_aspect_ratio(void) { abort(); }
void video_viewport_get_scaled_integer(struct video_viewport *p,unsigned w,unsigned h,float a,bool k,bool down)
{ (void)p;(void)w;(void)h;(void)a;(void)k;(void)down;abort(); }
void video_viewport_get_scaled_aspect2(struct video_viewport *p,unsigned w,unsigned h,bool down,float a,float b)
{ (void)p;(void)w;(void)h;(void)down;(void)a;(void)b;abort(); }
static GLint mvp_loc;
static GLuint program,vbo;
static bool test_mvp(void *unused,const void *v)
{
   (void)unused;
   glUniformMatrix4fv(mvp_loc,1,GL_FALSE,((const math_matrix_4x4*)v)->data);
   return true;
}
static bool test_coords(void *unused,const struct video_coords *c)
{
   (void)unused;
   glBindBuffer(GL_ARRAY_BUFFER,vbo);
   glBufferData(GL_ARRAY_BUFFER,c->vertices*2*sizeof(float),c->vertex,GL_STREAM_DRAW);
   glEnableVertexAttribArray(0);
   glVertexAttribPointer(0,2,GL_FLOAT,GL_FALSE,0,(const void*)0);
   return true;
}
static GLuint shader(GLenum type,const char *src) {
   GLuint sh=glCreateShader(type);
   glShaderSource(sh,1,&src,NULL);
   glCompileShader(sh);
   GLint pass=0; glGetShaderiv(sh,GL_COMPILE_STATUS,&pass);
   return pass?sh:0;
}
static int sample(int x,int y,int r,int g,int b) {
   unsigned char px[4]={0,0,0,0};
   glReadPixels(x,y,1,1,GL_RGBA,GL_UNSIGNED_BYTE,px);
   if (px[0]==r && px[1]==g && px[2]==b && glGetError()==GL_NO_ERROR) return 1;
   fprintf(stderr,"pixel %d,%d was %u,%u,%u wanted %d,%d,%d\n",x,y,px[0],px[1],px[2],r,g,b);
   return 0;
}
int main(int argc,char **argv)
{
   CHECK(argc==1 && argv[0]);
   CHECK(setenv("LIBGL_ALWAYS_SOFTWARE","1",1)==0);
   EGLDisplay d=eglGetPlatformDisplay(EGL_PLATFORM_SURFACELESS_MESA,EGL_DEFAULT_DISPLAY,NULL);
   CHECK(d!=EGL_NO_DISPLAY && eglInitialize(d,NULL,NULL) && eglBindAPI(EGL_OPENGL_ES_API));
   EGLConfig c; EGLint n;
   const EGLint cfg[]={EGL_SURFACE_TYPE,EGL_PBUFFER_BIT,EGL_RENDERABLE_TYPE,EGL_OPENGL_ES3_BIT,
      EGL_RED_SIZE,8,EGL_GREEN_SIZE,8,EGL_BLUE_SIZE,8,EGL_NONE};
   const EGLint size[]={EGL_WIDTH,1080,EGL_HEIGHT,1920,EGL_NONE};
   const EGLint ver[]={EGL_CONTEXT_CLIENT_VERSION,3,EGL_NONE};
   CHECK(eglChooseConfig(d,cfg,&c,1,&n) && n==1);
   EGLSurface s=eglCreatePbufferSurface(d,c,size);
   EGLContext ctx=eglCreateContext(d,c,EGL_NO_CONTEXT,ver);
   CHECK(s!=EGL_NO_SURFACE && ctx!=EGL_NO_CONTEXT && eglMakeCurrent(d,s,s,ctx));
   rglgen_resolve_symbols(eglGetProcAddress);
   const char *renderer=(const char*)glGetString(GL_RENDERER);
   CHECK(renderer && strstr(renderer,"llvmpipe"));
   static const char vs[]="#version 300 es\nlayout(location=0) in vec2 a; uniform mat4 m; out vec2 uv;"
      "void main(){uv=a;gl_Position=m*vec4(a,0,1);}";
   static const char fs[]="#version 300 es\nprecision highp float;in vec2 uv;out vec4 col;"
      "void main(){col=vec4(uv.x>=0.5?1.0:0.0,uv.y>=0.5?1.0:0.0,1,1);}";
   GLuint v=shader(GL_VERTEX_SHADER,vs), f=shader(GL_FRAGMENT_SHADER,fs);
   CHECK(v && f);
   program=glCreateProgram(); glAttachShader(program,v); glAttachShader(program,f); glLinkProgram(program);
   GLint linked=0; glGetProgramiv(program,GL_LINK_STATUS,&linked); CHECK(linked);
   glUseProgram(program); glGenBuffers(1,&vbo);
   mvp_loc=glGetUniformLocation(program,"m"); CHECK(mvp_loc>=0);

   static shader_backend_t backend={.set_coords=test_coords,.set_mvp=test_mvp};
   static gl2_t gl={0};
   gl.shader=&backend; gl.video_width=1080; gl.video_height=1920;
   matrix_4x4_ortho(gl.mvp_no_rot,0,1,0,1,-1,1);
   const math_matrix_4x4 game_before=gl.mvp_no_rot;
   float quad[]={0,0, 1,0, 0,1, 1,1};
   struct video_coords coord={.vertex=quad,.vertices=4};
   gfx_display_ctx_draw_t draw={.coords=&coord,.x=100,.y=150,.width=80,.height=120,.prim_type=GFX_DISPLAY_PRIM_TRIANGLESTRIP};
   glClearColor(0,0,0,1); glClear(GL_COLOR_BUFFER_BIT);
   gfx_display_gl2_draw(&draw,&gl,1080,1920);
   CHECK(sample(111,161,0,0,255) && sample(169,258,255,255,255));
   CHECK(sample(820,111,0,0,0));
   glClear(GL_COLOR_BUFFER_BIT);

   gl.duo_ozone_active=true;
   gl2_set_viewport(&gl,1080,1920,true,true,false);
   CHECK(gl.vp.width==1920 && gl.vp.height==1080);
   gfx_display_gl2_draw(&draw,&gl,1920,1080);
   CHECK(sample(920,111,0,0,255) && sample(820,169,255,255,255));
   CHECK(sample(111,161,0,0,0));
   glClear(GL_COLOR_BUFFER_BIT);

   gfx_display_gl2_scissor_begin(&gl,1920,1080,130,900,25,20);
   /* Pass an explicit matrix too, as Ozone does for icon/thumbnail quads. */
   draw.matrix_data=&gl.mvp_no_rot;
   gfx_display_gl2_draw(&draw,&gl,1920,1080);
   gfx_display_gl2_scissor_end(&gl,1920,1080);
   CHECK(sample(910,135,0,0,255) && sample(899,135,0,0,0) && sample(910,129,0,0,0));
   CHECK(!glIsEnabled(GL_SCISSOR_TEST));
   glClear(GL_COLOR_BUFFER_BIT);

   static struct font_atlas atlas={0};
   gl2_raster_t font={.gl=&gl,.atlas=&atlas};
   float glyph[]={180.f/1920,360.f/1080,220.f/1920,360.f/1080,180.f/1920,400.f/1080};
   struct video_coords font_coords={.vertices=3,.vertex=glyph};
   gl2_set_viewport(&gl,1080,1920,true,true,false);
   gl2_raster_font_draw_vertices(&gl,&font,&font_coords);
   CHECK(sample(710,185,0,0,255) && sample(670,185,0,0,0));
   CHECK(!memcmp(&game_before,&gl.mvp_no_rot,sizeof game_before));
   gl.duo_ozone_active=false;
   glClear(GL_COLOR_BUFFER_BIT);
   gfx_display_gl2_draw(&draw,&gl,1080,1920);
   CHECK(sample(111,161,0,0,255) && sample(920,111,0,0,0));
   /* Only exact profile/mode can enter the changed GL2 branch. */
   unsetenv("BANANA_DUO_OZONE_PORTRAIT_TRIAL");
   setenv("BANANA_NATIVE_MENU_ROTATION","1",1);setenv("BANANA_TOP","DSI-1",1);
   setenv("BANANA_TOP_ROTATION","270",1);
   CHECK(!duo_ozone_portrait_enabled(1080,1920));
   setenv("BANANA_DUO_OZONE_PORTRAIT_TRIAL","1",1);
   CHECK(duo_ozone_portrait_enabled(1080,1920) && !duo_ozone_portrait_enabled(1280,960));
   setenv("BANANA_TOP","DP-1",1);
   CHECK(!duo_ozone_portrait_enabled(1080,1920));
   printf("DUO_OZONE_GL2_RENDER_OK gpu=%s actual_draw=1 actual_scissor=1 actual_font=1 untouched_transform=1\n",renderer);
   glDeleteBuffers(1,&vbo); glDeleteProgram(program); glDeleteShader(v); glDeleteShader(f);
   eglMakeCurrent(d,EGL_NO_SURFACE,EGL_NO_SURFACE,EGL_NO_CONTEXT);
   eglDestroyContext(d,ctx); eglDestroySurface(d,s); eglTerminate(d);
   return 0;
}
