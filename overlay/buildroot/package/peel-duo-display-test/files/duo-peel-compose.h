/* SPDX-License-Identifier: GPL-3.0-or-later */
#pragma once
int peel_duo_gl_init(void *display,void *producer);
int peel_duo_draw(unsigned source,int fw,int fh,const unsigned texture[2],
                 const int w[2],const int h[2],const int flip[2],int sx,int sy,int sw,int sh,int bx,int by,int bw,int bh);
void peel_duo_gl_close(void);
