/* SPDX-License-Identifier: MIT */
#ifndef DUO_BLIT_H
#define DUO_BLIT_H
#include <GLES3/gl3.h>
struct duo_rect { int x,y,w,h; };
struct duo_blit { GLuint program, vao; GLint tex, origin, dx, dy; };
/* Logical dimensions are before panel rotation; native dimensions are scanout pixels. */
int duo_fit(int sw,int sh,int native_w,int native_h,int cw,struct duo_rect *r);
/* Converts a native top-left normalized point to logical top-left. */
int duo_inverse(int cw,float u,float v,float *x,float *y);
/* Coordinates of source are GL bottom-left pixels. dst is a different FBO. */
int duo_blit_init(struct duo_blit *b);
void duo_blit_destroy(struct duo_blit *b);
int duo_blit_draw(const struct duo_blit *b,GLuint texture,int tw,int th,
                  struct duo_rect source,GLuint dst,int dw,int dh,int cw);
/* Publish only if both render targets completed. flip_y compensates for a
 * scanout allocation whose mapped row zero corresponds to GL row zero. */
struct duo_target { GLuint fbo; int w,h,cw,flip_y; struct duo_rect source; };
int duo_blit_pair(const struct duo_blit *b,GLuint texture,int tw,int th,const struct duo_target p[2]);
#endif
