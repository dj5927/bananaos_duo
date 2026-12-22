#pragma once
#include <fstream>
#include <string>
#include <unistd.h>

namespace duoEasyRpg {
// Production always calls with "/"; the explicit root also enables non-device fixtures.
inline bool available(const std::string& root)
{
    const auto base = root == "/" ? std::string() : root;
    std::ifstream read(base + "/usr/share/banana/duolite/easyrpg-kms-pilot");
    std::string marker;
    return std::getline(read, marker) && marker == "duolite-easyrpg-kms-pilot-v1" &&
        access((base + "/usr/lib/banana/duolite-easyrpg/easyrpg/easyrpg-player").c_str(), X_OK) == 0;
}
}
