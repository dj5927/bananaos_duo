#pragma once
#include <string_view>

namespace banana {
// The launcher and each frontend share a session-private stdout FIFO. Select
// an owner from that transport, not the saved frontend preference (preflight
// can fall back) or the system/core name. Physical input is already consumed
// by BananaFront; forwarding a second toggle can close its menu immediately.
class DuoGameMenu {
public:
    enum Action { Wait, OpenRetroArchHost, OpenBananaFront, Unavailable };
    explicit DuoGameMenu(bool enabled) : enabled_(enabled) {}
    bool enabled() const { return enabled_; }
    bool route(std::string_view line) {
        if (!enabled_) return false;
        Engine next;
        if (line == "BANANA_DUO_MENU_ROUTE RETROARCH") next = RetroArch;
        else if (line == "BANANA_DUO_MENU_ROUTE BANANAFRONT") next = BananaFront;
        else return false;
        if (engine_ == Unknown) engine_ = next;
        else if (engine_ != next) engine_ = Conflict;
        return true;
    }
    bool physical() const { return enabled_ && engine_ == RetroArch; }
    bool frontendRequest(std::string_view line) const {
        return physical() && line == "BANANA_DUO_MENU_REQUEST";
    }
    void request(double now) {
        if (enabled_ && !pending_) { pending_ = true; deadline_ = now + 1000; }
    }
    Action take(double now) {
        if (!pending_ || (engine_ == Unknown && now < deadline_)) return Wait;
        pending_ = false;
        if (engine_ == RetroArch) return OpenRetroArchHost;
        if (engine_ == BananaFront) return OpenBananaFront;
        return Unavailable;
    }
    static constexpr const char* openCommand = "BANANA_DUO_MENU_OPEN\n";
private:
    enum Engine { Unknown, RetroArch, BananaFront, Conflict };
    Engine engine_ = Unknown;
    bool enabled_, pending_ = false;
    double deadline_ = 0;
};
}
