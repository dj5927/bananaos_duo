#!/usr/bin/env python3
"""Exercise the exact Duo menu host with real child processes and a mock display."""

import subprocess, tempfile, shutil
from pathlib import Path
r=Path(__file__).resolve().parent.parent
with tempfile.TemporaryDirectory(prefix='alpha6-ra-host-') as d:
 t=Path(d); (t/'src').mkdir(); (t/'third_party/banana_menu').mkdir(parents=True)
 shutil.copyfile(r/'build/source/ui/third_party/banana_menu/menu.h',t/'third_party/banana_menu/menu.h')
 shutil.copyfile(r/'overlay/ui/src/original_game_menu.cpp',t/'src/original_game_menu.cpp')
 (t/'src/original_game_menu.h').write_text(r'''
#pragma once
#include <cstdint>
#include <sys/types.h>
#include <string>
namespace banana {
struct Damage {int x0,y0,x1,y1;};
struct Display {
    int owner=0, borrowed=0, given=0, submitted=0;
    bool blocked=false, duo=false;
    int leasedScreen() const {return owner;}
    bool easyPspDuoLeased() const {return duo;}
    bool flipPending() const {return blocked;}
    int pollFd() const {return -1;}
    void handleEvents() {}
    bool present(const uint32_t*const*,const Damage* damage) {
       if (damage[0].x1 != 853 || damage[1].x1 != 0 || borrowed != given+1) __builtin_trap();
       ++submitted; return true;
    }
    void originalMenu(bool active) { if (active) ++borrowed; else ++given; }
};
struct SoftBackend {
    uint32_t pixels0[2]{},pixels1[2]{};
    int screenWidth(int s) {return s ? 640 : 853;}
    int height() {return 480;}
    uint32_t* canvas(int s) {return s ? pixels1 : pixels0;}
    uint32_t* pixels(int s) {return canvas(s);}
    void invalidate() {}
};
enum class FixtureKey { MENU };
struct InputEvent {enum Type {PRESS,RELEASE,TOUCH_UP}; Type type; int code,screen; float x,y;};
struct Input {
    int fds(int*, int) {return 0;}
    template <typename F> void read(int,F) {}
};
bool originalGameMenu(Display&,SoftBackend&,Input&,pid_t,int,int,const std::string&,int,int);
}
''')
 (t/'src/test.cpp').write_text(r'''
#include "original_game_menu.h"
extern "C" {
#include "../third_party/banana_menu/menu.h"
}
#include <cassert>
#include <chrono>
#include <csignal>
#include <cstdio>
#include <cstring>
#include <fcntl.h>
#include <sys/syscall.h>
#include <sys/wait.h>
#include <unistd.h>
using namespace banana;
static bmenu_host menu;
static Display* disp;
static int opened, scenario;
extern "C" void bmenu_init(const bmenu_host* host) {menu=*host;}
extern "C" void bmenu_session_start() {}
extern "C" int bmenu_run(int) {
    ++opened;
    assert(disp->borrowed==disp->given+1);
    uint32_t* pixels; int pitch,width,height;
    assert(menu.canvas(menu.ctx,0,&pixels,&pitch,&width,&height)<0);
    assert(menu.canvas(menu.ctx,1,&pixels,&pitch,&width,&height)==0 && width==853 && height==480);
    disp->blocked=true;
    const auto a=std::chrono::steady_clock::now();
    menu.show(menu.ctx,1,0);
    const auto lag=std::chrono::duration_cast<std::chrono::milliseconds>(std::chrono::steady_clock::now()-a).count();
    assert(lag<60 && disp->submitted==0);
    disp->blocked=false;
    bmenu_ev event;
    menu.poll(menu.ctx,&event);
    assert(disp->submitted==1);
    if (scenario==0) {
        assert(menu.save(menu.ctx,1)==0);
        assert(menu.load(menu.ctx,1)==0);
        menu.restart(menu.ctx);
    } else if (scenario==4) {
        menu.opt_set(menu.ctx,0,1);
    }
    return 1;
}
static void child(int r,int w,int mode) {
    auto* f=fdopen(r,"r");
    char s[256]; bool saved=false,loaded=false,reset=false;
    while(fgets(s,sizeof s,f)) {
        if (!strcmp(s,"BANANA_MENU INFO\n")) {
            if(mode==3) _exit(26);
            dprintf(w,mode==1 ? "unrelated BANANA_MENU INFO 1\t/tmp/state\n" : "BANANA_MENU INFO 1\t/tmp/state\n");
        } else if (!strcmp(s,"BANANA_MENU PAUSE\n")) {
            if(mode!=2) dprintf(w,"BANANA_MENU PAUSE OK\n");
        } else if (!strcmp(s,"BANANA_MENU SAVE 1\n")) {
            saved=true;dprintf(w,"BANANA_MENU SAVE OK\n");
        } else if (!strcmp(s,"BANANA_MENU LOAD 1\n")) {
            loaded=true;dprintf(w,"BANANA_MENU LOAD OK\n");
        } else if (!strcmp(s,"BANANA_MENU RESET\n")) {
            reset=true;dprintf(w,"BANANA_MENU RESET OK\n");
        } else if (!strcmp(s,"BANANA_MENU RESUME\n")) {
            _exit((mode==0 && saved && loaded && reset)||mode==2 ? 20 : 21);
        } else if (!strcmp(s,"BANANA_MENU ADVANCED\n")) {
            _exit(mode==4 ? 22 : 23);
        } else _exit(77);
    }
    _exit(mode==1 ? 24 : 25);
}
int main() {
    signal(SIGPIPE,SIG_IGN);
    for(scenario=0;scenario<5;++scenario) {
        int commands[2], replies[2]; assert(pipe(commands)==0 && pipe(replies)==0);
        pid_t pid=fork(); assert(pid>=0);
        if(!pid){setpgid(0,0);close(commands[1]);close(replies[0]);child(commands[0],replies[1],scenario);}
        setpgid(pid,pid);
        close(commands[0]);close(replies[1]);fcntl(replies[0],F_SETFL,O_NONBLOCK);
        int pfd=static_cast<int>(syscall(SYS_pidfd_open,pid,0));
        assert(pfd>=0);
        Display display; SoftBackend soft; Input input; disp=&display; opened=0;
        auto start=std::chrono::steady_clock::now();
        bool ok=originalGameMenu(display,soft,input,pid,commands[1],replies[0],"test.rom",-1,pfd);
        auto ms=std::chrono::duration_cast<std::chrono::milliseconds>(std::chrono::steady_clock::now()-start).count();
        close(commands[1]);close(replies[0]);close(pfd);
        const bool on=scenario==0 || scenario==4;
        assert(ok==on && opened==int(on) && display.borrowed==int(on) && display.given==int(on));
        assert(ms<(scenario==2 ? 1100 : scenario==1 ? 750 : scenario==3 ? 325 : 1500));
        int code=-1; assert(waitpid(pid,&code,0)==pid && WIFEXITED(code));
        const int expect[]={20,24,20,26,22};
        assert(WEXITSTATUS(code)==expect[scenario]);  // RESUME, no false ACK/menu, cancel PAUSE, crash, explicit advanced
        std::printf("PASS compiled original_game_menu case %d in %lldms\n",scenario,(long long)ms);
    }
}
''')
 subprocess.run(['g++','-std=c++17','-Wall','-Wextra','-Wno-missing-field-initializers',str(t/'src/test.cpp'),str(t/'src/original_game_menu.cpp'),'-o',str(t/'test')],check=True)
 subprocess.run([str(t/'test')],check=True,timeout=8)

