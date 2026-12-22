#include <QApplication>
#include <QByteArrayView>
#include <QAudioFormat>
#include <QDBusMessage>
#include <QtConcurrentRun>
#include <qpa/qplatformwindow.h>
#include <QElapsedTimer>
#include <QThread>
#include <QWindow>
#include <QFile>
#include <QImage>
#include <QMetaObject>
#include <QPainter>
#include <QWidget>
#include <cstdio>

class Fixture final : public QWidget {
    Q_OBJECT
    void paintEvent(QPaintEvent *) override {
        QPainter p(this);
        p.fillRect(rect(), QColor(24, 56, 96));
        p.fillRect(QRect(1, 1, 3, 2), QColor(216, 40, 60));
    }
};

int main(int argc, char **argv) {
    // Use the private named Wayland socket only; reject inherited socket/X11.
    if (argc != 1 || qgetenv("QT_QPA_PLATFORM") != "wayland" ||
        qEnvironmentVariableIsSet("DISPLAY") || qgetenv("WAYLAND_DISPLAY") != "wayland-duo-smoke" || qEnvironmentVariableIsSet("WAYLAND_SOCKET"))
        return 78;
    QApplication app(argc, argv);
    if (app.platformName() != QStringLiteral("wayland") ||
        QByteArrayView(qVersion()) != "6.12.1") return 1;
    QAudioFormat format;
    format.setSampleRate(48000);
    format.setChannelCount(2);
    format.setSampleFormat(QAudioFormat::Int16);
    const auto bus = QDBusMessage::createSignal(QStringLiteral("/DuoQa"),
        QStringLiteral("org.banana.DuoQa"), QStringLiteral("Test"));
    const auto future = QtConcurrent::run([] { return 42; });
    if (!format.isValid() || format.bytesPerFrame() != 4 ||
        bus.type() != QDBusMessage::SignalMessage || future.result() != 42)
        return 7;
    QFile resource(QStringLiteral(":/proof/fixture.txt"));
    if (!resource.open(QIODevice::ReadOnly) || resource.readAll() != "Duo Qt6 offscreen ABI\n") return 2;
    Fixture w;
    if (QByteArray(w.metaObject()->className()) != "Fixture") return 3;
    w.resize(8, 6);
    w.show();
    QElapsedTimer timer;
    timer.start();
    while (!w.windowHandle()->isExposed() && timer.elapsed()<2500) {
        app.processEvents();
        QThread::msleep(5);
    }
    if (!w.windowHandle()->isExposed()) return 5;
    const auto *platform = w.windowHandle()->handle();
    if (platform == nullptr || platform->geometry().isEmpty()) return 6;
    QImage frame(w.size(), QImage::Format_RGB32);
    frame.fill(Qt::black);
    w.render(&frame);
    for (int y=0; y<6; ++y) for (int x=0; x<8; ++x) {
        const QColor expected = (x>=1 && x<4 && y>=1 && y<3)
            ? QColor(216,40,60) : QColor(24,56,96);
        if (frame.pixelColor(x,y) != expected) return 4;
    }
    std::puts("DUOLITE_QT6_WAYLAND_OK qpa=wayland xdg_surface=exposed widget_pixels=48 qt=6.12.1 modules=gui-private,concurrent,dbus,multimedia compositor_readback=not_tested drm=not_tested");
}
#include "main.moc"
