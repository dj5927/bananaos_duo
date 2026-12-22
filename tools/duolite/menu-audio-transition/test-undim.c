/* SPDX-License-Identifier: MIT
 * The actual daemon's undim procedure, with no real signals/files/devices. */
#include <assert.h>
#include <signal.h>
#include <stdio.h>
#include <sys/types.h>
#include <string.h>
#include <unistd.h>
static int dimmed, dim_count=2, dim_level[2]={25,80}, duolite, in_sleep;
static const char *dim_name[2]={"backlight","serial0-0"};
static int wrote, removed, recorded, sent, pid_checks, observed, delivery_error;
static pid_t menu_pid, game_pid;
static void write_file(const char *p,const char *v){
 assert(!strcmp(p,wrote%2?"/sys/class/backlight/serial0-0/brightness":"/sys/class/backlight/backlight/brightness"));
 assert(!strcmp(v,wrote%2?"80":"25"));++wrote;
}
static void rec(const char *what,const char *why){assert(!strcmp(what,"screen")&&!strcmp(why,"undimmed"));++recorded;}
static pid_t pid_of(const char *p){assert(!strcmp(p,"/run/banana/game.pid"));++pid_checks;return game_pid;}
static pid_t ui_pid(void){return menu_pid;}
static int mock_kill(pid_t p,int sig){assert(p==menu_pid&&p>1&&sig==SIGURG);++sent;return delivery_error?-1:0;}
static int mock_unlink(const char *p){assert(!strcmp(p,"/run/banana/dim"));++removed;return 0;}
static int mock_access(const char *p,int mode){assert(!strcmp(p,"/run/banana/duo-menu-latency-trial")&&mode==F_OK);return 0;}
static double mono(void){return 1.0;}
static void say(const char *msg,double when,int was_sent){
 assert(strstr(msg,"prime_notice_sent=%d")&&when==1000.);
 observed=was_sent?1:0;
}
#define kill mock_kill
#define unlink mock_unlink
#define access mock_access
#include "exact-undim.inc"
int main(void){
  duolite=1;menu_pid=42;
  undim();assert(!wrote&&!removed&&!recorded&&!sent&&!pid_checks);
  dimmed=1;undim();assert(wrote==2&&removed==1&&recorded==1&&sent==1&&observed&&pid_checks==1);
  undim();assert(wrote==2&&removed==1&&recorded==1&&sent==1);               /* no repeat */
  dimmed=1;in_sleep=1;undim();assert(wrote==4&&sent==1&&pid_checks==1);       /* real suspend uses SIGUSR1 elsewhere */
  in_sleep=0;dimmed=1;game_pid=41;undim();assert(wrote==6&&sent==1&&pid_checks==2&&!observed);
  dimmed=1;game_pid=0;duolite=0;undim();assert(wrote==8&&sent==1&&pid_checks==2); /* RG stock */
  dimmed=1;duolite=1;menu_pid=1;undim();assert(wrote==10&&sent==1&&pid_checks==3&&!observed);
  dimmed=1;menu_pid=42;delivery_error=1;undim();assert(wrote==12&&sent==2&&pid_checks==4&&!observed);
  puts("DUO_MENU_UNDIM_DISPATCH_OK no_repeat normal_menu excludes_suspend_game_rg failed_signal");
  return 0;
}
