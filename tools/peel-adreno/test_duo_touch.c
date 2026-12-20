/* SPDX-License-Identifier: MIT */
#include "duo_touch.h"
#include <assert.h>
#include <stdio.h>
int main(void) {
    double x,y;
    assert(duo_lower_touch(0,0,0,1279,0,959,1280,960,0,240,320,240,&x,&y));
    assert(x==0 && y==240);
    assert(duo_lower_touch(1279,959,0,1279,0,959,1280,960,0,240,320,240,&x,&y));
    assert(x==319 && y==479);
    assert(duo_lower_touch(153,115,25,281,19,211,1280,960,0,240,320,240,&x,&y));
    assert(x==159.5 && y==359.5);
    assert(!duo_lower_touch(0,479,0,1279,0,959,1280,960,0,240,200,240,&x,&y));
    assert(duo_lower_touch(639,479,0,1279,0,959,1280,960,0,240,200,240,&x,&y));
    assert(x>98 && x<101 && y>358 && y<361);
    assert(!duo_lower_touch(0,0,0,0,0,959,1280,960,0,240,320,240,&x,&y));
    assert(!duo_lower_touch(1,-1,0,1279,0,959,1280,960,0,240,320,240,&x,&y));
    puts("Duo lower touch corners, calibration, bars and range passed");
}
