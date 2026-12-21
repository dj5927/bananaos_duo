#!/usr/bin/env python3
"""Generate, locally only, an auditable VMU-only test TU from exact upstream 0.3.3."""
import argparse
import hashlib
from pathlib import Path
import tarfile


SHA = '290194a5c07080b0c96b101b475ab784a2c816af8a51381142ad9b54fb2e24ee'


def between(source, start, stop):
    if source.count(start) != 1:
        raise ValueError(f'nonunique source seam: {start!r}')
    off = source.index(start)
    return source[off:source.index(stop, off + len(start))]


def extract(archive, output):
    with archive.open('rb') as f:
        if hashlib.file_digest(f, 'sha256').hexdigest() != SHA:
            raise ValueError('not the exact upstream v0.3.3 GPL source archive')
        f.seek(0)
        required = set('source/core/' + p for p in (
            'ui/duo.h','ui/duo_impl.h','hw/maple/maple_devs.cpp',
            'hw/maple/maple_cfg.cpp','rend/osd.cpp','rend/vulkan/duo_drm.h',
            'ui/duo_linux.h','ui/duo_art.h','ui/duo_menu.h',
        ))
        members = {}
        with tarfile.open(fileobj=f, mode='r|gz') as tar:
            for member in tar:
                if member.name not in required:
                    continue
                if member.name in members or not member.isfile() or member.size > 2 * (1 << 20):
                    raise ValueError(f'nonunique or non-source member: {member.name}')
                with tar.extractfile(member) as content:
                    members[member.name] = content.read().decode('utf-8')
        if set(members) != required:
            raise ValueError('missing pinned VMU source member')
        def read(path):
            return members['source/core/' + path]

        duo_h = read('ui/duo.h')
        duo = read('ui/duo_impl.h')
        maple = read('hw/maple/maple_devs.cpp')
        maple_config = read('hw/maple/maple_cfg.cpp')
        osd = read('rend/osd.cpp')
        drm = read('rend/vulkan/duo_drm.h')
        touch = read('ui/duo_linux.h')
        art = read('ui/duo_art.h')
        menu = read('ui/duo_menu.h')

    frame = between(duo, 'using Frame=std::array<unsigned,640*480>;',
                    '// Only stop acceleration started by Duo.')
    actions = between(duo, 'static void action(int id,u64 now){', ' if(!game_started){')
    panel_lcd = between(duo, 'struct LcdArea {', 'void update(){')
    update = duo[duo.index('void update(){'):]
    upload = between(update, '  std::lock_guard<std::mutex> lock(video);', '  changed.notify_one();')
    hide_buttons = between(update, ' if(!visible||solo){', ' if(!visible){')
    maple_lcd = between(maple, 'u8 white=0xff,black=0x00;', '\n\t\t\t\t\t\trelayMapleLink();')
    selected = '\n'.join(ln for ln in duo.splitlines() if ln.startswith((
        'static PanelFrame publishedLayout', 'static std::atomic<bool> dirty',
        'static bool stateBusy', 'static u64 ignoreStateUntil', 'std::atomic<bool> muted',
        'static int confirm=', 'static std::string notice')))
    if len(selected.splitlines()) != 7:
        raise ValueError('upstream VMU state seams changed')
    glyph = between(art, 'static const unsigned char glyphs[][5]={', '\n};') + '\n};\n'

    # GLib/ImGui/config/save methods are not linked. The harness invokes the
    # genuine isolated decode, LCD draw/input, publication and paint code.
    out = (
        '// SPDX-License-Identifier: GPL-2.0-or-later\n'
        '// Generated from EasyCast v0.3.3 at b6ae9335; local fixture only.\n'
        + duo_h + '\n' + menu + '\nnamespace duo {\n'
        + glyph + selected + '\n' + frame
        + between(duo, 'void reset(){', 'static Palette p;')
        + 'namespace keys { bool open=false,panel=false; std::atomic<int> tapped{-1}; int at(int,int){return -1;} }\n'
        + between(duo, 'static void box(int x,int y,int w,int h,unsigned c){', 'static void feedback')
        + actions + ' (void)now;\n}\n'
        + panel_lcd
        + 'void fixtureMode(bool visible,bool solo){\n' + hide_buttons + '}\n'
        + '''// Harness drives the actual LCD and publication seams, not update's IO/GUI branches.
void fixtureFrame(bool solo){
 bool full=true;
 auto const& lcd=solo?largeLcd:panelLcd;
 int prior=selected;
 lcdPaper=0xb6c194; lcdInk=0x263327;
 background.fill(0xff112233); canvas=background; drawLcd(lcd,solo);
'''
        + upload + '}\n'
        + between(touch, 'class PanelTouchFrames {', '\nclass PanelTouch {')
        + '}\n'
        + between(osd, 'u32 vmu_lcd_data[8][48 * 32];', 'static const int lightgunCrosshairData')
        + 'struct MapleDev { int bus_id, bus_port; };\n'
        + 'struct MapleConfigMap { MapleDev* dev; void SetImage(u8* img); };\n'
        + between(maple_config, 'void MapleConfigMap::SetImage(u8 *img)', 'void MapleConfigMap::GetAbsCoordinates')
        + 'void sendMapleLcd(u8* lcd_data,MapleConfigMap* config){ u8 lcd_data_decoded[48*32];\n'
        + maple_lcd + '\n}\n'
        + '''struct RGDSReferencePresenter {
    struct Mode { unsigned hdisplay, vdisplay; };
    struct Frame { void* pixels; size_t pitch; };
    Mode mode;
    std::unique_ptr<unsigned[]> image;
'''
        + between(drm, '    void paint(Frame &b,duo::PanelFrame layout) {', '    // Called only until the first usable')
        + '};\n'
    )
    with output.open('x', encoding='utf-8') as f:
        f.write(out)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('source_archive', type=Path)
    parser.add_argument('output_header', type=Path)
    args = parser.parse_args()
    try:
        extract(args.source_archive, args.output_header)
    except (OSError, tarfile.TarError, KeyError, ValueError) as e:
        parser.exit(1, f'VMU fixture: {e}\n')


if __name__ == '__main__':
    main()
