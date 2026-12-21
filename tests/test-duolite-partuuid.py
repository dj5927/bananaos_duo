#!/usr/bin/env python3
"""Exercise actual Duo slot selection and BLS generation on a regular disk image."""
import os, pathlib, subprocess, tempfile, unittest
ROOT=pathlib.Path(__file__).resolve().parents[1]
HELPER=ROOT/'build/source/system/rootfs/usr/libexec/banana/update-duolite-boot'
A='aebc8403-18a1-4105-818f-8967fb3da681'
B='aebc8403-18a1-4105-818f-8967fb3da682'
DTB='sm6125-retroid-pocket-duo-lite.dtb'

class Duo(unittest.TestCase):
 def setUp(self):
  self.t=tempfile.TemporaryDirectory()
  self.d=pathlib.Path(self.t.name)
  (self.d/'loader/entries').mkdir(parents=True)
  self.disk=self.d/'disk.img'
  with self.disk.open('wb') as f:f.truncate(128*1024*1024)
  # Deliberately rename both GPT labels. PARTUUID startup/update must not depend on names.
  tables=f'label: gpt\nstart=2048,size=4096,type=U,name=boot\nstart=8192,size=65536,type=L,uuid={A},name=renamed-a\nstart=73728,size=65536,type=L,uuid={B},name=renamed-b\n'
  subprocess.run(['sfdisk',str(self.disk)],input=tables,text=True,check=True,capture_output=True)
  self.entry=self.d/'loader/entries/banana.conf'
  self.helper=self.d/'helper';self.helper.write_text(HELPER.read_text().replace('/boot',str(self.d)))
  for s in 'ab':
   p=self.d/s;p.mkdir()
   for x in ('Image',DTB): (p/x).write_text(x)
  self.reset(f'root=PARTUUID={A.upper()}')
 def tearDown(self): self.t.cleanup()
 def reset(self,r):
  self.entry.write_text(f'title Duo\nlinux /a/Image\ndevicetree /a/{DTB}\noptions quiet {r} rootfstype=squashfs ro\n')
 def execute(self,cmd,ok=True):
  script='. "$1"; DISK=$2; fail(){ echo "$*" >&2; exit 1; }; boot_rw(){ :; }; boot_ro(){ :; }; '+cmd
  out=subprocess.run(['sh','-ec',script,'fixture',str(self.helper),str(self.disk)],text=True,capture_output=True)
  self.assertEqual(out.returncode==0,ok,out.stdout+out.stderr)
  return out.stdout.strip()
 def test_uuid_selects_slots_despite_labels(self):
  self.assertEqual(self.execute('default_slot'),'a')
  self.execute('set_default b'); self.assertIn(f'root=PARTUUID={B}',self.entry.read_text())
  self.assertEqual(self.execute('default_slot'),'b')
  self.execute('set_default a'); self.assertEqual(self.execute('default_slot'),'a')
 def test_legacy_images_remain_legacy(self):
  self.reset('root=PARTLABEL=banana-root-a')
  self.execute('set_default b')
  self.assertIn('root=PARTLABEL=banana-root-b',self.entry.read_text())
 def test_unknown_and_duplicate_root_fail(self):
  for s in ('root=PARTUUID=00000000-0000-0000-0000-000000000000',f'root=PARTUUID={A} root=PARTUUID={B}'):
   self.reset(s);before=self.entry.read_bytes()
   self.execute('set_default b',ok=False)
   self.assertEqual(before,self.entry.read_bytes())
 def test_incomplete_slot_preserves_default(self):
  (self.d/'b/Image').unlink();before=self.entry.read_bytes()
  self.execute('set_default b',ok=False)
  self.assertEqual(before,self.entry.read_bytes())
 def test_old_kernel_and_dtb_unchanged(self):
  before={(s,n):(self.d/s/n).read_bytes() for n in ['Image',DTB] for s in 'ab'}
  self.execute('set_default b')
  self.assertEqual(before,{(s,n):(self.d/s/n).read_bytes() for n in ['Image',DTB] for s in 'ab'})
if __name__=='__main__': unittest.main(verbosity=2)
