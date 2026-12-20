#!/usr/bin/env python3
"""Create a fresh Duo Lite SD image file from verified alpha.61 data; never a disk."""
import argparse, binascii, hashlib, os, re, shutil, stat, struct, subprocess, tempfile, uuid
from pathlib import Path
from duo_boot_fat import assert_duo_boot_fat

LBA=512
BASIC=uuid.UUID("ebd0a0a2-b9e5-4433-87c0-68b6b72699c7")
ROOT=uuid.UUID("0fc63daf-8483-4772-8e79-3d69d8477de4")
NO_LETTER=1<<63
BLS="::/loader/entries/banana.conf"

def file_regular(f):
    if not stat.S_ISREG(f.stat().st_mode):
        raise ValueError(f"not a regular file: {f}")
    return f

def crc(data): return binascii.crc32(data) & 0xffffffff

def read(f, off, n):
    f.seek(off); data=f.read(n)
    if len(data)!=n: raise ValueError("truncated image")
    return data

def write(f, off, data):
    f.seek(off)
    if f.write(data)!=len(data): raise OSError("short write")

def parse(f):
    size=os.fstat(f.fileno()).st_size
    assert size%LBA==0 and read(f,510,2)==b'\x55\xaa'
    end=size//LBA-1
    tables=[]
    for pos,peer in [(1,end),(end,1)]:
        h=bytearray(read(f,pos*LBA,LBA))
        assert h[:8]==b'EFI PART'
        hsize,hcrc=struct.unpack_from('<II',h,12)
        assert 92<=hsize<=LBA
        hc=h[:hsize]; struct.pack_into('<I',hc,16,0)
        assert crc(hc)==hcrc
        current,backup,first,last=struct.unpack_from('<QQQQ',h,24)
        assert (current,backup)==(pos,peer) and 2<=first<=last<end
        tlba,n,es,ec=struct.unpack_from('<QIII',h,72)
        assert 3<=n<=4096 and 128<=es<=1024 and es%8==0
        tbl_end=tlba+(n*es+LBA-1)//LBA-1
        assert (1<tlba<=tbl_end<first) if pos==1 else (last<tlba<=tbl_end<end)
        entries=bytearray(read(f,tlba*LBA,n*es))
        assert crc(entries)==ec
        tables.append((h,hsize,pos,tlba,entries,es,first,last))
    hp, hb=tables
    assert hp[4]==hb[4] and hp[5:]==hb[5:] and hp[0][56:72]==hb[0][56:72]
    entries,es,first,last=hp[4:]
    parts=[]
    for index in range(0,len(entries),es):
        e=entries[index:index+es]
        if not any(e[:16]): continue
        start,stop,flags=struct.unpack_from('<QQQ',e,32)
        assert first<=start<=stop<=last
        name=e[56:128].decode('utf-16le').split('\0',1)[0]
        parts.append((name,uuid.UUID(bytes_le=bytes(e[:16])),uuid.UUID(bytes_le=bytes(e[16:32])),
                      start*LBA,(stop+1)*LBA,flags,index))
    assert [(p[0],p[1]) for p in parts]==[('boot',BASIC),('banana-root-a',ROOT),('banana-root-b',ROOT)],parts
    assert len({p[2] for p in parts})==3 and all(p[2].int for p in parts)
    assert all(a[4]<=b[3] for a,b in zip(parts,parts[1:]))
    return tables,parts

def transfer(src, dst, n):
    while n:
        data=src.read(min(n,1024*1024))
        if not data: raise ValueError("truncated partition")
        dst.write(data); n-=len(data)

def digest(f, start, stop):
    f.seek(start); sha=hashlib.sha256()
    while start<stop:
        b=f.read(min(stop-start,1024*1024))
        if not b: raise ValueError("truncated image")
        sha.update(b); start+=len(b)
    return sha.hexdigest()

def fatfiles(volume):
    result={}
    for path in ('Image','dtbs/qcom/sm6125-retroid-pocket-duo-lite.dtb'):
        result[path]=hashlib.sha256(subprocess.check_output(['mtype','-i',str(volume),'::/'+path])).hexdigest()
    return result

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for arg in ('base','rootfs','output'): ap.add_argument(arg,type=Path)
    ap.add_argument('--base-sha256',required=True)
    a=ap.parse_args()
    for obj in (a.base,a.rootfs):
        file_regular(obj)
    assert not a.output.exists() and not a.output.is_symlink()
    assert a.output.suffix=='.img'
    with a.base.open('rb') as f:
        assert hashlib.file_digest(f,'sha256').hexdigest()==a.base_sha256.lower()
        tables, parts=parse(f)
        _,_,_,boot0,boot1,_,boot_ent=parts[0]
        _,_,a_id,root0,root1,_,_=parts[1]
        _,_,_,b0,b1,_,_=parts[2]
        b_sha=digest(f,b0,b1)
        gap_sha=digest(f, max(t[3] for t in tables if t[2]==1)*LBA+len(tables[0][4]),boot0)
        old=read(f,root0,96)
        assert old[:4]==b'hsqs'
        old_used=struct.unpack_from('<Q',old,40)[0]
        assert 96<old_used<=root1-root0
        with tempfile.TemporaryDirectory(prefix='duolite-img-') as td:
            td=Path(td); fat=td/'boot.vfat'
            with fat.open('xb') as out:
                f.seek(boot0); transfer(f,out,boot1-boot0)
            original_assets=fatfiles(fat)
            entry=subprocess.check_output(['mtype','-i',str(fat),BLS])
            assert entry.count(b'root=PARTLABEL=banana-root-a')==1
            updated=entry.replace(b'root=PARTLABEL=banana-root-a',f'root=PARTUUID={a_id}'.encode())
            # External boot requires Image, BLS and the board DTB. An
            # Android-internal bootloader installer is deliberately not shipped.
            files=td/'files'; files.mkdir()
            for item in ('Image','dtbs','loader'):
                subprocess.run(['mcopy','-s','-i',str(fat),'::/'+item,str(files)],check=True)
            (files/'loader/entries/banana.conf').write_bytes(updated)
            with fat.open('rb') as fs:
                bpb=fs.read(LBA)
            assert struct.unpack_from('<H',bpb,11)[0]==LBA
            sectors_per_cluster=bpb[13]
            assert sectors_per_cluster and not sectors_per_cluster & (sectors_per_cluster-1)
            fat=td/'sd-only-boot.vfat'
            with fat.open('xb') as fs: fs.truncate(boot1-boot0)
            subprocess.run(['mkfs.fat','-a','-F','16','-s',str(sectors_per_cluster),
                            '-R','8','-n','BANANA-BOOT',str(fat)],check=True)
            assert_duo_boot_fat(fat, offset=0)
            subprocess.run(['mcopy','-s','-i',str(fat),*[str(files/n) for n in ('Image','dtbs','loader')],'::/'],check=True)
            assert subprocess.check_output(['mtype','-i',str(fat),BLS])==updated
            assert fatfiles(fat)==original_assets, 'unexpected kernel or DTB change'
            assert subprocess.run(['mdir','-i',str(fat),'::/openabl'],capture_output=True).returncode!=0
            partial=a.output.with_suffix('.partial.img')
            assert not partial.exists() and not partial.is_symlink()
            subprocess.run(['cp','--no-clobber','--reflink=auto','--sparse=always',str(a.base),str(partial)],check=True)
            file_regular(partial)
            with partial.open('r+b') as img, a.rootfs.open('rb') as root:
                h=read(root,0,96); root.seek(0)
                assert h[:4]==b'hsqs'
                n=a.rootfs.stat().st_size
                used=struct.unpack_from('<Q',h,40)[0]
                assert 96<used<=n<=root1-root0
                img.seek(boot0)
                with fat.open('rb') as source: transfer(source,img,boot1-boot0)
                img.seek(root0); transfer(root,img,n)
                last=min(root1-root0,(old_used+4095)//4096*4096)
                while n<last:
                    chunk=min(last-n,1024*1024); img.write(bytes(chunk)); n+=chunk
                for hdr,hsize,pos,tlba,ent,es,first,last in tables:
                    flags,=struct.unpack_from('<Q',ent,boot_ent+48)
                    struct.pack_into('<Q',ent,boot_ent+48,flags|NO_LETTER)
                    struct.pack_into('<I',hdr,88,crc(ent))
                    struct.pack_into('<I',hdr,16,0)
                    struct.pack_into('<I',hdr,16,crc(hdr[:hsize]))
                    write(img,tlba*LBA,ent); write(img,pos*LBA,hdr)
                img.flush(); os.fsync(img.fileno())
                after,newparts=parse(img)
                assert [p[:5] for p in newparts]==[p[:5] for p in parts]
                assert newparts[0][5]==parts[0][5]|NO_LETTER and newparts[1:]==parts[1:]
                assert digest(img,b0,b1)==b_sha
                assert digest(img,tables[0][3]*LBA+len(tables[0][4]),boot0)==gap_sha
                root.seek(0)
                assert digest(img,root0,root0+a.rootfs.stat().st_size)==hashlib.file_digest(root,'sha256').hexdigest()
                with fat.open('rb') as source:
                    assert digest(img,boot0,boot1)==hashlib.file_digest(source,'sha256').hexdigest()
            subprocess.run(['sfdisk','--verify',str(partial)],check=True)
            partial.rename(a.output)
    print('PASS Duo Lite PARTUUID, GPT both copies, Windows no-auto-letter, unchanged boot assets and slot B')

if __name__=='__main__': main()
