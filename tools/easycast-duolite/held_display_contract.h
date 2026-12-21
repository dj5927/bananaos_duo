// SPDX-License-Identifier: MIT
#pragma once
#include <array>
#include <cstddef>
#include <cstdint>

namespace easycast_duolite
{
    // Values must come from an authorized display owner, not a child request.
    // A qualified snapshot is only shape evidence. This file never opens an FD,
    // creates/revokes a lease, changes modes/power, or authorizes a launch.
    struct HeldRoute {
        uint32_t connector = 0, crtc = 0, primary = 0;
        uint16_t width = 0, height = 0;
    };
    struct HeldLayout {
        HeldRoute top, lower;
        uint32_t optionalTopOverlay = 0;  // zero for an exact primary-only lease
        bool routesVerifiedByOwner = false;
    };
    struct HeldObjects {
        std::array<uint32_t,4> ids{};
        size_t count = 0;
        bool verifiedFromAuthorizedLease = false;
    };
    enum class HeldResult {
        ShapeOnly, UnknownRoute, Pending, OwnerChanged, WrongLease,
        LowerRetainedNoChannel, UnexpectedDescriptor, ExitNotConfirmed,
        LeaseStillOpen, OverlayStillAttached, HomeUnproven
    };

    inline bool distinctIds(const std::array<uint32_t,7>& ids, size_t count)
    {
        if (count > ids.size()) return false;
        for (size_t i = 0; i < count; ++i) {
            if (!ids[i]) return false;
            for (size_t j = 0; j < i; ++j) if (ids[i] == ids[j]) return false;
        }
        return true;
    }
    inline bool validHeldLayout(HeldLayout a)
    {
        return a.routesVerifiedByOwner &&
               a.top.width == 1080 && a.top.height == 1920 &&
               a.lower.width == 1280 && a.lower.height == 960 &&
               distinctIds({a.top.connector, a.top.crtc, a.top.primary,
                            a.lower.connector, a.lower.crtc, a.lower.primary,
                            a.optionalTopOverlay}, a.optionalTopOverlay ? 7 : 6);
    }

    // Existing stock route is top-only. Explicitly reject attempts to treat
    // a lower/foreign object or unrelated descriptor as part of that lease.
    inline bool isExactTopLease(HeldLayout a, HeldObjects b)
    {
        if (!validHeldLayout(a) || !b.verifiedFromAuthorizedLease || b.count < 3 || b.count > 4 ||
            (b.count == 4 && !a.optionalTopOverlay))
            return false;
        const std::array<uint32_t,4> expected{a.top.connector,a.top.crtc,a.top.primary,
                                              a.optionalTopOverlay};
        for (size_t i = 0; i < b.count; ++i) {
            if (!b.ids[i]) return false;
            bool found = false;
            for (size_t j = 0; j < b.count; ++j) found |= b.ids[i] == expected[j];
            if (!found) return false;
            for (size_t j = 0; j < i; ++j) if (b.ids[i] == b.ids[j]) return false;
        }
        return true;
    }

    struct HeldLaunch {
        HeldLayout layout;
        HeldObjects lease;
        uint64_t ownerGeneration = 0;
        bool ownerRetained = false, ownerCloexec = false, ownerModesUnchanged = false;
        bool onlyApprovedChildDescriptors = false;
        bool flipPending = false, lowerOwned = false, lowerChannelReady = false;
    };

    inline HeldResult qualifyHeldLaunch(const HeldLaunch& a)
    {
        if (!validHeldLayout(a.layout)) return HeldResult::UnknownRoute;
        if (!a.ownerGeneration || !a.ownerRetained || !a.ownerModesUnchanged)
            return HeldResult::OwnerChanged;
        if (!a.ownerCloexec || !a.onlyApprovedChildDescriptors)
            return HeldResult::UnexpectedDescriptor;
        if (a.flipPending) return HeldResult::Pending;
        if (!isExactTopLease(a.layout,a.lease)) return HeldResult::WrongLease;
        if (!a.lowerOwned || !a.lowerChannelReady) return HeldResult::LowerRetainedNoChannel;
        return HeldResult::ShapeOnly;
    }

    struct HeldExit {
        uint64_t ownerGeneration = 0;
        bool childReaped = false, ownerRetained = false, ownerModesUnchanged = false;
        bool noLiveLesseeVerified = false, flipPending = false;
        bool frameAndTouchDisconnected = false, staleFrameDiscarded = false;
        bool freshUpperHomeObserved = false, freshLowerHomeObserved = false;
    };
    inline HeldResult qualifyHeldExit(const HeldLaunch& start, const HeldExit& end)
    {
        const auto begin = qualifyHeldLaunch(start);
        if (begin != HeldResult::ShapeOnly) return begin;
        if (!end.childReaped) return HeldResult::ExitNotConfirmed;
        // Compare an actual owner generation, not its reusable numeric fd.
        if (end.ownerGeneration != start.ownerGeneration || !end.ownerRetained || !end.ownerModesUnchanged)
            return HeldResult::OwnerChanged;
        if (!end.noLiveLesseeVerified) return HeldResult::LeaseStillOpen;
        if (!end.frameAndTouchDisconnected || !end.staleFrameDiscarded)
            return HeldResult::OverlayStillAttached;
        if (end.flipPending) return HeldResult::Pending;
        if (!end.freshUpperHomeObserved || !end.freshLowerHomeObserved) return HeldResult::HomeUnproven;
        return HeldResult::ShapeOnly;
    }
}
