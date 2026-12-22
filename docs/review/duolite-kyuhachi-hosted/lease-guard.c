#include <assert.h>
#include <dlfcn.h>
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
int main(void) {
    void *lib=dlopen("libSDL2-2.0.so.0",RTLD_NOW|RTLD_LOCAL);
    int (*init)(unsigned);
    const char *(*err)(void);
    if (!lib) { fprintf(stderr, "%s\n",dlerror()); return 2; }
    init=dlsym(lib,"SDL_Init"); err=dlsym(lib,"SDL_GetError");
    assert(init && err);
    setenv("SDL_VIDEODRIVER","offscreen",1);
    setenv("SDL_BANANA_PANELS","top",1);
    setenv("SDL_BANANA_TOP","DSI-1",1);
    setenv("SDL_BANANA_TOP_ROTATION","270",1);
    setenv("BANANA_SDL_LEASED_TOP","1",1);
    unsetenv("BANANA_DRM_LEASE_FD");
    assert(init(0x20)<0 && strstr(err(),"requires one inherited DRM lease"));
    printf("missing lease: %s\n",err());
    setenv("BANANA_DRM_LEASE_FD","bogus",1);
    assert(init(0x20)<0 && strstr(err(),"malformed inherited DRM lease"));
    printf("malformed lease: %s\n",err());
    setenv("BANANA_DRM_LEASE_FD","99999",1);
    assert(init(0x20)<0 && strstr(err(),"inherited DRM lease is closed"));
    printf("closed lease: %s\n",err());
    int fd=open("/dev/null",O_RDONLY);
    assert(fd>=3);
    char id[24]; snprintf(id,sizeof id,"%d",fd);
    setenv("BANANA_DRM_LEASE_FD",id,1);
    assert(init(0x20)<0 && strstr(err(),"not an active DRM lease"));
    assert(fcntl(fd,F_GETFD)>=0);
    printf("non-DRM lease: %s; inherited descriptor preserved\n",err());
    close(fd);
    return dlclose(lib)!=0;
}
