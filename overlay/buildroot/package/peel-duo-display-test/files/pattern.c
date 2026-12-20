/* SPDX-License-Identifier: MIT */
#include "libretro.h"
#include <GLES3/gl3.h>
static retro_environment_t env;
static retro_video_refresh_t video;
static retro_input_poll_t poll;
static retro_input_state_t input;
static struct retro_hw_render_callback hw;
static void nop(void){}
void retro_set_environment(retro_environment_t f){env=f;}
void retro_set_video_refresh(retro_video_refresh_t f){video=f;}
void retro_set_input_poll(retro_input_poll_t f){poll=f;}
void retro_set_input_state(retro_input_state_t f){input=f;}
void retro_set_audio_sample(retro_audio_sample_t f){(void)f;}
void retro_set_audio_sample_batch(retro_audio_sample_batch_t f){(void)f;}
void retro_init(void){}
void retro_deinit(void){}
void retro_unload_game(void){}
size_t retro_serialize_size(void){return 0;}
int peel_state_v1(const char *a,const char *b,int c){(void)a;(void)b;(void)c;return -1;}
bool retro_load_game(const struct retro_game_info *g){
    (void)g;
    hw=(struct retro_hw_render_callback){.context_type=RETRO_HW_CONTEXT_OPENGLES3,.context_reset=nop,
      .bottom_left_origin=true,.version_major=3,.version_minor=0,.context_destroy=nop};
    return env && env(RETRO_ENVIRONMENT_SET_HW_RENDER,&hw);
}
void retro_get_system_av_info(struct retro_system_av_info *i){
    *i=(struct retro_system_av_info){{400,480,400,480,400.f/480},{60,48000}};
}
static void rect(int x,int y,int w,int h,float r,float g,float b){
    glScissor(x,y,w,h);glClearColor(r,g,b,1);glClear(GL_COLOR_BUFFER_BIT);
}
static int coord(int value,int n){
    int v=(value+32767)*n/65534;
    return v<0?0:(v>=n?n-1:v);
}
void retro_run(void){
    poll();
    glBindFramebuffer(GL_FRAMEBUFFER,(GLuint)hw.get_current_framebuffer());
    glDisable(GL_SCISSOR_TEST);glColorMask(GL_TRUE,GL_TRUE,GL_TRUE,GL_TRUE);
    glClearColor(0,0,0,1);glClear(GL_COLOR_BUFFER_BIT);
    glEnable(GL_SCISSOR_TEST);
    rect(0,360,200,120,1,0,0);rect(200,360,200,120,0,1,0);
    rect(0,240,200,120,0,0,1);rect(200,240,200,120,1,1,0);
    rect(40,0,320,240,.06f,.18f,.28f);
    rect(40,0,80,28,1,0,1);rect(280,212,80,28,0,1,1);
    if(input(0,RETRO_DEVICE_POINTER,0,RETRO_DEVICE_ID_POINTER_PRESSED)) {
        int x=coord(input(0,RETRO_DEVICE_POINTER,0,RETRO_DEVICE_ID_POINTER_X),400);
        int y=479-coord(input(0,RETRO_DEVICE_POINTER,0,RETRO_DEVICE_ID_POINTER_Y),480);
        if(x>=40&&x<360&&y>=0&&y<240) rect(x-4,y-4,9,9,1,1,1);
    }
    glDisable(GL_SCISSOR_TEST);
    video(RETRO_HW_FRAME_BUFFER_VALID,400,480,0);
}
