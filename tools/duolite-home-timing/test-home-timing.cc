#include "kms.h"
#include <algorithm>
#include <array>
#include <cassert>
#include <cstdio>
#include <ctime>
#include <deque>
#include <fcntl.h>
#include <vector>
#include <unistd.h>
#include <xf86drm.h>
#include <xf86drmMode.h>

using banana::Damage;
static std::deque<int64_t> clockPlan;
static bool fakeClock = false;
extern "C" int __real_clock_gettime(clockid_t, timespec*);
extern "C" int __wrap_clock_gettime(clockid_t clock, timespec* t)
{
    if (!fakeClock || clock != CLOCK_MONOTONIC) return __real_clock_gettime(clock, t);
    assert(!clockPlan.empty());
    int64_t usec = clockPlan.front(); clockPlan.pop_front();
    t->tv_sec = usec / 1000000; t->tv_nsec = usec % 1000000 * 1000;
    return 0;
}

static std::deque<drm_event_vblank> flips;
static int activeFd = -1;
static uint32_t refusedCrtc = 0;
extern "C" int drmModePageFlip(int fd, uint32_t crtc, uint32_t, uint32_t flags, void* cookie)
{
    assert(fd == activeFd && flags == DRM_MODE_PAGE_FLIP_EVENT && cookie);
    if (crtc == refusedCrtc) return -1;
    drm_event_vblank event{};
    event.base.type = DRM_EVENT_FLIP_COMPLETE; event.base.length = sizeof event;
    event.crtc_id = crtc;
    event.user_data = (uintptr_t)cookie;
    flips.push_back(event);
    return 0;
}
extern "C" int drmSetMaster(int fd) { assert(fd == activeFd); return 0; }
extern "C" int drmModeSetCrtc(int fd, uint32_t, uint32_t, uint32_t, uint32_t, uint32_t*, int, drmModeModeInfoPtr)
{ assert(fd == activeFd); return 0; }

namespace banana
{
	struct HomeTimingFixture
	{
		Display disp;
		int pipeFds[2] = {-1, -1};
		const int w[2] = {1080, 1280}, h[2] = {1920, 960}, sw[2] = {1707, 1280}, sh = 960;
		std::vector<uint32_t> canvas[2], buffer[2][2];
		HomeTimingFixture()
		{
			assert(pipe2(pipeFds, O_CLOEXEC | O_NONBLOCK) == 0);
			assert(flips.empty());
			activeFd = disp.fd = pipeFds[0]; disp.H = sh;
			for (int s = 0; s < 2; ++s)
			{
				disp.canvasW[s] = sw[s];
				canvas[s].assign((size_t)sw[s] * sh, 0xabcd0011);
				auto& p = disp.p[s];
				p.width = w[s]; p.height = h[s]; p.crtc = 70 + s;
				p.rotation = s == 0 ? 270 : 0;
				for (int b = 0; b < 2; ++b)
				{
					buffer[s][b].assign((size_t)w[s] * h[s], 0);
					p.buf[b].map = reinterpret_cast<uint8_t*>(buffer[s][b].data());
					p.buf[b].pitch = w[s] * 4;
					p.buf[b].size = buffer[s][b].size() * 4;
					p.buf[b].fb = 35 + 2*s + b;
				}
			}
			const Damage full[2] = {{0, 0, sw[0], sh}, {0, 0, sw[1], sh}};
			assert(present(full, false, false)); ack(0); ack(1);
			assert(present(full, false, false)); ack(1); ack(0);
			// Replay the back buffer's prior full damage and then leave
			// its partner fully current for the first measured small update.
			const Damage noNewDamage[2] = {};
			assert(present(noNewDamage, false, false)); ack(0); ack(1);
		}
		~HomeTimingFixture()
		{
			assert(flips.empty());
			disp.fd = -1; activeFd = -1;
			close(pipeFds[0]); close(pipeFds[1]);
		}
		bool present(const Damage d[2], bool partial, bool trace)
		{
			const uint32_t* in[2] = {canvas[0].data(), canvas[1].data()};
#ifdef HOMETIMING_STOCK
			(void)partial; (void)trace;
			return disp.present(in, d);
#else
			return disp.present(in, d, partial, trace);
#endif
		}
		void ack(int s, bool unknown = false)
		{
			const auto it = std::find_if(flips.begin(), flips.end(), [s](const drm_event_vblank& e) { return e.crtc_id == (uint32_t)(70+s); });
			assert(it != flips.end());
			auto e = *it; flips.erase(it);
			if (unknown) e.crtc_id = 0;
			assert(write(pipeFds[1], &e, sizeof e) == (ssize_t)sizeof e);
			// Actual linked libdrm consumes the event bytes, supplying v2/v3
			// callbacks synchronously based on the production event context.
			disp.handleEvents();
		}
		void paint(const Damage d[2], unsigned f)
		{
			for (int s = 0; s < 2; ++s)
				for (int y = d[s].y0; y < d[s].y1; ++y)
					for (int x = d[s].x0; x < d[s].x1; ++x)
						canvas[s][(size_t)y * sw[s] + x] = 0xff000000 + f;
		}
		static void step(std::initializer_list<int64_t> ticks)
		{
			assert(clockPlan.empty()); clockPlan = ticks; fakeClock = true;
		}
		static void done()
		{
			assert(clockPlan.empty()); fakeClock = false;
		}
		const Damage regions[2] = {{35,460,465,660}, {70,80,200,112}};
#ifdef HOMETIMING_STOCK
		void exactStock()
		{
			uint64_t sum = 0;
			for (unsigned f = 0; f < 36; ++f)
			{
				paint(regions, 11+f);
				timespec x{}, y{};
				clock_gettime(CLOCK_MONOTONIC, &x);
				assert(present(regions, false, false));
				clock_gettime(CLOCK_MONOTONIC, &y);
				int64_t elapsed = (int64_t)(y.tv_sec - x.tv_sec) * 1000000000 + y.tv_nsec - x.tv_nsec;
				sum += (uint64_t)elapsed;
				ack(f % 2);
				// Exact published renderer still blocks a second frame as
				// either panel's remaining event is withheld.
				for (int i = 0; i < 60; ++i) assert(!present(regions, false, false));
				assert(disp.flipPending());
				ack(1 - f % 2);
				assert(!disp.flipPending());
			}
			std::printf("exact alpha.65 uninstrumented, stock 36-frame present total mean=%llu us; waited for either outstanding panel\n",
				(unsigned long long)(sum / 36000));
		}
#else
		void plan(bool partial, int fast)
		{
			disp.homeTiming.configure(true);
			auto& o = disp.homeTiming;
			const int64_t t = 11000000, duration = partial ? 500 : 8000, u = t + duration;
			paint(regions, 7);
			step({t, t+1, u+1, u+5, u+35, u+50, u+350, u+355, u+380, u+400});
			assert(present(regions, partial, true)); done();
			assert(o.copy[0].mean() == (uint64_t)duration && o.copy[1].mean() == 300);
			assert(o.pixels[0] == (partial ? 108900 : 2073600) && o.pixels[1] == 4160);
			assert(o.ioctl[0].mean() == 30 && o.ioctl[1].mean() == 25);
			assert(o.dispatch[0].count == 0 && o.dispatch[1].count == 0);
			step({u+2100, u+2101}); ack(fast); done();
			for (int i = 0; i < 60; ++i)
			{
				// Do not call fake clock again before KMS delivers the slow
				// event: refusal retains the old scheduling path.
				step({}); assert(!present(regions, partial, true)); done();
			}
			assert(disp.flipPending() && o.dispatch[fast].count == 0 && o.dualWait.count == 0);
			step({u+8500, u+8502}); ack(1-fast); done();
			assert(!disp.flipPending());
			assert(o.dispatch[fast].mean() == (uint64_t)(2100 - (fast ? 380 : 35)));
			assert(o.dispatch[1-fast].mean() == (uint64_t)(8500 - (fast ? 35 : 380)));
			assert(o.dualWait.mean() == 8100 && o.dualLast[1-fast] == 1);
			std::printf("scripted %s, %s event first: copy upper=%llu lower=300 us; dispatch upper=%llu lower=%llu us; pair wait=8100 us\n",
				partial ? "partial" : "stock full-copy", fast ? "lower" : "upper",
				(unsigned long long)o.copy[0].mean(), (unsigned long long)o.dispatch[0].mean(),
				(unsigned long long)o.dispatch[1].mean());
		}
		void unknownOrLifecycle(bool blank)
		{
			disp.homeTiming.configure(true);
			auto& o = disp.homeTiming;
			paint(regions, 8); assert(present(regions, true, true));
			if (blank) disp.blank();
			ack(0); // known top, or configured legacy callback after invalidation
			ack(1, !blank);
			assert(!disp.flipPending() && o.ambiguous && o.unpaired == 1);
			assert(o.dualWait.count == 0 && o.dispatch[0].count == 0 && o.dispatch[1].count == 0);
			paint(regions, 9); assert(present(regions, false, true));
			const auto old = o.copy[0].count;
			ack(0); ack(1);
			assert(o.copy[0].count == old && !disp.flipPending());
		}
		void singleAndDefault()
		{
			auto& o = disp.homeTiming;
			const Damage only[2] = {{35,460,465,660}, {}};
			// Even requests explicitly flagged for tracing are no-ops if
			// the exact board did not enable tracing, including no clock call.
			step({}); assert(present(only, false, true)); ack(0); done();
			assert(!disp.flipPending() && o.copy[0].count == 0);
			disp.homeTiming.configure(true);
			paint(only, 10); assert(present(only, true, true)); ack(0);
			assert(o.single == 1 && o.dualWait.count == 0 && o.dispatch[1].count == 0);
		}
		void failedSubmit()
		{
			disp.homeTiming.configure(true);
			refusedCrtc = 70;
			paint(regions, 8);
			assert(present(regions, true, true)); // upper modeset fallback, lower queues as before
			refusedCrtc = 0;
			ack(1);
			assert(!disp.flipPending() && disp.failedFlips == 1 && disp.homeTiming.ambiguous);
			assert(disp.homeTiming.unpaired == 1 && disp.homeTiming.dispatch[1].count == 0);
		}
		void measuredCopy()
		{
			for (bool partial : {false,true})
			{
				disp.homeTiming.configure(true);
				for (unsigned f = 0; f < 36; ++f)
				{
					paint(regions, 11+f);
					assert(present(regions, partial, true));
					ack(f % 2); ack(1 - f % 2);
				}
				auto& o = disp.homeTiming;
				assert(o.copy[0].count == 36 && o.copy[1].count == 36 && o.dualWait.count == 36);
				std::printf("local real-clock %s (%llu frames): copy upper=%llu lower=%llu us mean; physical writes upper=%llu px/frame\n",
					partial ? "partial" : "stock full-copy", (unsigned long long)o.copy[0].count,
					(unsigned long long)o.copy[0].mean(), (unsigned long long)o.copy[1].mean(),
					(unsigned long long)o.pixels[0] / 36);
			}
		}
#endif
	};
}

int main()
{
#ifdef HOMETIMING_STOCK
	{ banana::HomeTimingFixture f; f.exactStock(); }
#else
	for (bool partial : {false,true}) for (int fast : {0,1}) { banana::HomeTimingFixture f; f.plan(partial, fast); }
	{ banana::HomeTimingFixture f; f.unknownOrLifecycle(false); }
	{ banana::HomeTimingFixture f; f.unknownOrLifecycle(true); }
	{ banana::HomeTimingFixture f; f.singleAndDefault(); }
	{ banana::HomeTimingFixture f; f.failedSubmit(); }
	{ banana::HomeTimingFixture f; f.measuredCopy(); }
	puts("Duo home timing: script separated both panels, unchanged waits, single, missing CRTC, old/aborted timing, stock callback, measured copy");
#endif
}
