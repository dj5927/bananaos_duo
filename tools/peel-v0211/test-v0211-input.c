// SPDX-License-Identifier: GPL-3.0-or-later
// Official v0.2.11 pure mapping and the exact rebased frontend callbacks.
// Test-only screen geometry/in-memory events; never opens a panel or game.
#include <assert.h>
#include <stdio.h>
#include <stdint.h>
#include "libretro.h"
#include "button-map.h"
#include "duo_touch.h"

static struct { struct { int hdisplay, vdisplay; } mode; } scr[2];
static int FW=400,FH=480,PW=640,PH=480;
static int t_minx=0,t_maxx=1279,t_miny=0,t_maxy=959,t_x,t_y,t_down,menu_touch_block,screens_swapped;
static struct { int x,y,minx,maxx,miny,maxy; } top_touch = {320,240,0,639,0,479};
static int ordinary_game_touch,board_duo=1,have_auto;
static struct mapped_input mapped;
static int game_touch(void) { return ordinary_game_touch; }
static int duo_board(void) { return board_duo; }
static int top_touch_active(void) { return screens_swapped; }
static int auto_stick(unsigned id) { (void)id; return 0; }
static int auto_on(int id,int *x,int *y) { (void)id; (void)x; (void)y; return 0; }
static uint16_t auto_mask(void) { return 0; }
static void screen_rect(int panel,int *x,int *y,int *w,int *h) { assert(panel==1); *x=40;*y=240;*w=320;*h=240; }
static void panel_rect(int panel,int *x,int *y,int *w,int *h) { assert(panel==1); *x=0;*y=0;*w=PW;*h=PH; }
static int touch_frame(double *,double *);
#include "exact-frontend-input.h"

static int left(unsigned index) { return input_state(0,RETRO_DEVICE_ANALOG,RETRO_DEVICE_INDEX_ANALOG_LEFT,index); }
static int right(unsigned index) { return input_state(0,RETRO_DEVICE_ANALOG,RETRO_DEVICE_INDEX_ANALOG_RIGHT,index); }
static int pressed(void) { return input_state(0,RETRO_DEVICE_POINTER,0,RETRO_DEVICE_ID_POINTER_PRESSED); }
static int mouse(unsigned index) { return input_state(0,RETRO_DEVICE_POINTER,0,index); }
static uint16_t mask(void) { return (uint16_t)input_state(0,RETRO_DEVICE_JOYPAD,0,RETRO_DEVICE_ID_JOYPAD_MASK); }

int main(void) {
    struct map_state map = {.right_disabled=1};
    memcpy(map.config.target,map_sources,sizeof map_sources);
    map.config.target[1]=MAP_CSTICK;
    unsigned cases=0;
    for (int y=-1;y<=1;y++) for (int x=-1;x<=1;x++) {
        int magnitude = x&&y ? 23169 : 32767;
        unsigned raw = (x<0?64:x>0?128:0) | (y<0?16:y>0?32:0);
        mapped=map_sticks(&map,(uint16_t)raw,15000,-7000,0,22222,-22222);
        assert(left(0)==15000 && left(1)==-7000);
        assert(right(0)==x*magnitude && right(1)==y*magnitude && (mask()&240)==0);
        ++cases;
    }
    memcpy(map.config.target,map_sources,sizeof map_sources);
    for (unsigned row=MAP_L2_ROW;row<=MAP_R2_ROW;row++) {
        map.config.target[row]=MAP_CAMERA;
        unsigned trigger=1u<<map_sources[row];
        mapped=map_sticks(&map,(uint16_t)(trigger|1u<<RETRO_DEVICE_ID_JOYPAD_A|64u),20000,0,0,0,0);
        assert(right(0)==32767 && left(0)==20000 && (mask()&64)==64 && (mask()&256)==0);
        mapped=map_sticks(&map,256,20000,0,0,0,0); assert(right(0)==0 && !(mask()&256));
        mapped=map_sticks(&map,0,20000,0,0,0,0); assert(!(mask()&256));
        mapped=map_sticks(&map,256,20000,0,0,0,0); assert((mask()&256)==256);
        map.config.target[row]=map_sources[row];
        cases+=4;
    }
    scr[1].mode.hdisplay=1280; scr[1].mode.vdisplay=960;
    t_x=0; t_y=0; t_down=1;
    double x,y;
    assert(pressed() && touch_frame(&x,&y) && x==40 && y==240);
    assert(mouse(RETRO_DEVICE_ID_POINTER_X)<0 && mouse(RETRO_DEVICE_ID_POINTER_Y)>0); ++cases;
    t_x=t_maxx; t_y=t_maxy;
    assert(pressed() && touch_frame(&x,&y) && x==359 && y==479); ++cases;
    t_down=0; assert(!pressed()); ++cases;
    t_down=1; menu_touch_block=1; assert(!pressed()); menu_touch_block=0; ++cases;
    screens_swapped=1; ordinary_game_touch=1;
    assert(!pressed() && mouse(RETRO_DEVICE_ID_POINTER_X)==0); ++cases;
    board_duo=0; assert(pressed() && mouse(RETRO_DEVICE_ID_POINTER_Y)!=0); ++cases;
    board_duo=1; screens_swapped=0;
    scr[1].mode.vdisplay=720; t_x=0; t_y=479;
    assert(!pressed() && !touch_frame(&x,&y)); ++cases;
    t_x=639; assert(pressed() && touch_frame(&x,&y) && x>190 && x<210); ++cases;
    t_maxx=t_minx; assert(!pressed()); t_maxx=1279; ++cases;
    assert(input_state(1,RETRO_DEVICE_POINTER,0,RETRO_DEVICE_ID_POINTER_PRESSED)==0); ++cases;
    printf("PEEL0211_INPUT_OK cases=%u official_cstick=yes lower_touch_callback=yes physical_io=not_tested\n",cases);
    return 0;
}
