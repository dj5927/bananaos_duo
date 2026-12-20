#include "duo-fit-scanout-reference.h"
#include "kms.h"
#include <array>
#include <chrono>
#include <cstdlib>
#include <iostream>
#include <numeric>

using banana::Damage;
using banana::ScanoutMap;
using Pixels = std::vector<uint32_t>;

static void require(bool condition, const char* what)
{
    if (!condition) { std::cerr << "FAIL " << what << '\n'; std::exit(1); }
}
static void recolor(Pixels& image, int w, int h, Damage r, unsigned epoch)
{
    for (int y = std::max(0,r.y0); y < std::min(h,r.y1); ++y)
        for (int x = std::max(0,r.x0); x < std::min(w,r.x1); ++x)
            image[(size_t)y*w+x] = 0xff000000u | (((unsigned)x*117283u ^ (unsigned)y*39119u ^ epoch*2654435761u)&0xffffffu);
}
static int oracle(const Pixels& image, int sw, int sh, int w, int h, int rot, int stride, Pixels& want)
{
    banana_reference::fitScanout(reinterpret_cast<uint8_t*>(want.data()),stride*4,w,h,rot,image.data(),sw,sh);
    return want[0] != 0;
}
static void scenario(int sw, int sh, int w, int h, int rotation, int repeat)
{
    const int stride = w + 8;
    Pixels source((size_t)sw*sh);
    constexpr uint32_t pad = 0xDEADBEEFu;
    Pixels want((size_t)stride*h,pad), full = want;
    std::array<Pixels,2> out = {want,want};
    std::array<Damage,2> missed{};
    std::array<bool,2> ready{};
    ScanoutMap map;
    require(map.configure(w,h,rotation,sw,sh),"initial map configuration");
    require(!map.configure(w,h,rotation,sw,sh),"identical geometry cache hit");
    recolor(source,sw,sh,{0,0,sw,sh},0);
    map.full(reinterpret_cast<uint8_t*>(full.data()),stride*4,source.data());
    oracle(source,sw,sh,w,h,rotation,stride,want);
    require(full == want,"full projection matches stock, including padded stride and border");
    Damage a = {sw/13,sh/11,sw*3/5,sh*2/5};
    Damage z = {sw*7/11,sh*5/9,sw,sh};
    int front = 0;
    for (int i = 0; i < repeat; i++) {
        // Opposite disjoint regions force the real hidden buffer to union
        // two frames of damage. Edges, clipping and no-output damage too.
        const std::array<Damage,9> changes={
            Damage{0,0,sw,sh}, a, z, {0,0,1,1}, {sw-1,sh-1,sw+3,sh+5},
            {-8,sh/2,sw/5,sh/2+1}, {sw/2,sh/2,sw/2+1,sh/2+1},
            {sw/3,sh/3,sw/3,sh/3}, {sw+1,sh+1,sw+4,sh+3}};
        Damage raw = changes[i % changes.size()];
        recolor(source,sw,sh,raw,i+1);
        if (i == repeat/2) {
            // Simulate blank/reopen: native contents cleared and first
            // repaint may carry a partial dirty rectangle.
            std::fill(out[0].begin(),out[0].end(),pad);
            std::fill(out[1].begin(),out[1].end(),pad);
            ready = {};
            missed = {};
            front = 0;
        }
        const int back = front ^ 1;
        Damage copy = raw;
        copy.add(missed[back]);
        copy.x0=std::max(0,copy.x0); copy.y0=std::max(0,copy.y0);
        copy.x1=std::min(sw,copy.x1); copy.y1=std::min(sh,copy.y1);
        missed[back] = {};
        if (copy.empty()) continue;
        const auto prevFirst = out[front][0], prevLast = out[front].back();
        if (!ready[back] || banana::broadScanoutDamage(copy.x0,copy.y0,copy.x1,copy.y1,sw,sh)) {
            banana::fitScanout(reinterpret_cast<uint8_t*>(out[back].data()),stride*4,w,h,rotation,source.data(),sw,sh);
            ready[back] = true;
        } else {
            map.damage(reinterpret_cast<uint8_t*>(out[back].data()),stride*4,source.data(),copy.x0,copy.y0,copy.x1,copy.y1);
        }
        require(out[front][0] == prevFirst && out[front].back() == prevLast,"front buffer not passed to updater");
        missed[front] = raw;
        front = back;
        oracle(source,sw,sh,w,h,rotation,stride,want);
        require(out[front] == want,"alternate buffer / union / blank matches independent full projection");
    }
    const int changedWidth = w+4;
    require(map.configure(changedWidth,h,rotation,sw,sh),"resize invalidates projection");
    Pixels newBuf((size_t)(changedWidth+8)*h,pad), newWant = newBuf;
    map.full(reinterpret_cast<uint8_t*>(newBuf.data()),(changedWidth+8)*4,source.data());
    oracle(source,sw,sh,changedWidth,h,rotation,changedWidth+8,newWant);
    require(newBuf==newWant,"reconfigured projection matches stock");
}

static volatile uint32_t consumed;
static void bench(const char* label, Damage d, bool legacy, bool partial, int n)
{
    constexpr int sw=1707,sh=960,w=1080,h=1920;
    Pixels source((size_t)sw*sh), out((size_t)w*h);
    recolor(source,sw,sh,{0,0,sw,sh},7);
    ScanoutMap map;
    map.configure(w,h,270,sw,sh);
    auto dst=reinterpret_cast<uint8_t*>(out.data());
    std::vector<double> durations;
    map.full(dst,w*4,source.data());
    for (int i = 0; i < n+3; i++) {
        const auto t0=std::chrono::steady_clock::now();
        if (legacy) banana_reference::fitScanout(dst,w*4,w,h,270,source.data(),sw,sh);
        else if (partial && !banana::broadScanoutDamage(d.x0,d.y0,d.x1,d.y1,sw,sh))
            map.damage(dst,w*4,source.data(),d.x0,d.y0,d.x1,d.y1);
        else banana::fitScanout(dst,w*4,w,h,270,source.data(),sw,sh);
        const auto t1=std::chrono::steady_clock::now();
        if (i>=3) durations.push_back(std::chrono::duration<double,std::milli>(t1-t0).count());
        consumed = out[(size_t)(i*4378)%out.size()];
    }
    std::sort(durations.begin(),durations.end());
    std::cout << label << ": median " << durations[n/2] << " ms; p95 "
              << durations[std::min(n-1,n*95/100)] << " ms\n";
}

int main()
{
    for (int r : {0,90,180,270}) {
        scenario(224,193,182,143,r,54);
        scenario(61,17,241,107,r,54);
        scenario(310,205,69,32,r,54);
    }
    scenario(1707,960,1080,1920,270,21);
    scenario(1280,960,1280,960,0,18);
    std::cout << "PASS 14 geometries, 4 rotations, stock parity, alternating buffers, missed damage, letterbox, padding and blank/resize recovery\n";
    bench("Stock full top fit", {}, true, false, 36);
    bench("Prototype full (stock fallback)", {}, false, false, 36);
    bench("Cached compact top damage 440x120", {410,220,850,340}, false,true,120);
    bench("Cached broad top damage 1080x510", {175,120,1255,630}, false,true,82);
}
