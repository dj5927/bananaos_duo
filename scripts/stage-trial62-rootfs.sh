#!/bin/bash
# Build the exact alpha.62 file overlay from the stock alpha.61 SquashFS.
set -euo pipefail
test "$#" -eq 2
stock=$(realpath "$1")
o=$(realpath -m "$2")
cd "$(dirname "$0")/.."
mkdir -p "$o/payload"
python3 - "$stock" "$o" <<'PY'
from pathlib import Path
import hashlib,json,re,stat,subprocess,sys
stock,o=map(Path,sys.argv[1:])
p=o/'payload'
mapping={
 'etc/init.d/rcS':'overlay/buildroot/board/duolite/rootfs/etc/init.d/rcS',
 'usr/libexec/banana/update-duolite-boot':'overlay/system/rootfs/usr/libexec/banana/update-duolite-boot',
 'usr/libexec/banana/ssh':'overlay/system/rootfs/usr/libexec/banana/ssh',
 'usr/libexec/banana/duolite-log-watch':'overlay/buildroot/board/duolite/rootfs/usr/libexec/banana/duolite-log-watch',
 'usr/libexec/banana/duolite-support-summary':'overlay/buildroot/board/duolite/rootfs/usr/libexec/banana/duolite-support-summary',
}
def source(name):
 return subprocess.check_output(['unsquashfs','-cat',str(stock),name])
def assign(name,data, manifest, fresh=False):
 file=p/name;file.parent.mkdir(parents=True,exist_ok=True);file.write_bytes(data)
 manifest[name]={'file':name}
 if fresh: manifest[name].update(uid=0,gid=0,mode='0755')
manifest={}
for dest,src in mapping.items():
 path=Path(src)
 if not path.is_file(): 
  found=list(Path('overlay').rglob(Path(src).name)); assert len(found)==1,(src,found)
  path=found[0]
 check=subprocess.run(['unsquashfs','-cat',str(stock),dest],capture_output=True)
 assign(dest,path.read_bytes(),manifest,check.returncode!=0)
cfg=source('etc/banana/settings.conf')
cfg,n=re.subn(rb'(?m)^\s*ssh\s*=[^\n]*$',b'ssh = off',cfg)
assert n<=1
if not n: cfg=cfg.rstrip(b'\n')+b'\nssh = off\n'
assign('etc/banana/settings.conf',cfg,manifest)
shadow=source('etc/shadow')
shadow,n=re.subn(rb'(?m)^root:[^:]*:',b'root:*:',shadow)
assert n==1
assign('etc/shadow',shadow,manifest)
update=source('usr/libexec/banana/update')
key=b'https://api.github.com/repos/rzrbld/bananaos_duo/releases'
assert update.count(key)==1
assign('usr/libexec/banana/update',update.replace(key,b'https://api.github.com/repos/dj5927/bananaos_duo/releases'),manifest)
assert source('etc/banana/release').strip()==b'0.1.0-alpha.61'
assign('etc/banana/release',b'0.1.0-alpha.62\n',manifest)
assign('etc/banana/build',b'Duo Lite alpha62 (Windows SD trial)\n',manifest)
(o/'rootfs-overlay.json').write_text(json.dumps(manifest,indent=2)+'\n')
print('Prepared stock root overlay:',', '.join(manifest))
PY
