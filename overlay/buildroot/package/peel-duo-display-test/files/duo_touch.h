/* SPDX-License-Identifier: MIT */
#ifndef PEEL_DUO_TOUCH_H
#define PEEL_DUO_TOUCH_H
/* Input is a calibrated lower-panel touch, output is a pixel in the guest atlas.
 * The upper panel's scanout rotation must not be applied here. */
static inline int duo_lower_touch(int x,int y,int min_x,int max_x,int min_y,int max_y,
                                  int panel_w,int panel_h,int sx,int sy,int sw,int sh,
                                  double *fx,double *fy) {
    if (!fx || !fy || max_x<=min_x || max_y<=min_y ||
        x<min_x || x>max_x || y<min_y || y>max_y ||
        panel_w<2 || panel_h<2 || sx<0 || sy<0 || sw<2 || sh<2) return 0;
    int dw=panel_w,dh=panel_h;
    if ((double)dw * sh > (double)dh * sw) dw=(int)((double)dh*sw/sh);
    else dh=(int)((double)dw*sh/sw);
    if (dw<2 || dh<2) return 0;
    const int dx=(panel_w-dw)/2,dy=(panel_h-dh)/2;
    const double px=((double)x-min_x)/((double)max_x-min_x)*(panel_w-1);
    const double py=((double)y-min_y)/((double)max_y-min_y)*(panel_h-1);
    if (px<dx || py<dy || px>dx+dw-1 || py>dy+dh-1) return 0;
    *fx=sx+(px-dx)*(sw-1)/(dw-1);
    *fy=sy+(py-dy)*(sh-1)/(dh-1);
    return 1;
}
#endif
