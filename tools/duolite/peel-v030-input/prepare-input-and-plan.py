#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Stage exact v0.3.0 input code and emit a non-executable OpenGL build plan."""
import hashlib,json,re,subprocess,sys,tarfile
from pathlib import Path
PIN="303c66e3338fe23d584dd3a5107d1940c7a215b4247d03b459fa83937156268d"
PARTS={
  "standalone/front/peel.c":"c99d1e9a3fa009c1337954d36767fe41b463705e4210c372efae86878b9207d0",
  "standalone/play-card/button-map.h":"a41db60ec082dc7c170825d083db462416211f0423f16d05fe47588d29fdfab9",
  "core/externals/libretro-common/libretro-common/include/libretro.h":"f53a52406daaa6536fa7490177ca0c4f798485073fc6823c8a7f8bfd9b76988f",
  "r22/rt11-build-command.json":None,
  "standalone/include/peel_api.h":None,
}
prefix=Path(__file__).resolve().parent
asset=Path(sys.argv[1])
out=Path(sys.argv[2]).resolve()
with asset.open("rb") as f:
    if hashlib.file_digest(f,"sha256").hexdigest()!=PIN:
        raise SystemExit("wrong official 0.3.0 corresponding source")
    f.seek(0)
    if out.exists(): raise SystemExit("need fresh scratch output")
    out.mkdir()
    found=set()
    with tarfile.open(fileobj=f,mode="r|gz") as stream:
        for m in stream:
            name=m.name.removeprefix("./")
            if name not in PARTS: continue
            if name in found or not m.isfile() or m.size>1024*1024:
                raise SystemExit("invalid selected archive member")
            raw=stream.extractfile(m).read()
            if PARTS[name] and hashlib.sha256(raw).hexdigest()!=PARTS[name]:
                raise SystemExit("unexpected pinned member digest: "+name)
            dst=out/name
            dst.parent.mkdir(parents=True,exist_ok=True)
            dst.write_bytes(raw)
            found.add(name)
    if found!=PARTS.keys(): raise SystemExit("missing pinned members")
p=str(prefix/"0001-peel-v030-duolite-lower-touch.patch")
subprocess.run(["git","apply","--check",p],cwd=out,check=True)
subprocess.run(["git","apply",p],cwd=out,check=True)
s=(out/"standalone/front/peel.c").read_text()
fn=[]
for name,t in {"duo_game_touch":"int","touch_frame":"int","input_state":"int16_t"}.items():
    z=re.findall(rf"(?ms)^static {t} {name}\([^;\n]*\) \{{\n.*?^\}}",s)
    if len(z)!=1: raise SystemExit("missing exact rebased callback")
    fn+=z
(out/"exact-frontend-input.h").write_text("\n\n".join(fn)+"\n")
cfg=json.loads((out/"r22/rt11-build-command.json").read_text())
opts=cfg["cache"]
expected={"ENABLE_LIBRETRO":"ON","ENABLE_OPENGL":"ON","LIBRETRO_GLES":"ON",
          "ENABLE_VULKAN":"OFF","ENABLE_QT":"OFF","ENABLE_SDL2":"OFF",
          "ENABLE_LTO":"OFF","ENABLE_BUILTIN_KEYBLOB":"OFF"}
if cfg["generator"]!="Ninja" or any(opts.get(k)!=v for k,v in expected.items()):
    raise SystemExit("unreviewed upstream renderer or build policy")
plan={"executed":False,"version":"0.3.0","frontend":"standalone/front","core":"azahar_libretro.so",
      "renderer":"stock Duo Freedreno EGL/GLES","generator":"Ninja","cmake_expected_flags":expected,
      "target_cpu_flags":"-march=armv8-a -mtune=cortex-a73",
      "host_target_sdk":"pinned Duo Buildroot (not archived A55 PGO or sysroot)",
      "corresponding_source":PIN,"peel_front_core_api_sha256":hashlib.sha256((out/"standalone/include/peel_api.h").read_bytes()).hexdigest(),
      "build_priorities":["match GPL source and component notices","apply common/OpenGL series on exact arch source",
                          "verify matching public Peel API header against built core","ARM64 GLES test only until frame/lease qualification"]}
(out/"build-plan.json").write_text(json.dumps(plan,indent=2)+"\n")
print("PEEL030_SOURCE_AND_PLAN_OK no_core_build=1")
