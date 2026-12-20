#!/usr/bin/env python3
"""Repack one immutable Duo Lite SquashFS with an explicitly listed overlay.

Works only on regular files and extracts into a Linux-native temporary
directory. Run as root inside a dedicated WSL/filesystem build environment so
unsquashfs can restore exact target ownership; never run against a block device.
A JSON manifest maps canonical relative paths to {"file": payload-name},
or adds a new regular file with explicit "uid", "gid", and "mode" (octal).
"""
import argparse
import collections
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import stat
import struct
import subprocess
import tempfile

def tool(*args, capture=False):
    return subprocess.run(args, check=True, stdout=subprocess.PIPE if capture else None,
                          text=capture).stdout

def regular(p):
    return p.is_file() and stat.S_ISREG(p.lstat().st_mode)

def digest(p):
    with p.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()

def relname(raw):
    p = PurePosixPath(raw)
    if not p.parts or p.is_absolute() or '..' in p.parts or p.as_posix() != raw:
        raise ValueError(f'invalid relative path: {raw!r}')
    return p

def table(root):
    result, inodes = {}, collections.defaultdict(list)
    def visit(p):
        s = p.lstat()
        name = p.relative_to(root).as_posix()
        attrs = tuple((a, os.getxattr(p, a, follow_symlinks=False)) for a in
                      sorted(os.listxattr(p, follow_symlinks=False)))
        payload = (digest(p) if stat.S_ISREG(s.st_mode)
                   else os.readlink(p) if stat.S_ISLNK(s.st_mode)
                   else s.st_rdev if stat.S_ISBLK(s.st_mode) or stat.S_ISCHR(s.st_mode)
                   else None)
        result[name] = (stat.S_IFMT(s.st_mode), stat.S_IMODE(s.st_mode), s.st_uid,
                        s.st_gid, int(s.st_mtime), attrs, payload)
        if not stat.S_ISDIR(s.st_mode) and s.st_nlink > 1:
            inodes[(s.st_dev, s.st_ino)].append(name)
        if stat.S_ISDIR(s.st_mode):
            for child in sorted(p.iterdir()):
                visit(child)
    visit(root)
    links = frozenset(tuple(sorted(v)) for v in inodes.values())
    return result, links

def assert_ownership(tree):
    for node in ('bin/busybox', 'sbin/init'):
        p = tree / node
        if p.exists() and not p.is_symlink() and p.stat().st_uid != 0:
            raise ValueError(f'privileged startup file not owned by root: {node}')
    for entry in (tree/'bin/busybox',):
        if entry.exists() and not entry.is_symlink() and entry.stat().st_mode & stat.S_ISUID:
            if entry.stat().st_uid != 0:
                raise ValueError('setuid BusyBox owner was not preserved')

def squad_meta(file):
    with file.open('rb') as io:
        h = io.read(96)
    if len(h) != 96 or h[:4] != b'hsqs':
        raise ValueError('not a little-endian SquashFS superblock')
    _, timestamp, block, _, codec, _, flags = struct.unpack_from('<4I3H', h, 4)
    size = struct.unpack_from('<Q', h, 40)[0]
    codecs = {1:'gzip',2:'lzma',3:'lzo',4:'xz',5:'lz4',6:'zstd'}
    if codec not in codecs or not (96 <= size <= file.stat().st_size):
        raise ValueError('unsupported or truncated SquashFS')
    return timestamp, block, codecs[codec], size

def copy_slot(img, slotname, dst):
    if not regular(img):
        raise ValueError('image must be a non-symlinked regular file')
    t = json.loads(tool('sfdisk', '--json', str(img), capture=True))['partitiontable']
    if t['label'] != 'gpt':
        raise ValueError('image is not GPT')
    entries = [p for p in t['partitions'] if p.get('name') == slotname]
    if len(entries) != 1:
        raise ValueError(f'unique slot required; got {len(entries)} for {slotname!r}')
    p = entries[0]
    offset, length = p['start']*t['sectorsize'], p['size']*t['sectorsize']
    if offset <= 0 or offset+length > img.stat().st_size:
        raise ValueError('slot extends past image')
    with img.open('rb') as src:
        src.seek(offset)
        hdr = src.read(96)
        if hdr[:4] != b'hsqs':
            raise ValueError(f'{slotname} is not SquashFS')
        n = struct.unpack_from('<Q', hdr, 40)[0]
        if not 96 <= n <= length:
            raise ValueError('SquashFS extends beyond its root slot')
        src.seek(offset)
        with dst.open('xb') as out:
            remain = n
            while remain:
                buf = src.read(min(remain, 4*1024*1024))
                if not buf:
                    raise ValueError('unexpected image end inside root slot')
                out.write(buf)
                remain -= len(buf)
    return offset, length

def apply(root, payload_root, manifest, initial, mkfs_time):
    touched, expected = set(), dict(initial)
    for name,item in sorted(manifest.items()):
        rel = relname(name)
        if not isinstance(item, dict):
            raise ValueError(f'invalid manifest value for {name}')
        p = root.joinpath(*rel.parts)
        payload = payload_root.joinpath(*relname(item['file']).parts)
        if not payload.resolve(strict=True).is_relative_to(payload_root) or not regular(payload):
            raise ValueError(f'invalid payload source for {name}')
        for parent in p.relative_to(root).parents:
            q = root / parent
            if q.is_symlink() or not q.is_dir():
                raise ValueError(f'non-directory or symlink parent {parent}')
        touched.add(name)
        if p.exists() and not p.is_symlink():
            if set(item) != {'file'} or not regular(p) or p.lstat().st_nlink != 1:
                raise ValueError(f'cannot replace a non-regular/hardlinked file or set its metadata: {name}')
            s = p.stat()
            with p.open('wb') as out, payload.open('rb') as src:
                shutil.copyfileobj(src, out)
            # Writes may have cleared setuid/setgid; restore exact original.
            p.chmod(stat.S_IMODE(s.st_mode))
            os.utime(p, ns=(s.st_atime_ns,s.st_mtime_ns))
            expected[name] = (*initial[name][:6], digest(payload))
        else:
            if p.is_symlink() or set(item) != {'file','uid','gid','mode'}:
                raise ValueError(f'new regular file needs explicit owner/group/mode: {name}')
            uid,gid,mode = item['uid'],item['gid'],int(item['mode'],8)
            if type(uid) is not int or type(gid) is not int or not 0<=uid<65536 or not 0<=gid<65536 or not 0<=mode<=0o777:
                raise ValueError(f'invalid metadata for {name}')
            parent = p.parent.stat()
            with p.open('xb') as out, payload.open('rb') as src:
                shutil.copyfileobj(src,out)
            os.chown(p,uid,gid)
            p.chmod(mode)
            os.utime(p,(mkfs_time,mkfs_time))
            os.utime(p.parent,ns=(parent.st_atime_ns,parent.st_mtime_ns))
            expected[name] = (stat.S_IFREG, mode, uid, gid, mkfs_time, (), digest(payload))
    return expected, touched

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument('--squashfs',type=Path)
    source.add_argument('--image',type=Path)
    parser.add_argument('--slot')
    parser.add_argument('--limit',type=int)
    parser.add_argument('--proof-output',type=Path,help='write public hash/metadata verification JSON')
    parser.add_argument('--baseline-output',type=Path,help='write an exact copy of original SquashFS after successful verification')
    parser.add_argument('--manifest',type=Path,required=True)
    parser.add_argument('--payload-dir',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--jobs',type=int,default=4)
    parser.add_argument('--work-directory',type=Path,default=Path('/tmp'))
    a=parser.parse_args()
    if os.geteuid():
        parser.error('must preserve target ownership as root in the isolated producing environment')
    if a.output.exists() or a.output.is_symlink() or (a.baseline_output and
            (a.baseline_output.exists() or a.baseline_output.is_symlink() or a.baseline_output.absolute()==a.output.absolute())):
        parser.error('will not overwrite existing output or use same path twice')
    manifest = json.loads(a.manifest.read_text())
    if not isinstance(manifest,dict) or len(manifest) > 128:
        parser.error('manifest must be a JSON object of at most 128 files')
    if a.proof_output and (a.proof_output.exists() or a.proof_output.is_symlink()):
        parser.error('will not overwrite proof output')
    with tempfile.TemporaryDirectory(prefix='duolite-repack-',dir=a.work_directory) as tmp:
        work=Path(tmp)
        payload = a.payload_dir.resolve(strict=True)
        limit=a.limit
        original=a.squashfs
        if a.image:
            if not a.slot:
                parser.error('--image requires --slot')
            original=work/'base.squashfs'
            offset,size=copy_slot(a.image,a.slot,original)
            print(f'SLOT {a.slot} {offset=} {size=}',flush=True)
            limit=min(size,limit) if limit else size
        if not regular(original):
            parser.error('source SquashFS must be a non-symlinked regular file')
        timestamp,block,codec,_=squad_meta(original)
        r=work/'root'
        subprocess.run(('unsquashfs','-processors',str(a.jobs),'-no-progress','-d',str(r),str(original)),check=True)
        assert_ownership(r)
        baseline, links = table(r)
        expected,touched = apply(r,payload,manifest,baseline,timestamp)
        if table(r)!=(expected,links):
            raise ValueError('overlay changed an undeclared file, ownership, xattr, or hardlink')
        staged=work/'patched.squashfs'
        squash_opts=[]
        if codec=='lz4' and 'High Compression option specified' in tool('unsquashfs','-s',str(original),capture=True):
            squash_opts.append('-Xhc')
        subprocess.run(('mksquashfs',str(r),str(staged),'-noappend','-no-progress',
                        '-exit-on-error','-processors',str(a.jobs),'-comp',codec,'-b',str(block),
                        '-mkfs-time',str(timestamp),*squash_opts),check=True)
        if limit and staged.stat().st_size > limit:
            raise ValueError(f'repacked rootfs exceeds slot ({staged.stat().st_size} > {limit})')
        v=work/'verify'
        subprocess.run(('unsquashfs','-processors',str(a.jobs),'-no-progress','-d',str(v),str(staged)),check=True)
        assert_ownership(v)
        actual, outlinks=table(v)
        if (actual,outlinks)!=(expected,links):
            diff=sorted(k for k in actual.keys()|expected.keys() if actual.get(k)!=expected.get(k))
            for k in diff[:20]:
                print('MISMATCH',k,actual.get(k),expected.get(k),flush=True)
            raise ValueError(f'repacked metadata/content differs ({len(diff)} files; hardlinks: {outlinks==links})')
        if a.baseline_output:
            with original.open('rb') as src,a.baseline_output.open('xb') as out:
                shutil.copyfileobj(src,out,1024*1024)
            print(f'BASELINE SHA256 {digest(a.baseline_output)}',flush=True)
        with staged.open('rb') as src, a.output.open('xb') as out:
            shutil.copyfileobj(src,out,1024*1024)
        output_hash=digest(a.output)
        if a.proof_output:
            report={'source_sha256':digest(original),'sha256':output_hash,'bytes':a.output.stat().st_size,
                    'verified_tree_entries':len(actual),'verified_hardlink_groups':len(links),
                    'slot_size_limit':limit,'compression':codec,'compression_options':squash_opts,'block_size':block,
                    'changed':[{ 'path':k,'sha256':actual[k][-1],'uid':actual[k][2],'gid':actual[k][3],
                                 'mode':format(actual[k][1],'04o')} for k in sorted(touched)]}
            with a.proof_output.open('x') as fd: json.dump(report,fd,indent=2); fd.write('\n')
        print(f'PASS {len(actual)} files, {len(links)} hardlink groups, {len(touched)} declared overlays; {a.output.stat().st_size} bytes; SHA256 {output_hash}',flush=True)

if __name__=='__main__':
    main()
