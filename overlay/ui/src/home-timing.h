#pragma once
#include <algorithm>
#include <cstdint>
#include <cstddef>
#include <cstdio>
#include <ctime>

namespace banana
{
	// A userspace observer. No DRM ownership, FDs, callbacks, polling or screen writes.
	inline int64_t homeUs()
	{
		timespec ts{};
		if (clock_gettime(CLOCK_MONOTONIC, &ts) != 0) return -1;
		return (int64_t)ts.tv_sec * 1000000 + ts.tv_nsec / 1000;
	}

	struct HomeSample
	{
		uint64_t count = 0, sum = 0, largest = 0;
		void add(int64_t delta)
		{
			if (delta < 0) return;
			++count; sum += delta; largest = std::max(largest, (uint64_t)delta);
		}
		uint64_t mean() const { return count ? sum / count : 0; }
	};

	struct HomeTiming
	{
		bool enabled = false, ambiguous = false;
		HomeSample copy[2], ioctl[2], dispatch[2], dualWait;
		uint64_t pixels[2] = {}, dualLast[2] = {}, single = 0, unpaired = 0;

		void configure(bool usable) { *this = HomeTiming{}; enabled = usable; }
		bool waiting() const { return mask != 0; }
		bool begin(int64_t now)
		{
			if (!enabled || ambiguous || mask || now < 0) return false;
			if (nextReport < 0) nextReport = now + intervalUs;
			first[0] = first[1] = -1;
			received[0] = received[1] = -1;
			batchEnd = -1; paired = false;
			return true;
		}
		void copied(int p, int64_t a, int64_t b, size_t nativePixels)
		{
			pixels[p] += nativePixels;
			if (a >= 0 && b >= a) copy[p].add(b - a);
		}
		void submitted(int p, int64_t a, int64_t b, bool accepted)
		{
			if (ambiguous) return;
			if (a >= 0 && b >= a) ioctl[p].add(b - a);
			if (!accepted) return;
			mask |= 1u << p;
			first[p] = b;
		}
		void end(int64_t now)
		{
			batchEnd = now;
			paired = mask == 3;
			if (mask && now < 0) invalidate(true);
		}
		void event(int p, int before, int64_t delivered)
		{
			if (!mask || ambiguous) return;
			const int n = ((mask & 1) != 0) + ((mask & 2) != 0);
			if (p < 0 || p >= 2 || before != n || !(mask & (1u << p)) ||
				first[p] < 0 || batchEnd < 0 || delivered < first[p])
			{
				invalidate(true);
				return;
			}
			mask &= ~(1u << p);
			received[p] = delivered;
			// Commit samples only once every expected event was matched.
			// A frame whose second callback is stale/unknown yields no timing.
			if (!mask)
			{
				for (int s = 0; s < 2; ++s)
					if (received[s] >= 0) dispatch[s].add(received[s] - first[s]);
				if (paired)
				{
					dualWait.add(delivered - batchEnd);
					++dualLast[p];
				}
				else ++single;
			}
		}
		void invalidate(bool pendingAtBoundary)
		{
			if (!enabled || (!mask && !pendingAtBoundary)) return;
			if (!ambiguous) ++unpaired;
			mask = 0;
			// Same userdata can be reused after a modeset. Do not pair any
			// further events from that fd after a cancellation ambiguity.
			ambiguous = true;
		}
		void report(int64_t now, bool final = false)
		{
			if (!enabled || now < 0 || nextReport < 0 || (!final && now < nextReport)) return;
			const uint64_t outstanding = mask != 0;
			nextReport = now + intervalUs;
			if (!(copy[0].count || copy[1].count || unpaired || outstanding)) return;
			auto panel = [this](int i, const char* role)
			{
				std::fprintf(stderr,
				    " %s(copy_n=%llu copy_mean_us=%llu copy_max_us=%llu pixels=%llu submit_mean_us=%llu dispatch_n=%llu dispatch_mean_us=%llu dispatch_max_us=%llu)",
				    role, ull(copy[i].count), ull(copy[i].mean()), ull(copy[i].largest), ull(pixels[i]),
				    ull(ioctl[i].mean()), ull(dispatch[i].count), ull(dispatch[i].mean()), ull(dispatch[i].largest));
			};
			std::fprintf(stderr, "banana-ui: home-timing");
			panel(0, "upper"); panel(1, "lower");
			std::fprintf(stderr, " pair_n=%llu pair_wait_mean_us=%llu pair_wait_max_us=%llu upper_dispatched_last=%llu lower_dispatched_last=%llu single_n=%llu outstanding=%llu ambiguous=%llu\n",
			    ull(dualWait.count), ull(dualWait.mean()), ull(dualWait.largest), ull(dualLast[0]), ull(dualLast[1]),
			    ull(single), ull(outstanding), ull(unpaired));
			for (int s = 0; s < 2; ++s)
			{
				copy[s] = {}; ioctl[s] = {}; dispatch[s] = {};
				pixels[s] = dualLast[s] = 0;
			}
			dualWait = {}; single = unpaired = 0;
		}

	private:
		static unsigned long long ull(uint64_t v) { return static_cast<unsigned long long>(v); }
		static constexpr int64_t intervalUs = 2000000;
		int64_t nextReport = -1, batchEnd = -1, first[2] = {-1, -1}, received[2] = {-1, -1};
		unsigned mask = 0;
		bool paired = false;
	};
}
