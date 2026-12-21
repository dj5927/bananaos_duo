#pragma once
#include <algorithm>
#include <cstdint>
#include <cstddef>
#include <cstdlib>
#include <vector>

namespace banana
{
	struct ScanoutRect { int x0, y0, x1, y1; };

	// Fit a logical canvas into a native panel, with clockwise rotation and black borders.
	inline size_t fitScanout(uint8_t* dst, size_t pitch, int width, int height, int rotation,
		const uint32_t* src, int sw, int sh, const ScanoutRect* changed = nullptr)
	{
		bool sideways = rotation == 90 || rotation == 270;
		int ow = sideways ? height : width, oh = sideways ? width : height;
		int fw = ow, fh = (int)((int64_t)ow * sh / sw);
		if (fh > oh) { fh = oh; fw = (int)((int64_t)oh * sw / sh); }
		// Rounded logical widths (1707x960 -> 1920x1080) need one common
		// scale. Scaling X by 1707/1920 but Y by 960/1080 changes which
		// dither columns get duplicated partway across the panel: a bright seam.
		const bool uniformScale = std::abs(fw - ow) <= 1 && std::abs(fh - oh) <= 1 &&
			std::abs((int64_t)sw * oh - (int64_t)sh * ow) * 1000 <= (int64_t)sh * ow;
		if (uniformScale) { fw = ow; fh = oh; }
		fw = std::max(fw, 1); fh = std::max(fh, 1);
		int left = (ow - fw) / 2, top = (oh - fh) / 2;
		auto sourceX = [&](int at, int span) {
			return std::min(sw - 1, (int)((int64_t)at * (uniformScale ? sh : sw) / (uniformScale ? oh : span)));
		};
		std::vector<int> columns(width, -1), rows(height, -1);
		for (int x = 0; x < width; x++)
		{
			int at = rotation == 90 || rotation == 180 ? width - 1 - x : x;
			at -= sideways ? top : left;
			int span = sideways ? fh : fw;
			if (at >= 0 && at < span)
				columns[x] = sideways ? (int)((int64_t)at * sh / span) * sw : sourceX(at, span);
		}
		for (int y = 0; y < height; y++)
		{
			int at = rotation == 180 || rotation == 270 ? height - 1 - y : y;
			at -= sideways ? left : top;
			int span = sideways ? fw : fh;
			if (at >= 0 && at < span)
				rows[y] = sideways ? sourceX(at, span) : (int)((int64_t)at * sh / span) * sw;
		}
		int x0 = 0, y0 = 0, x1 = width, y1 = height;
		if (changed)
		{
			// The caller already initialized the whole buffer with this geometry;
			// inverse nearest-neighbor spans only touch pixels mapped to damage.
			// The original forward sampling/rounding is shared with the full copy.
			auto span = [sw](const std::vector<int>& map, bool sourceY, int lo, int hi, int& begin, int& end)
			{
				begin = (int)map.size(); end = 0;
				for (size_t i = 0; i < map.size(); ++i)
				{
					if (map[i] < 0) continue;
					int at = sourceY ? map[i] / sw : map[i];
					if (at >= lo && at < hi) { begin = std::min(begin, (int)i); end = (int)i + 1; }
				}
			};
			span(columns, sideways,
				sideways ? changed->y0 : changed->x0, sideways ? changed->y1 : changed->x1, x0, x1);
			span(rows, !sideways,
				sideways ? changed->x0 : changed->y0, sideways ? changed->x1 : changed->y1, y0, y1);
			if (x0 >= x1 || y0 >= y1) return 0;
		}
		for (int y = y0; y < y1; y++)
		{
			auto row = reinterpret_cast<uint32_t*>(dst + (size_t)y * pitch);
			for (int x = x0; x < x1; x++)
				row[x] = rows[y] >= 0 && columns[x] >= 0 ? src[(size_t)rows[y] + columns[x]] : 0;
		}
		return (size_t)(x1 - x0) * (y1 - y0);
	}
}
