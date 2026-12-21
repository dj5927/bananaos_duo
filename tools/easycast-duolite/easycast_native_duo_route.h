/* SPDX-License-Identifier: MIT */
#ifndef EASYCAST_NATIVE_DUO_ROUTE_H
#define EASYCAST_NATIVE_DUO_ROUTE_H

#include <cstddef>
#include <cstdio>
#include <cstring>

/* Only the official firmware/model files can identify the hardware family.
 * Environment options may request a route but may not spoof the device. */
namespace easycast_native {
enum class Board { ordinary_linux, duo_lite };
enum class Outcome { sdl, legacy_direct, native_duo, block_duo, wrong_board, invalid_request };

inline bool exact(const char *value, const char *keyword) noexcept
{
    return value && std::strcmp(value, keyword) == 0;
}

inline Board board_identity(const char *name, std::size_t size,
                            const char *compatible, std::size_t bytes) noexcept
{
    if (name) {
        while (size && (name[size-1] == '\n' || name[size-1] == '\r'))
            --size;
        if (size == 7 && std::memcmp(name, "duolite", 7) == 0)
            return Board::duo_lite;
    }
    if (compatible && bytes <= 1024) {
        constexpr char code[] = "retroidpocket,duolite";
        for (std::size_t from = 0; from < bytes;) {
            const auto *end = static_cast<const char *>(
                std::memchr(compatible + from, '\0', bytes - from));
            if (!end)
                break;
            const auto length = static_cast<std::size_t>(end - (compatible + from));
            if (length == sizeof(code)-1 && std::memcmp(compatible + from, code, length) == 0)
                return Board::duo_lite;
            from += length + 1;
        }
    }
    return Board::ordinary_linux;
}

inline std::size_t read_property(const char *path, char *buf, std::size_t cap) noexcept
{
    std::FILE *file = std::fopen(path, "rb");
    if (!file)
        return 0;
    const std::size_t read = std::fread(buf, 1, cap, file);
    const bool ok = !std::ferror(file) && read < cap;
    std::fclose(file);
    return ok ? read : 0;
}

inline Board firmware_board() noexcept
{
    char name[32], compatible[1025];
    const auto size = read_property("/etc/banana/board", name, sizeof(name));
    const auto bytes = read_property("/proc/device-tree/compatible", compatible, sizeof(compatible));
    return board_identity(name,size,compatible,bytes);
}

/* This contract is consumed BEFORE an SDL Vulkan window or legacy DRM object
 * is acquired. compiled_native is never true until an explicit provider is
 * built and selected by the owner. No implicit GPU or renderer fallback. */
inline Outcome select(Board board, const char *legacy_request,
                      const char *native_request, bool compiled_native) noexcept
{
    const bool legacy = exact(legacy_request,"1");
    const bool native = exact(native_request,"1");
    if (native_request && native_request[0] && !native && !exact(native_request,"0"))
        return Outcome::invalid_request;
    if (board == Board::duo_lite) {
        // This is the EasyCast process, not BananaOS's external Flycast.
        if (native && !legacy && compiled_native)
            return Outcome::native_duo;
        if (legacy || native)
            return Outcome::block_duo;
        return Outcome::sdl;
    }
    if (native)
        return Outcome::wrong_board;
    return legacy ? Outcome::legacy_direct : Outcome::sdl;
}

inline const char *blocking_reason(Outcome route) noexcept
{
    switch (route) {
    case Outcome::block_duo: return "Duo Lite native EasyCast presenter is not qualified";
    case Outcome::wrong_board: return "Duo Lite presenter may not start on other hardware";
    case Outcome::invalid_request: return "Invalid native EasyCast renderer opt-in";
    default: return nullptr;
    }
}
}
#endif
