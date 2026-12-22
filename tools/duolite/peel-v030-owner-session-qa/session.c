/* SPDX-License-Identifier: MIT */
/* Scoped no-ROM owner entry point: no DRM, SDL, core, save or settings. */
#define _GNU_SOURCE
#include "owned_pair.h"
#include "owned_pair_api.h"
#include <errno.h>
#include <fcntl.h>
#include <poll.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>

enum scenario { NORMAL, DISCONNECT, FORCED };
enum { TIMEOUT_MS=2200 };
struct Session {
    pid_t child;
    int to_child, from_child;
    struct duo_ring *ring;
    struct duo_owner owner;
    struct duo_touch lower;
    unsigned release_edges;
};

static int elapsed_ms(struct timespec from) {
    struct timespec now;
    if(clock_gettime(CLOCK_MONOTONIC,&now)) return TIMEOUT_MS;
    return (int)((now.tv_sec-from.tv_sec)*1000+(now.tv_nsec-from.tv_nsec)/1000000);
}
static int wait_byte(int fd,char *c) {
    struct pollfd p={fd,POLLIN,0};
    struct timespec start;
    if(clock_gettime(CLOCK_MONOTONIC,&start)) return -1;
    for (;;) {
        int remain=TIMEOUT_MS-elapsed_ms(start);
        if(remain<=0) return -1;
        int r=poll(&p,1,remain);
        if(r<0 && errno==EINTR) continue;
        if(r<=0) return -1;
        ssize_t n=read(fd,c,1);
        if(n<0 && errno==EINTR) continue;
        return (int)n; /* 0 is actual peer EOF */
    }
}
static int send_byte(int fd,char c) {
    ssize_t n;
    do { n=write(fd,&c,1); } while(n<0 && errno==EINTR);
    return n==1;
}
static void reset_lower(struct Session *s) {
    if(s->lower.down) ++s->release_edges;
    s->lower=duo_owner_touch(&s->owner,1,0,0,0);
}
static void close_fd(int *f) { if(*f>=0) { close(*f); *f=-1; } }
static int reap(struct Session *s,int *status) {
    struct timespec t;
    if(clock_gettime(CLOCK_MONOTONIC,&t)) return 0;
    while(elapsed_ms(t)<400) {
        pid_t p=waitpid(s->child,status,WNOHANG);
        if(p==s->child) {s->child=0; return 1;}
        if(p<0 && errno!=EINTR) return 0;
        struct timespec pause={0,10000000}; nanosleep(&pause,NULL);
    }
    return 0;
}
static int cleanup(struct Session *s,int *status) {
    s->owner.stopping=1;
    reset_lower(s);
    close_fd(&s->to_child); close_fd(&s->from_child);
    if(s->child>0 && !reap(s,status)) {
        /* Only the unreaped exact child PID is eligible. */
        if(kill(s->child,SIGKILL)<0 && errno!=ESRCH) return 0;
        if(!reap(s,status)) return 0;
    }
    if(s->ring) { munmap(s->ring,duo_pair_bytes()); s->ring=NULL; }
    return 1;
}
static void pattern(struct duo_pair_frame *f) {
    for(unsigned y=0;y<240;y++) {
        for(unsigned x=0;x<400;x++)
            f->top[y*400+x]=y<120 ? (x<200?0xff0000u:0x0000ffu) : (x<200?0x00ff00u:0xffff00u);
        for(unsigned x=0;x<320;x++) f->bottom[y*320+x]=x<160 ? 0xff00ffu : 0x00ffffu;
    }
}
static void child_loop(struct duo_ring *ring,int input,int reply,enum scenario how) {
    struct duo_pair_frame f={0};
    if(!duo_pair_begin(ring,&f)) _exit(81);
    pattern(&f);
    duo_pair_publish(&f,1);
    if(!send_byte(reply,'F')) _exit(82);
    int pen=0;
    for (;;) {
        char c=0;
        int n=wait_byte(input,&c);
        if(n==0) _exit(pen?85:0);
        if(n!=1) _exit(86);
        if(c=='D') {
            pen=1;
            if(!send_byte(reply,'D')) _exit(83);
            if(how==DISCONNECT) { close(reply); _exit(0); }
            if(how==FORCED) { if(raise(SIGSTOP)) _exit(88); _exit(89); }
        } else if(c=='U') {
            pen=0; if(!send_byte(reply,'U')) _exit(84);
        } else if(c=='Q') _exit(pen?87:0);
        else _exit(90);
    }
}
static int check_pair(struct Session *s) {
    const size_t n=PEEL_TOP_COUNT+PEEL_BOTTOM_COUNT;
    uint32_t *frame=malloc(n*sizeof *frame);
    if(!frame) return 0;
    uint32_t *top=frame,*bottom=frame+PEEL_TOP_COUNT;
    int ok=duo_pair_copy(s->ring,&s->owner.last_copied,0,top,PEEL_TOP_COUNT,bottom,PEEL_BOTTOM_COUNT)
      && s->owner.last_copied==1
      && top[0]==0xff0000 && top[399]==0x0000ff && top[239*400]==0x00ff00 && top[239*400+399]==0xffff00
      && bottom[0]==0xff00ff && bottom[319]==0x00ffff && bottom[239*320]==0xff00ff && bottom[239*320+319]==0x00ffff;
    free(frame); return ok;
}
static int run(enum scenario how) {
    struct Session s={.to_child=-1,.from_child=-1};
    int c[2]={-1,-1}, a[2]={-1,-1}, status=-1, ok=0;
    void *m=mmap(NULL,duo_pair_bytes(),PROT_READ|PROT_WRITE,MAP_ANONYMOUS|MAP_SHARED,-1,0);
    if(m==MAP_FAILED) return 78;
    s.ring=duo_pair_new(m,duo_pair_bytes());
    if(!s.ring) { munmap(m,duo_pair_bytes()); return 78; }
    if(pipe2(c,O_CLOEXEC)||pipe2(a,O_CLOEXEC)) goto out;
    s.child=fork();
    if(s.child==0) {
        close(c[1]); close(a[0]);
        child_loop(s.ring,c[0],a[1],how);
    }
    if(s.child<0) goto out;
    close_fd(&c[0]);close_fd(&a[1]);
    s.to_child=c[1]; c[1]=-1; s.from_child=a[0]; a[0]=-1;
    char x=0;
    if(wait_byte(s.from_child,&x)!=1 || x!='F' || !check_pair(&s)) goto out;
    if(duo_owner_touch(&s.owner,0,1,10,10).down) goto out; /* top never forward */
    s.lower=duo_owner_touch(&s.owner,1,1,639,479);
    if(!s.lower.down || !send_byte(s.to_child,'D') || wait_byte(s.from_child,&x)!=1 || x!='D') goto out;
    if(how==NORMAL) {
        reset_lower(&s);
        if(!send_byte(s.to_child,'U') || wait_byte(s.from_child,&x)!=1 || x!='U' || !send_byte(s.to_child,'Q')) goto out;
    } else if(how==DISCONNECT) {
        if(wait_byte(s.from_child,&x)!=0) goto out;
    } else {
        /* Observe stopped child, rather than assuming it from a timer. */
        struct timespec start; int stopped=0;
        if(clock_gettime(CLOCK_MONOTONIC,&start)) goto out;
        for(;;) {
            pid_t p=waitpid(s.child,&stopped,WUNTRACED|WNOHANG);
            if(p==s.child) {
                if(!WIFSTOPPED(stopped)) s.child=0; /* don't reuse a reaped PID */
                break;
            }
            if(p<0 || elapsed_ms(start)>TIMEOUT_MS) break;
            struct timespec pause={0,10000000}; nanosleep(&pause,NULL);
        }
        if(!s.child || !WIFSTOPPED(stopped)) goto out;
    }
    ok=1;
out:
    for(unsigned i=0;i<2;i++) {close_fd(&c[i]);close_fd(&a[i]);}
    if(!cleanup(&s,&status) || !ok || s.lower.down || s.release_edges!=1) return 78;
    if(how==FORCED ? !WIFSIGNALED(status)||WTERMSIG(status)!=SIGKILL :
       !WIFEXITED(status)||WEXITSTATUS(status)) return 78;
    printf("PEEL030_OWNER_PATTERN_OK scenario=%s pair_xrgb=matched lower_release=1 child_reaped=1 drm=no rom=no\n",
           how==NORMAL?"normal":how==DISCONNECT?"disconnect":"forced");
    return 0;
}
int main(int argc,char **argv) {
    const char *opt=getenv("PEEL_DUO_OWNER_PATTERN_QA");
    if(!opt || strcmp(opt,"1") || argc!=3 || strcmp(argv[1],"--no-rom-pattern")) return 78;
    enum scenario how;
    if(!strcmp(argv[2],"normal")) how=NORMAL;
    else if(!strcmp(argv[2],"disconnect")) how=DISCONNECT;
    else if(!strcmp(argv[2],"forced")) how=FORCED;
    else return 78;
    /* Broken peer means controlled shutdown, not parent SIGPIPE. */
    if(signal(SIGPIPE,SIG_IGN)==SIG_ERR) return 78;
    return run(how);
}
