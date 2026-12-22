#include <SDL.h>
#include <dlfcn.h>
#include <fcntl.h>
#include <stdlib.h>
#include <stdio.h>
#include <unistd.h>
static unsigned frames;
void SDL_RenderPresent(SDL_Renderer *r) {
 static void(*real)(SDL_Renderer*); if(!real)real=dlsym(RTLD_NEXT,"SDL_RenderPresent"); real(r); ++frames;
    if(frames==240 || frames==600){const char* s=getenv("QA_RUN"); if(s){char fn[2048]; if(snprintf(fn,sizeof(fn),"%s/frame-%u.bmp",s,frames)>0){SDL_Surface *out=SDL_CreateRGBSurfaceWithFormat(0,320,240,32,SDL_PIXELFORMAT_ARGB8888); if(out){SDL_Rect rect={0,0,320,240}; if(SDL_RenderReadPixels(r,&rect,out->format->format,out->pixels,out->pitch)==0) SDL_SaveBMP(out,fn); SDL_FreeSurface(out);}}}}
 const char *p=getenv("SAVEQA_FRAMES"); if(p && !(frames%4)){int f=open(p,O_CREAT|O_APPEND|O_WRONLY|O_CLOEXEC,0600);if(f>=0){dprintf(f,"%u\n",frames);close(f);}}
 const char *s=getenv("SAVEQA_KEY"); if(s && *s && frames>=60 && frames<=1200 && frames%60<5){SDL_Event e={0};e.type=(frames%60==0)?SDL_KEYDOWN:SDL_KEYUP;e.key.state=(e.type==SDL_KEYDOWN)?SDL_PRESSED:SDL_RELEASED;e.key.keysym.scancode=SDL_SCANCODE_RETURN;e.key.keysym.sym=SDLK_RETURN;SDL_PushEvent(&e);}
}
