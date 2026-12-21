/* SPDX-License-Identifier: MIT */
/* Host/qemu layout reference only. No DRM, GPU, ROM, or device access. */
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>

struct surface { uint32_t *pixels; unsigned w, h; };
struct rect { unsigned x, y, w, h; };
enum { BLACK=0x010101u, RED=0xdf251fu, GREEN=0x18bf54u,
       BLUE=0x1946ffu, YELLOW=0xf8d73du, OFF=0xe8efccu, ON=0x0f241du };

static uint32_t read_pixel(struct surface s,unsigned x,unsigned y) {
    return s.pixels[(size_t)y*s.w+x];
}
static void put(struct surface s,unsigned x,unsigned y,uint32_t rgba) {
    s.pixels[(size_t)y*s.w+x]=rgba;
}
static struct rect centered_fit(unsigned w,unsigned h,unsigned sw,unsigned sh) {
    unsigned tw=w, th=w*sh/sw;
    if(th>h) {tw=h*sw/sh; th=h;}
    return (struct rect){(w-tw)/2,(h-th)/2,tw,th};
}
static struct rect compose(struct surface dest,struct surface src,unsigned cw,
                           unsigned integer_scale,int bottom_first) {
    unsigned sw=cw==270?src.h:src.w,sh=cw==270?src.w:src.h;
    struct rect r = centered_fit(dest.w,dest.h,sw,sh);
    if(integer_scale) {
        const unsigned max_scale = r.w/sw < r.h/sh ? r.w/sw : r.h/sh;
        if(max_scale && integer_scale>max_scale) integer_scale=max_scale;
        if(max_scale) r=(struct rect){(dest.w-sw*integer_scale)/2,
                                     (dest.h-sh*integer_scale)/2,
                                     sw*integer_scale,sh*integer_scale};
    }
    for(unsigned y=0;y<dest.h;y++)
        for(unsigned x=0;x<dest.w;x++)
            put(dest,x,y,BLACK);
    for(unsigned y=0;y<r.h;y++) for(unsigned x=0;x<r.w;x++) {
        const unsigned rx=x*sw/r.w, ry=y*sh/r.h;
        const unsigned sx=cw==270 ? src.w-1-ry : rx;
        const unsigned sy=cw==270 ? rx : ry;
        const unsigned row=bottom_first?dest.h-1-(r.y+y):r.y+y;
        put(dest,r.x+x,row,read_pixel(src,sx,sy));
    }
    return r;
}
static struct surface surface(unsigned w,unsigned h) {
    struct surface s={calloc((size_t)w*h,sizeof(uint32_t)),w,h};
    if(!s.pixels){ fputs("allocation failed\n",stderr); exit(2); }
    return s;
}
#define CHECK(predicate) do { if(!(predicate)) { \
    fprintf(stderr,"failed: %s\n",#predicate); exit(1); \
} } while(0)
int main(void) {
    struct surface game=surface(640,480),vmu=surface(48,32);
    struct surface top=surface(1080,1920),lower=surface(1280,960);
    for(unsigned y=0;y<game.h;y++) for(unsigned x=0;x<game.w;x++)
        put(game,x,y,y<240?(x<320?RED:GREEN):(x<320?BLUE:YELLOW));
    for(unsigned y=0;y<vmu.h;y++) for(unsigned x=0;x<vmu.w;x++)
        put(vmu,x,y,(x==0 && y==0) || (x==47 && y==31)?ON:OFF);
    struct rect a=compose(top,game,270,0,0);
    CHECK(a.x==0 && a.y==240 && a.w==1080 && a.h==1440);
    CHECK(read_pixel(top,0,239)==BLACK && read_pixel(top,0,1680)==BLACK);
    CHECK(read_pixel(top,0,240)==GREEN && read_pixel(top,1079,240)==YELLOW);
    CHECK(read_pixel(top,0,1679)==RED && read_pixel(top,1079,1679)==BLUE);
    struct rect b=compose(lower,vmu,0,24,0);
    CHECK(b.x==64 && b.y==96 && b.w==1152 && b.h==768);
    CHECK(read_pixel(lower,63,96)==BLACK && read_pixel(lower,64,95)==BLACK);
    CHECK(read_pixel(lower,64,96)==ON && read_pixel(lower,87,119)==ON);
    CHECK(read_pixel(lower,88,96)==OFF && read_pixel(lower,64,120)==OFF);
    CHECK(read_pixel(lower,1215,863)==ON);
    compose(top,game,270,0,1);
    CHECK(read_pixel(top,0,1679)==GREEN && read_pixel(top,0,240)==RED);
    compose(lower,vmu,0,24,1);
    CHECK(read_pixel(lower,64,863)==ON && read_pixel(lower,64,96)==OFF);
    free(game.pixels); free(vmu.pixels); free(top.pixels); free(lower.pixels);
    puts("EasyCast layout reference: 4:3 preserved, 270 degree top, lower 48x32 VMU and both row orders verified");
    return 0;
}
