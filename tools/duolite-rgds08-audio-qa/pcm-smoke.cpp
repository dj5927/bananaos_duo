#include "sound.h"
#include "RndsUI.h"
#include <chrono>
#include <thread>
namespace rnds { ThemeFiles themeFiles; }
int main(int argc, char** argv) {
    if (argc != 2) return 2;
    banana::Sound actual(argv[1]);
    actual.play("scroll", true);
    std::this_thread::sleep_for(std::chrono::milliseconds(450));
    actual.release();
}
