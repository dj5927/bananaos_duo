// SPDX-License-Identifier: MIT
#include <QApplication>
#include <QDBusMessage>
#include <QMediaFormat>
#include <QWidget>
#include <QtConcurrentRun>
#include <qpa/qplatformnativeinterface.h>

#include "vulkan_wayland.h"

#include <cstdio>
#include <dlfcn.h>
#include <memory>

struct DlClose {
    void operator()(void* handle) const noexcept { dlclose(handle); }
};
using DlHandle = std::unique_ptr<void, DlClose>;

int main(int argc, char** argv) {
    if (argc != 1 || qgetenv("QT_QPA_PLATFORM") != "wayland" ||
        qgetenv("WAYLAND_DISPLAY") != "wayland-duo-smoke" ||
        qEnvironmentVariableIsEmpty("XDG_RUNTIME_DIR") ||
        qEnvironmentVariableIsSet("WAYLAND_SOCKET") ||
        qEnvironmentVariableIsSet("BANANA_DRM_LEASE_FD")) {
        std::fputs("Use the private Duo Wayland QA runner.\n", stderr);
        return 2;
    }

    QApplication app(argc, argv);
    if (app.platformName() != QStringLiteral("wayland") ||
        QApplication::platformNativeInterface() == nullptr)
        return 3;

    // Exercise RF's Qt link dependencies. No device, audio stream or DBus session is opened.
    const auto msg = QDBusMessage::createSignal(QStringLiteral("/qa"),
                                                QStringLiteral("org.banana.QA"),
                                                QStringLiteral("Done"));
    QMediaFormat format;
    const auto codec = format.audioCodec();
    auto task = QtConcurrent::run([codec] { return static_cast<int>(codec); });
    task.waitForFinished();
    if (msg.type() != QDBusMessage::SignalMessage ||
        task.result() != static_cast<int>(codec))
        return 3;

    // Resolve the same Vulkan loader name used by Linux RF. Do not open DRM or
    // create a VkSurfaceKHR: this is not a real compositor or scanout test.
    DlHandle loader(dlopen("libvulkan.so.1", RTLD_NOW | RTLD_LOCAL));
    if (!loader) {
        std::fprintf(stderr, "libvulkan.so.1: %s\n", dlerror());
        return 4;
    }
    auto* symbol = dlsym(loader.get(), "vkGetInstanceProcAddr");
    Dl_info loaded{};
    if (symbol && dladdr(symbol, &loaded) && loaded.dli_fname)
        std::printf("Vulkan loader: %s\n", loaded.dli_fname);
    const auto get_proc = reinterpret_cast<PFN_vkGetInstanceProcAddr>(symbol);
    const int result = test_wayland_instance(get_proc, stderr);
    if (result != 0)
        return result;
    // Reference Widgets without creating or presenting a physical window.
    QWidget widget;
    std::printf("RF_QT_WSI_PREFLIGHT_OK qt=%s platform=wayland\n", qVersion());
    return 0;
}
