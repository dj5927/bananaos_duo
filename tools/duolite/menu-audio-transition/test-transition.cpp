/* SPDX-License-Identifier: MIT */
#include "sound.h"
#include "RndsUI.h"
#include <alsa/asoundlib.h>
#include <atomic>
#include <cassert>
#include <cerrno>
#include <chrono>
#include <cstdio>
#include <thread>
namespace rnds { ThemeFiles themeFiles; }
using namespace std::chrono;
enum { Good, Stalled, OneSuspend, RepeatingPipe };
static std::atomic<int> mode, state, opens, closes, prepares, recoveries, silence, cue, fails;
static std::atomic<bool> failPrepare;
static auto fake(){return reinterpret_cast<snd_pcm_t*>(1);}
extern "C" {
int snd_pcm_open(snd_pcm_t** p,const char*,snd_pcm_stream_t,int flags){
 assert(flags==SND_PCM_NONBLOCK);*p=fake();++opens;state=SND_PCM_STATE_PREPARED;return 0;
}
int snd_pcm_set_params(snd_pcm_t* p,snd_pcm_format_t,snd_pcm_access_t,unsigned c,unsigned r,int,unsigned us){
 assert(p==fake()&&c==2&&r==48000&&us==30000);return 0;
}
snd_pcm_state_t snd_pcm_state(snd_pcm_t* p){assert(p==fake());return (snd_pcm_state_t)state.load();}
int snd_pcm_drop(snd_pcm_t* p){assert(p==fake());return 0;}
int snd_pcm_close(snd_pcm_t* p){assert(p==fake());++closes;return 0;}
int snd_pcm_prepare(snd_pcm_t* p){
 assert(p==fake());++prepares;
 if(failPrepare)return -EAGAIN;
 state=SND_PCM_STATE_PREPARED;return 0;
}
int snd_pcm_recover(snd_pcm_t* p,int e,int silent){assert(p==fake()&&e==-EPIPE&&silent==1);++recoveries;return 0;}
int snd_pcm_wait(snd_pcm_t* p,int ms){
 assert(p==fake()&&(ms==10||ms==20));std::this_thread::sleep_for(milliseconds(ms));return 0;
}
int snd_config_update_free_global(){return 0;}
snd_pcm_sframes_t snd_pcm_writei(snd_pcm_t* p,const void* samples,snd_pcm_uframes_t n){
 assert(p==fake()&&n>0&&n<=480);
 if(mode==Stalled){++fails;return -EAGAIN;}
 if(mode==OneSuspend){mode=Good;++fails;return -ESTRPIPE;}
 if(mode==RepeatingPipe){++fails;return -EPIPE;}
 // Suspended-state query is independent in this mock, to enter pre-wake worker path.
 if(static_cast<const int16_t*>(samples)[0])cue+=n;else silence+=n;
 std::this_thread::sleep_for(milliseconds(4));return n;
}
}
template<class F> static void until(F yes,int ms=650){
 const auto end=steady_clock::now()+milliseconds(ms);
 while(!yes()&&steady_clock::now()<end)std::this_thread::sleep_for(milliseconds(1));
 assert(yes());
}
static void reset(){
 mode=Good;state=SND_PCM_STATE_PREPARED;opens=closes=prepares=recoveries=silence=cue=fails=0;failPrepare=false;
}
static long blockedRelease(const char* dir,bool duo){
 reset();banana::Sound s(dir,false,duo);
 s.play("ready");until([]{return cue>0;});
 mode=Stalled;until([]{return fails>0;});
 const auto start=steady_clock::now();s.release();
 auto delta=duration_cast<milliseconds>(steady_clock::now()-start).count();
 until([]{return closes==1;});return delta;
}
int main(int argc,char **argv){
 assert(argc==2);const char *dir=argv[1];
 reset();
 {banana::Sound s(dir,false,true);s.enabled=false;s.prime();s.play("scroll");
  std::this_thread::sleep_for(milliseconds(40));assert(opens==0);}
 reset();
 {banana::Sound s(dir,false,true);s.prime();until([]{return silence>=960;});
  assert(opens==1&&cue==0);s.prime();assert(opens==1&&prepares==0);
  until([]{return closes==1;},1450);}
 reset();
 {banana::Sound s(dir,false,true);s.play("scroll");until([]{return cue>=960;});
  state=SND_PCM_STATE_SUSPENDED;s.prime();until([]{return prepares==1;});
  assert(opens==1&&cue==960);s.play("scroll");until([]{return cue==1920;});s.release();}
 reset();
 {banana::Sound s(dir,false,true);s.play("scroll");until([]{return cue>=960;});
  failPrepare=true;state=SND_PCM_STATE_SUSPENDED;s.prime();until([]{return opens==2;});
  assert(prepares==1&&closes==1&&cue==960);s.release();assert(closes==2);}
 reset();
 {banana::Sound s(dir,false,true);mode=OneSuspend;s.play("scroll");
  until([]{return cue==960;});assert(opens==1&&prepares==1&&recoveries==0&&fails==1);}
 reset();
 {banana::Sound s(dir,false,true);mode=RepeatingPipe;s.play("scroll");
  until([]{return closes==1;});assert(recoveries==1&&fails==2&&cue==0);}
 reset();
 {banana::Sound s(dir,false,true);s.play("ready",true);
  until([]{return cue>0;});s.release();assert(cue==8640&&closes==1);}
 const auto native=blockedRelease(dir,true),stock=blockedRelease(dir,false);
 assert(native>=10&&native<150);assert(stock>=400&&stock<680);
 printf("DUO_MENU_PCM_TRANSITIONS_OK muted idle_bound wake_reuse open_suspend failed_prepare_reopen first_cue_recover repeated_error chime_release blocked_release mock_duo_ms=%ld mock_stock_ms=%ld\n",native,stock);
}
