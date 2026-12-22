"""Create scratch-only loose and legacy ZIP acceptance assets."""
import hashlib,pathlib,shutil,subprocess,sys,tarfile,zipfile
from PIL import Image
home, archive, qemu, root, helper=map(pathlib.Path,sys.argv[1:]); testgame='4bbedb73492c80b79d8290e0b06ea86875b0bdc8'; target_lib=f'{root}/usr/lib:{root}/lib'
assert hashlib.file_digest(archive.open('rb'),'sha256').hexdigest()=='871a60d2370f529e3df8ea47b7c5bba45fb5b13b3216a27a9505a00f5741478c'
base=home/'official'; base.mkdir(); prefix='TestGame-'+testgame+'/TestGame-2003/'
with tarfile.open(archive) as f:
 for m in f:
  if m.name.startswith(prefix) and m.isfile():
   p=base/m.name[len(prefix):]; assert p.resolve().is_relative_to(base.resolve()); p.parent.mkdir(parents=True,exist_ok=True); p.write_bytes(f.extractfile(m).read())
assert (base/'RPG_RT.ldb').is_file() and (base/'Map0001.lmu').is_file()
class RawName(zipfile.ZipInfo):
 def _encodeFilenameFlags(self): return self.filename.encode('cp949'),self.flag_bits & ~0x800

def tozip(d,f,missing=False):
 with zipfile.ZipFile(f,'w',compression=zipfile.ZIP_DEFLATED) as z:
  for p in sorted(d.rglob('*')):
   if not p.is_file(): continue
   name=p.relative_to(d).as_posix()
   if missing and name=='Picture/나만그림.png': name='Picture/없는이름.png'
   z.writestr(RawName(name),p.read_bytes(),compress_type=zipfile.ZIP_DEFLATED)

for v in ('save','picture'):
 for g,actor,asset,rgb in [('A','한글가','검증그림',(241,21,153)),('B','한글나','나만그림',(31,230,101))]:
  d=home/(v+'-'+g); shutil.copytree(base,d)
  for n in ('EasyRPG.ini','Harmony.dll','harmony.dll','autorun.script'): (d/n).unlink(missing_ok=True)
  m=d/'Map0001.lmu'; subprocess.run([str(qemu),'-cpu','cortex-a72','-L',str(root),'-E',f'LD_LIBRARY_PATH={target_lib}',str(helper),str(base/'Map0001.lmu'),str(m),actor,asset,v],check=True)
  assert actor.encode('cp949') in m.read_bytes()
  if v=='picture':
   p=d/'Picture';p.mkdir(exist_ok=True);im=Image.new('P',(96,96),1);im.putpalette([0,0,0,*rgb]+[0]*762);im.save(p/(asset+'.png'),bits=8)
  if g=='B':
   z=home/(v+'-B.zip');tozip(d,z)
   if v=='picture':
    assert '나만그림.png'.encode('cp949') in z.read_bytes()
    tozip(d,home/'picture-negative.zip',missing=True)
