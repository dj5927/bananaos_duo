#!/usr/bin/env python3
"""Replay the stock launcher entrypoints and test the real RA face-layout helper."""
import argparse
import os
from pathlib import Path
import re
import subprocess as sp
import tempfile
import unittest

repo=Path(__file__).resolve().parents[1]
patched=repo/"overlay/system/rootfs/usr/libexec/banana"
source_branch_patch=repo/"overlay/buildroot/patches/retroarch/0011-duolite-gameplay-face-layout.patch"
parser=argparse.ArgumentParser()
parser.add_argument("--prepared-root",required=True,type=Path,
                    help="Prepared exact port tree supplying the unchanged run-retroarch wrapper.")
parser.add_argument("--libretro-include",required=True,type=Path,
                    help="Directory of pinned v1.22.2 libretro.h from the exact RA checkout.")
args=parser.parse_args()
sys_root=args.prepared_root/"system/rootfs/usr/libexec/banana"
path_pattern=re.compile(r"(?<![A-Za-z0-9_])/(data|etc|run|usr|sys|proc)(?=/|\b)")

class FaceLayout(unittest.TestCase):
 def test_launch_and_rescue(self):
  with tempfile.TemporaryDirectory(prefix="duo-face-tests-") as tmp:
   t=Path(tmp)
   def put(rel,body,ex=False):
    f=t/rel;f.parent.mkdir(parents=True,exist_ok=True);f.write_text(body)
    if ex:f.chmod(0o755)
    return f
   prefix="usr/libexec/banana/"
   for name in ("run-retroarch","run-ra-menu","run-retroarch-duolite","retroarch-controls-duolite",
                "emulator-defaults","retroarch-duolite"):
    target=patched/name if (patched/name).exists() else sys_root/name
    put(prefix+name,path_pattern.sub(lambda m: tmp+m.group(),target.read_text()),True)
   put("usr/bin/retroarch","#!/bin/sh\nexec "+tmp+"/usr/libexec/banana/retroarch-duolite \"$@\"\n",True)
   put(prefix+"retroarch.real",'''#!/bin/sh
printf '%s\n' "$BANANA_RA_APPEND_CONFIG" > "$FIXTURE/cfg-path"
cat "$BANANA_RA_APPEND_CONFIG" > "$FIXTURE/generated"
printf '%s\n' "${BANANA_DUOLITE_FACE_LAYOUT:-none}" > "$FIXTURE/policy"
printf '%s\n' "$@" > "$FIXTURE/args"
cat "$FIXTURE/run/banana/ra-buttons" > "$FIXTURE/hotkeys" 2>/dev/null || :
exit "${FIXTURE_RETURN:-0}"
''',True)
   put("usr/share/banana/duolite/retroarch.cfg",'input_driver = "sdl2"\n')
   put("usr/share/banana/portmaster/gamecontrollerdb-duolite.txt",
       "0300bb1b242f00000100000001000000,Retroid Pocket Duo Lite Gamepad,a:b1,b:b0,x:b2,y:b3,platform:Linux,\n")
   put("etc/banana/board","duolite\n");put("etc/banana/settings.conf","face_layout = nintendo\n")
   put("usr/lib/libretro/pcsx_rearmed_libretro.so","")
   card=put("data/banana/settings.conf","")
   rom=str(put("data/roms/psx/demo game.chd","fixture only"))
   # Realistic libretro values: B=0, Y=1, A=8, X=9; preserve the entire card.
   remap=put("data/retroarch/config/remaps/PCSX-ReARMed/demo game.rmp",
             'input_player1_btn_a = "10"\ninput_player1_btn_b = "8"\ninput_player1_btn_x = "0"\n')
   config=put("data/retroarch/retroarch.cfg",
       'menu_driver = "ozone"\ninput_remapping_directory = "/data/retroarch/config/remaps"\n'
       'input_menu_swap_ok_cancel_buttons = "true"\n')
   original=(config.read_bytes(),remap.read_bytes())
   env=dict(os.environ, PATH=str(t/"usr/bin")+":"+os.environ["PATH"],FIXTURE=tmp,
       BANANA_SYSTEM="psx",BANANA_DUOLITE_FACE_LAYOUT="stale-client-env")
   launch=t/(prefix+"run-retroarch")
   def run(body,code=0,menu=False):
    card.write_text(body)
    flags=[str(t/(prefix+"run-ra-menu"))] if menu else [str(launch),"pcsx_rearmed",rom]
    out=sp.run(flags,capture_output=True,text=True,timeout=8,env=env|{"FIXTURE_RETURN":str(code)})
    self.assertEqual(out.returncode,code,(out.stderr,out.stdout))
    self.assertEqual((config.read_bytes(),remap.read_bytes()),original)
    self.assertFalse((t/"run/banana/retroarch-native.cfg").exists())
    self.assertFalse((t/"run/banana/ra-buttons").exists())
    return (t/"policy").read_text().strip(),(t/"generated").read_text(),(t/"hotkeys").read_text()
   legacy="ra_swap_ab.psx=on\nra_btn_l2.psx=save\n"
   for layout in ("nintendo","xbox"):
    mode,generated,hot=run("face_layout="+layout+"\n"+legacy)
    self.assertEqual(mode,layout)
    self.assertNotRegex(generated,r"input_player1_[abxy]_btn")
    self.assertIn('input_player1_l2_btn = "30"',generated)
    self.assertEqual(hot,"l2 SAVE_STATE\n")
   d,c,_=run(legacy)
   self.assertEqual(d,"nintendo"); self.assertNotRegex(c,r"input_player1_[abxy]_btn")
   d,c,_=run("face_layout=individual\n"+legacy)
   self.assertEqual(d,"none")
   self.assertIn('input_player1_a_btn = "1"\ninput_player1_b_btn = "0"',c)
   self.assertIn('input_player1_x_btn = "3"\ninput_player1_y_btn = "2"',c)
   d,c,_=run("face_layout=individual\n"+legacy+"ra_swap_xy.psx=off\n")
   self.assertEqual(d,"none")
   self.assertRegex(c,r"input_player1_a_btn")
   self.assertNotRegex(c,r"input_player1_[xy]_btn")
   d,c,_=run("face_layout=individual\nra_swap_xy.psx=on\n")
   self.assertEqual(d,"none");self.assertNotRegex(c,r"input_player1_[ab]_btn")
   self.assertRegex(c,r"input_player1_x_btn")
   d,_,_=run("face_layout=xbox\n",code=7);self.assertEqual(d,"xbox")
   d,_,_=run("face_layout=nintendo\n");self.assertEqual(d,"nintendo")
   d,c,h=run("face_layout=xbox\n"+legacy,menu=True)
   self.assertEqual(d,"none")
   self.assertEqual(c,'stdin_cmd_enable = "true"\nconfig_save_on_exit = "true"\n');self.assertEqual(h,"")

 def test_all_gameplay_masks(self):
  patch=source_branch_patch.read_text()
  markers=patch.index("+++ b/input/banana_duolite_face_layout.h\n")
  start=patch.index("\n",patch.index("@@",markers))+1
  stop=patch.index("\n--- a/input/input_driver.c",start)
  header="\n".join(l[1:] for l in patch[start:stop].splitlines() if l.startswith("+"))+"\n"
  with tempfile.TemporaryDirectory(prefix="duo-face-native-") as tmp:
   t=Path(tmp);(t/"banana_duolite_face_layout.h").write_text(header)
   (t/"probe.c").write_text('''
#include <assert.h>
#include "banana_duolite_face_layout.h"
int main(void)
{
 const unsigned output_ids[4] = { RETRO_DEVICE_ID_JOYPAD_A, RETRO_DEVICE_ID_JOYPAD_B,
    RETRO_DEVICE_ID_JOYPAD_X, RETRO_DEVICE_ID_JOYPAD_Y };
 const unsigned mask=0x0303u;
 unsigned raw, saved, i;
 assert(banana_duo_face_mask()==mask);
 assert(banana_duo_layout("nintendo")==BANANA_DUO_NINTENDO);
 assert(banana_duo_layout("xbox")==BANANA_DUO_XBOX);
 assert(banana_duo_layout("individual")==BANANA_DUO_INDIVIDUAL);
 assert(banana_duo_layout("other")==BANANA_DUO_INDIVIDUAL);
 assert(banana_duo_layout(0)==BANANA_DUO_INDIVIDUAL);
 for(i=0;i<4;i++) assert(banana_duo_face_button(output_ids[i])==(int)i);
 assert(banana_duo_face_button(RETRO_DEVICE_ID_JOYPAD_START)==-1);
 for (raw=0; raw<16; raw++)
   for (saved=0; saved<65536; saved++)
   {
      unsigned nintendo=saved&~mask, xbox=saved&~mask;
      for(i=0;i<4;i++)
      {
         if (raw&(1u<<i)) nintendo|=1u<<output_ids[i];
         if (raw&(1u<<(i^1u))) xbox|=1u<<output_ids[i];
      }
      assert(banana_duo_replace_faces(saved,raw,BANANA_DUO_NINTENDO)==nintendo);
      assert(banana_duo_replace_faces(saved,raw,BANANA_DUO_XBOX)==xbox);
      assert(banana_duo_replace_faces(saved,raw,BANANA_DUO_INDIVIDUAL)==saved);
   }
 return 0;
}
''')
   sp.run(["cc","-std=c99","-O2","-Wall","-Werror","-I",str(args.libretro_include),
           str(t/"probe.c"),"-o",str(t/"probe")],check=True)
   sp.run([str(t/"probe")],check=True,timeout=8)

if __name__=="__main__":unittest.main(argv=[__file__])
