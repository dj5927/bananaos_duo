#include "mic_test.h"
#include <chrono>
#include <iostream>
#include <thread>
using namespace std::chrono_literals;
int main(){
  banana::MicTest m;
  auto wait = [&](auto cond) {
    for (int i=0;i<200;++i) { if(cond()) return true; std::this_thread::sleep_for(10ms); }
    std::cerr << m.status() << "\n";
    return false;
  };
  m.start();
  if(!wait([&]{return m.status()=="Speak to test the microphone.";})) return 2;
  m.record();
  if(!wait([&]{return m.ready();})) return 3;
  m.play();
  std::this_thread::sleep_for(600ms);
  if(m.status()!="Speak to test the microphone.") return 4;
  m.stop();
  std::cout << "Synthetic PCM: capture, RAM recording, playback, stop pass\n";
}
