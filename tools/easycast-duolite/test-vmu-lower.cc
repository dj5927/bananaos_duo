// SPDX-License-Identifier: GPL-2.0-or-later
#include "vmu_lower_frame.h"
#include <algorithm>
#include <array>
#include <cassert>
#include <condition_variable>
#include <cstdio>
#include <cstring>
#include <deque>
#include <linux/input.h>
#include <memory>
#include <mutex>
#include <sys/ioctl.h>
#include <vector>

using u8 = uint8_t;
using u32 = uint32_t;
using u64 = uint64_t;
static bool game_started = true;
static u64 getTimeMs() { return 937; }
#include "vendor_fixture.h"

using namespace easycast_duolite;
using RGDS = RGDSReferencePresenter;

static constexpr uint32_t ink = 0xff263327, paper = 0xffb6c194, sentinel = 0xdeadbeef;
struct Point { int x, y; };

static std::array<u8,192> bitmap(std::initializer_list<Point> points)
{
    std::array<u8,192> packed{};
    for (auto p : points)
        packed[6 * (31 - p.y) + 5 - p.x / 8] |= 1u << (p.x % 8);
    return packed;
}

static void pathProof(const std::vector<uint32_t>& canvas, duo::PanelFrame mode)
{
    const size_t stride = PANEL_W + 11;
    std::vector<uint32_t> physical(stride * PANEL_H + 2, sentinel);
    assert(renderVmuLower(canvas.data(), canvas.size(), physical.data() + 1,
                          stride * PANEL_H, stride, PANEL_W, PANEL_H));
    assert(physical.front() == sentinel && physical.back() == sentinel);
    const size_t rstride = VMU_W + 3;
    std::vector<uint32_t> rgds(rstride * VMU_H, sentinel);
    RGDS rg{{640,480}, std::make_unique<unsigned[]>(CANVAS_PIXELS)};
    std::copy(canvas.begin(), canvas.end(), rg.image.get());
    RGDS::Frame old{rgds.data(), rstride * 4};
    rg.paint(old, mode);  // actual RG DS native painter, without its KMS ownership
    for (int y = 0; y < PANEL_H; ++y)
    {
        for (int x = 0; x < PANEL_W; ++x)
            assert(physical[1 + y * stride + x] == rgds[(y / 2) * rstride + x / 2]);
        for (size_t x = PANEL_W; x < stride; ++x) assert(physical[1 + y * stride + x] == sentinel);
    }
    for (int y = 0; y < VMU_H; ++y)
        for (size_t x = VMU_W; x < rstride; ++x) assert(rgds[y * rstride + x] == sentinel);
}

static void expect(std::vector<uint32_t>& canvas, Point mark, bool on, bool solo)
{
    const auto& r = solo ? duo::largeLcd : duo::panelLcd;
    const auto px = r.x + r.scale * mark.x;
    const auto py = r.y + r.scale * mark.y;
    for (int y = py; y < py + r.scale; ++y)
        for (int x = px; x < px + r.scale; ++x)
            assert(canvas[y * VMU_W + x] == (on ? ink : paper));
}

static void touchSequence(bool dropped)
{
    input_absinfo ax{}, ay{};
    ax.maximum = PANEL_W - 1; ay.maximum = PANEL_H - 1;
    duo::PanelTouchFrames frames(ax, ay);
    auto receive = [](int slot,bool down,int x,int y)
    {
        assert(slot == 0);
        int logicalX = -1, logicalY = -1;
        bool valid = lowerTouchPoint(x, y, logicalX, logicalY);
        assert(valid || (!down && x == -1 && y == -1));
        duo::touch(logicalX, logicalY, down);
    };
    auto event = [&](uint16_t type, uint16_t code, int value)
    {
        input_event ev{};
        ev.type=type; ev.code=code; ev.value=value;
        frames.Feed(ev, PANEL_W, PANEL_H, receive);
    };
    event(EV_ABS, ABS_MT_SLOT, 0);
    event(EV_ABS, ABS_MT_TRACKING_ID, 42);
    event(EV_ABS, ABS_MT_POSITION_X, 801);
    event(EV_ABS, ABS_MT_POSITION_Y, 691);
    event(EV_SYN, SYN_REPORT, 0);
    assert(duo::held == 9 && duo::commands.empty());
    if (dropped)
    {
        event(EV_SYN, SYN_DROPPED, 0);
        assert(duo::held == -1 && duo::commands.empty());
        event(EV_SYN, SYN_REPORT, 0);
        assert(duo::commands.empty());
    }
    else
    {
        event(EV_ABS, ABS_MT_TRACKING_ID, -1);
        event(EV_SYN, SYN_REPORT, 0);
        assert(duo::held == -1 && duo::commands.size() == 1 && duo::commands.front() == 9);
        // Actual VMU-only arrow action; broader game/UI branch not linked.
        duo::action(duo::commands.front(), 937); duo::commands.pop_front();
    }
}

int main()
{
    std::vector<uint32_t> canvas(CANVAS_PIXELS);
    unsigned serial = 0;
    duo::PanelFrame kind = duo::PanelFrame::Keyboard;
    assert(!duo::readPanel(canvas.data(), serial, kind));

    MapleDev a{0,0}, b{0,1};
    MapleConfigMap mapA{&a}, mapB{&b};
    const Point markA{5,4}, markB{2,3}, lowerMark{47,31};
    auto packedA = bitmap({markA, lowerMark, {34,27}});
    auto packedB = bitmap({markB, lowerMark, {11,8}});
    sendMapleLcd(packedA.data(), &mapA);
    assert(vmu_lcd_status[0] && vmuLastChanged[0] == 937);
    const unsigned rawIndex = (31-markA.y)*48+markA.x;
    assert(vmu_lcd_data[0][rawIndex] == 0xff000000 && vmu_lcd_data[0][rawIndex+1] == 0xffffffff);
    sendMapleLcd(packedB.data(), &mapB);
    sendMapleLcd(packedA.data(), &mapA); // idempotent slots
    duo::fixtureFrame(false);
    assert(duo::readPanel(canvas.data(), serial, kind) && kind == duo::PanelFrame::Dashboard);
    expect(canvas, markA, true, false); expect(canvas, markB, false, false);
    expect(canvas, lowerMark, true, false);
    assert(!duo::readPanel(canvas.data(), serial, kind));
    pathProof(canvas, kind);

    duo::buttonsEnabled = true; // generated fixture intentionally does not run the application GUI loop
    touchSequence(true);                // lost contact cannot change VMU
    expect(canvas, markA, true, false);
    touchSequence(false);               // exact right-arrow handling selects next live VMU
    assert(duo::selected == 1);
    duo::fixtureFrame(false);
    assert(duo::readPanel(canvas.data(), serial, kind));
    expect(canvas, markA, false, false); expect(canvas, markB, true, false);
    pathProof(canvas, kind);

    duo::fixtureMode(true, true);
    assert(!duo::buttonsEnabled && duo::confirmSlot == -1);
    duo::touch(400, 345, true);
    duo::touch(400, 345, false);
    assert(duo::commands.empty() && duo::held == -1);
    duo::fixtureFrame(true);
    assert(duo::readPanel(canvas.data(), serial, kind) && kind == duo::PanelFrame::VmuOnly);
    expect(canvas, markB, true, true); expect(canvas, markA, false, true);
    pathProof(canvas, kind);
    RGDS plus{{1024,768}, std::make_unique<unsigned[]>(CANVAS_PIXELS)};
    std::copy(canvas.begin(), canvas.end(), plus.image.get());
    std::vector<uint32_t> bigger(1024 * 768 + 1, sentinel);
    RGDS::Frame rb{bigger.data(), 1024*4};
    plus.paint(rb, kind);
    assert(bigger.back() == sentinel);
    assert(bigger[(48 + 21 * markB.y) * 1024 + 8 + 21 * markB.x] == ink);

    duo::reset();                       // real VMU reset, not KMS restore or Home return
    duo::fixtureFrame(true);
    assert(duo::readPanel(canvas.data(), serial, kind));
    expect(canvas, lowerMark, false, true);
    pathProof(canvas, kind);
    std::vector<uint32_t> destination(PANEL_W*PANEL_H, sentinel);
    auto rejects = [&](size_t capacity,size_t stride,int w,int h) {
        assert(!renderVmuLower(canvas.data(),canvas.size(),destination.data(),capacity,stride,w,h));
    };
    rejects(destination.size(), PANEL_W, 1024, 768);
    rejects(destination.size(), PANEL_W - 1, PANEL_W, PANEL_H);
    rejects(destination.size() - 1, PANEL_W, PANEL_W, PANEL_H);
    rejects(destination.size(), SIZE_MAX, PANEL_W, PANEL_H);
    assert(!renderVmuLower(canvas.data(),canvas.size()-1,destination.data(),destination.size(),PANEL_W,PANEL_W,PANEL_H));
    assert(!renderVmuLower(canvas.data(),canvas.size(),canvas.data(),destination.size(),PANEL_W,PANEL_W,PANEL_H));
    assert(std::all_of(destination.begin(),destination.end(),[](auto u){return u==sentinel;}));
    int x=42,y=42;
    assert(!lowerTouchPoint(-1,0,x,y) && !lowerTouchPoint(1280,960,x,y) && x==42 && y==42);
    assert(lowerTouchPoint(1279,959,x,y) && x==639 && y==479);

    puts("EasyCast v0.3.3: actual Maple LCD decode + publication + dashboard/VMU only + RG DS native painter match the Duo lower scanout raster; actual touch release/drop, reset and invalid buffers pass (no devices)");
}
