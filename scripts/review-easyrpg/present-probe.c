#define _GNU_SOURCE
typedef void SDL_Renderer;
#include <dlfcn.h>
#include <fcntl.h>
#include <stdlib.h>
#include <stdio.h>
#include <unistd.h>
void SDL_RenderPresent(SDL_Renderer *r) {
    static void (*next)(SDL_Renderer *);
    static unsigned n;
    if (!next) next = dlsym(RTLD_NEXT, "SDL_RenderPresent");
    if (!next) _exit(88);
    next(r);
    ++n;
    if (n % 4 || n > 6000) return;
    const char *p = getenv("EASYRPG_TEST_PRESENTS");
    if (!p || !*p) return;
    int fd = open(p, O_CREAT | O_APPEND | O_WRONLY | O_CLOEXEC | O_NOFOLLOW, 0600);
    if (fd < 0) _exit(89);
    if (dprintf(fd, "%u\n", n) < 0) _exit(90);
    close(fd);
}
