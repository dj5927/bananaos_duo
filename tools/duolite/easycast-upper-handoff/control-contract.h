// SPDX-License-Identifier: MIT
#pragma once
#include <array>
#include <cstddef>
#include <string_view>

namespace easycast_duo_owner {
enum class Action { none, quit, menu_toggle, toggle_fps };

// Firmware sends newline-delimited commands over its owner control channel.
// This is a parser fixture only: no opening a global FIFO, no input device
// registration or callback side effects. Not linked into the package binary.
class Commands {
public:
    Action byte(char c) noexcept {
        if (quit_) return Action::none;
        if (c != '\n') {
            if (c < 32 || c >= 127 || length_ == line_.size()) discard_ = true;
            else if (!discard_) line_[length_++] = c;
            return Action::none;
        }
        const auto s = !discard_ ? std::string_view(line_.data(), length_) : std::string_view{};
        length_ = 0; discard_ = false;
        if (s == "QUIT") { quit_=true; return Action::quit; }
        if (s == "MENU_TOGGLE") return Action::menu_toggle;
        if (s == "TOGGLE_FPS") return Action::toggle_fps;
        return Action::none; // do not execute RESET, save/load, or unknown bytes
    }
private:
    std::array<char, 24> line_{};
    std::size_t length_ = 0;
    bool discard_ = false, quit_ = false;
};
}
