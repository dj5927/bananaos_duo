#include "kms.h"
#include "scanout.h"
#include "reference.h"
#include <algorithm>
#include <array>
#include <cassert>
#include <cerrno>
#include <cstdio>
#include <deque>
#include <random>
#include <vector>
#include <xf86drm.h>
#include <xf86drmMode.h>

using banana::Damage;
using banana::Display;
using banana::ScanoutRect;

static uint8_t* bytes(std::vector<uint32_t>& out)
{
    return reinterpret_cast<uint8_t*>(out.data());
}

static size_t compareGeometry(int w, int h, int rot, int sw, int sh, ScanoutRect d)
{
    const int stride = w + 7;
    std::vector<uint32_t> source((size_t)sw * sh, 0x76543210), got((size_t)stride * h + 8, 0x12345678), expected = got;
    assert(banana::fitScanout(bytes(got), stride * 4, w, h, rot, source.data(), sw, sh) == (size_t)w * h);
    for (int y = std::max(0, d.y0); y < std::min(sh, d.y1); ++y)
        for (int x = std::max(0, d.x0); x < std::min(sw, d.x1); ++x)
            source[(size_t)y * sw + x] = 0xabcdef00 + ((x + y) % 200);
    reference::fitScanout(bytes(expected), stride * 4, w, h, rot, source.data(), sw, sh);
    const size_t pixels = banana::fitScanout(bytes(got), stride * 4, w, h, rot, source.data(), sw, sh, &d);
    assert(got == expected);  // includes padding and outer canaries
    return pixels;
}

static void geometry()
{
    std::mt19937 rng(0x5d);
    for (int rot : {0, 90, 180, 270})
    {
        for (int i = 0; i < 640; i++)
        {
            int w = 1 + rng() % 35, h = 1 + rng() % 35;
            int sw = 1 + rng() % 25, sh = 1 + rng() % 25;
            int x = (int)(rng() % (sw + 5)) - 2, y = (int)(rng() % (sh + 5)) - 2;
            compareGeometry(w, h, rot, sw, sh, {x, y, x + (int)(rng() % sw), y + (int)(rng() % sh)});
        }
    }
    for (int sw : {1280, 1706, 1707})
    {
        size_t actual = compareGeometry(1080, 1920, 270, sw, 960, {35, 460, 465, 660});
        assert(actual > 0 && actual < 110000);
        printf("top %dx960, 430x200 damage: %zu / 2073600 physical pixels written\n", sw, actual);
    }
    puts("pixel references matched: 2560 random/edge transforms plus physical Duo dimensions");
}

struct Event { unsigned crtc; unsigned fb; void* data; };
static std::deque<Event> submitted;
static unsigned signalCrtc, failCrtc = 0, blockingSets = 0;

extern "C" int drmModePageFlip(int fd, uint32_t crtc, uint32_t fb, uint32_t flags, void* data)
{
    assert(fd == 10000 && flags == DRM_MODE_PAGE_FLIP_EVENT && data);
    if (crtc == failCrtc) { errno = EBUSY; return -1; }
    submitted.push_back({crtc, fb, data});
    return 0;
}
extern "C" int drmHandleEvent(int fd, drmEventContextPtr ctx)
{
    assert(fd == 10000 && ctx->version == 2);
    const auto i = std::find_if(submitted.begin(), submitted.end(), [](const Event& x) { return x.crtc == signalCrtc; });
    if (i == submitted.end()) return 0;
    auto evt = *i;
    submitted.erase(i);
    ctx->page_flip_handler(fd, 0, 0, 0, evt.data);
    return 0;
}
extern "C" int drmSetMaster(int fd) { assert(fd == 10000); return 0; }
extern "C" int drmModeSetCrtc(int fd, uint32_t crtc, uint32_t, uint32_t, uint32_t, uint32_t*, int, drmModeModeInfoPtr)
{
    assert(fd == 10000 && (crtc == 100 || crtc == 101));
    ++blockingSets;
    return 0;
}

namespace banana
{
    struct HomeDamageFixture
    {
        Display disp;
        const int sw[2] = {12, 9}, w[2] = {9, 9}, h[2] = {16, 7}, sh = 7;
        std::vector<uint32_t> canvas[2], maps[2][2];
        unsigned scanout[2] = {0, 0};
        HomeDamageFixture()
        {
            assert(submitted.empty());
            disp.fd = 10000;
            disp.H = sh;
            for (int s = 0; s < 2; s++)
            {
                disp.canvasW[s] = sw[s];
                canvas[s].assign((size_t)sw[s] * sh, 0x10000000);
                auto& panel = disp.p[s];
                panel.width = w[s]; panel.height = h[s];
                panel.rotation = s == 0 ? 270 : 0; panel.crtc = 100 + s;
                for (unsigned b = 0; b < 2; b++)
                {
                    maps[s][b].assign((size_t)w[s] * h[s], 0x11111111);
                    panel.buf[b].map = bytes(maps[s][b]); panel.buf[b].pitch = w[s] * 4;
                    panel.buf[b].size = maps[s][b].size() * 4;
                    panel.buf[b].fb = 500 + 2*s + b;
                }
            }
        }
        ~HomeDamageFixture() { assert(submitted.empty()); disp.fd = -1; failCrtc = 0; }
        bool present(Damage top, Damage bottom, bool optIn)
        {
            const uint32_t* in[2] = {canvas[0].data(), canvas[1].data()};
            Damage d[2] = {top, bottom};
            return disp.present(in, d, optIn);
        }
        void paint(int s, Damage d, uint32_t value)
        {
            for (int y = d.y0; y < d.y1; y++)
                for (int x = d.x0; x < d.x1; x++) canvas[s][(size_t)y * sw[s] + x] = value;
        }
        void expect(int panel, int b)
        {
            std::vector<uint32_t> ref(maps[panel][b].size());
            reference::fitScanout(bytes(ref), w[panel] * 4, w[panel], h[panel], disp.p[panel].rotation,
                                 canvas[panel].data(), sw[panel], sh);
            assert(maps[panel][b] == ref);
        }
        void ack(int s)
        {
            signalCrtc = 100 + s;
            auto i = std::find_if(submitted.begin(), submitted.end(), [](const Event& x) { return x.crtc == signalCrtc; });
            if (i != submitted.end()) scanout[s] = i->fb - 500 - s * 2;
            disp.handleEvents();
        }
        void slowPanel(int slow)
        {
            const Damage allTop{0, 0, sw[0], sh}, allBottom{0, 0, sw[1], sh};
            const Damage a{1, 1, 2, 2}, b{7, 3, 9, 5}, c{2, 0, 4, 2};
            assert(present(allTop, allBottom, true));
            expect(0, 1); expect(1, 1);
            ack(1 - slow);
            const auto heldTop0 = maps[0][0], heldTop1 = maps[0][1], heldBot0 = maps[1][0], heldBot1 = maps[1][1];
            // No event from the slow panel for 1000 successive attempts:
            // no writes to either currently scanned or submitted buffers,
            // and no synthetic new commit to the quick panel.
            for (int i = 0; i < 1000; ++i) assert(!present(a, a, true));
            assert(disp.flipPending() && submitted.size() == 1);
            assert(maps[0][0] == heldTop0 && maps[0][1] == heldTop1 && maps[1][0] == heldBot0 && maps[1][1] == heldBot1);
            ack(slow);
            assert(!disp.flipPending());
            paint(0, a, 0x2a); paint(1, a, 0x3a);
            assert(present(a, a, true));
            expect(0, 0); expect(1, 0);  // second uninitialized buffer: full init
            ack(0); ack(1);
            paint(0, b, 0x2b); paint(1, b, 0x3b);
            assert(present(b, b, true));
            expect(0, 1); expect(1, 1);  // contains both this and the missed previous update
            ack(1); ack(0);
            paint(0, c, 0x2c); paint(1, c, 0x3c);
            assert(present(c, c, false));  // disable immediately only between completions
            expect(0, 0); expect(1, 0);
            ack(0); ack(1);
        }
        void resetAndFailure()
        {
            Damage full{0, 0, sw[0], sh}, area{1, 1, 2, 2};
            assert(present(full, {}, true)); ack(0);
            assert(present(full, {}, true)); ack(0);
            failCrtc = 100;
            paint(0, area, 0xd1);
            assert(!present(area, {}, true));
            assert(blockingSets == 1 && !disp.flipPending());
            failCrtc = 0;
            // Both histories invalidated after fallback, so even minor damage
            // refreshes a whole transformed buffer. Check outside damage.
            canvas[0][(size_t)(sh-1) * sw[0] + sw[0]-1] = 0xcc;
            assert(present(area, {}, true));
            expect(0, 0); ack(0);
            disp.blank();
            assert(!disp.flipPending());
            assert(present(area, {}, true));
            expect(0, 1); ack(0);
        }
    };
}

int main()
{
    geometry();
    { banana::HomeDamageFixture f; f.slowPanel(0); }
    { banana::HomeDamageFixture f; f.slowPanel(1); }
    { banana::HomeDamageFixture f; f.resetAndFailure(); }
    puts("actual Display path: upper/lower withheld event, current-buffer lifetime, release order, rollback, failed flip + blank passed");
}
