#!/usr/bin/env python3
"""Wrap a throwaway raw test image as an exact-size fixed VHD for Windows mount tests."""
import argparse, shutil, stat, struct, time, uuid
from pathlib import Path
p=argparse.ArgumentParser(description=__doc__)
p.add_argument('raw',type=Path); p.add_argument('vhd',type=Path)
a=p.parse_args()
assert stat.S_ISREG(a.raw.stat().st_mode) and not a.raw.is_symlink()
assert a.vhd.suffix=='.vhd' and not a.vhd.exists() and not a.vhd.is_symlink()
size=a.raw.stat().st_size
assert size%512==0
sectors=size//512
spt=17; cylinders_times_heads=sectors//spt
heads=max(4,(cylinders_times_heads+1023)//1024)
if cylinders_times_heads>=heads*1024 or heads>16:
 spt=31; heads=16; cylinders_times_heads=sectors//spt
if cylinders_times_heads>=heads*1024:
 spt=63; heads=16; cylinders_times_heads=sectors//spt
cylinders=min(65535,cylinders_times_heads//heads)
f=bytearray(512)
struct.pack_into('>8sIIQI4sI4sQQHBBII16sB',f,0,b'conectix',2,0x10000,2**64-1,
 int(time.time())-946684800,b'BAN ',0x10000,b'Wi2k',size,size,cylinders,heads,spt,2,0,uuid.uuid4().bytes,0)
struct.pack_into('>I',f,64,~sum(f)&0xffffffff)
with a.raw.open('rb') as src,a.vhd.open('xb') as out:
 shutil.copyfileobj(src,out,8<<20);out.write(f)
assert a.vhd.stat().st_size==size+512
print(f'Wrote test-only VHD of {size} bytes')
