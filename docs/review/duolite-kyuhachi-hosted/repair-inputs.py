"""Relocate three errors in the exact Kyuhachi 0.8.1 donor input."""
import pathlib,re,sys

def repair(root, staging):
    src=root/"kyuhachi-x-0.8.1-linux"
    def replace(path, old, new):
        original=path.read_text()
        if original.count(old) != 1:
            raise ValueError("Unexpected Kyuhachi input: "+str(path))
        path.write_text(original.replace(old,new,1))
    probe=src/"core_mirror/hardware/kh_probe.h"
    if not probe.is_file(): raise ValueError("Missing archived probe header")
    replace(root/"compat-linux/src/sound/pcm86io_K117-linux.cpp",
            '#include "/var/tmp/banana-kyuhachi-port/source/core_mirror/hardware/kh_probe.h"',
            '#include "../../../kyuhachi-x-0.8.1-linux/core_mirror/hardware/kh_probe.h"')
    template=(src/"CMakeLists.txt").read_text()
    matches=dict(re.findall(r'^#define (KH_VER_(?:MAJOR|MINOR|PATCH|BASE)|KH_VERSION)\s+([^\n]+)$', template,re.M))
    if tuple(matches.get(x) for x in ("KH_VER_MAJOR","KH_VER_MINOR","KH_VER_PATCH")) != ("0","8","1"):
        raise ValueError("Unrecognized archived Kyuhachi version template")
    for key in ("KH_VER_BASE","KH_VERSION"):
        if not matches.get(key,"").startswith(r'\"0.8.1\"'): raise ValueError("Unrecognized published version label")
    (root/"generated/kh_version.h").write_text(
        "/* Values from the pinned donor CMake template. Linux trial has no numbered MSVC build. */\n"
        "#ifndef KH_VERSION_H\n#define KH_VERSION_H\n"
        + "".join(f"#define {key} {matches[key]}\n" for key in ("KH_VER_MAJOR","KH_VER_MINOR","KH_VER_PATCH"))
        + '#define KH_VER_BUILD 0\n#define KH_BUILD "duolite"\n#define KH_VER_BASE "0.8.1"\n#define KH_VERSION "0.8.1"\n#endif\n')
    target=staging/"usr/include/fluidsynth.h"
    if not target.is_file() or not (target.parent/"fluidsynth/synth.h").is_file():
        raise ValueError("Missing target FluidSynth development headers")
    (root/"generated/kh_target_fluidsynth.h").write_text('#include "'+str(target)+'"\n')
    for name in ("kh_midi_fluid.cpp","kh_midi.cpp"):
        p=src/"src/midi"/name
        original=p.read_text()
        if '#include <fluidsynth.h>' in original:
            replace(p,'#include <fluidsynth.h>','#include "kh_target_fluidsynth.h"')
        elif name=="kh_midi_fluid.cpp":
            raise ValueError("Missing expected target FluidSynth includes")

def serialize_large_unit(root):
    """Keep gensei off the worker pool without changing its compile flags."""
    p=root/"compile.duolite.py"
    s=p.read_text()
    start="result=[]\nwith concurrent.futures.ThreadPoolExecutor"
    stop="bad=[n for n,o,ok in result if not ok]"
    if s.count(start)!=1 or s.count(stop)!=1:
        raise ValueError("Unrecognized archived Kyuhachi compiler scheduler")
    s=s.replace(start, "result=[]\nserial_key='src/gensei_host.cpp'\nsource_order={key:i for i,key in enumerate(chosen)}\nserial_input=chosen.pop(serial_key, None)\nwith concurrent.futures.ThreadPoolExecutor",1)
    serial = """if serial_input is not None:
 import shutil
 mem_line=next(line for line in Path('/proc/meminfo').read_text().splitlines() if line.startswith('MemAvailable:'))
 available_kib=int(mem_line.split()[1])
 free_bytes=shutil.disk_usage(w).free
 print(f'Serial gensei entry: available RAM {available_kib} KiB, free disk {free_bytes} bytes',flush=True)
 if available_kib < 6*1024*1024 or free_bytes < 4*1024**3:
  raise SystemExit('Resource gate blocked serial gensei before invoking compiler')
 item=obj((serial_key, serial_input))
 result.append(item)
 print(f'Serial {serial_key}: {"OK" if item[2] else "FAIL"}',flush=True)
result.sort(key=lambda row: source_order[row[0]])
"""
    s=s.replace(stop, serial+stop,1)
    compile(s,str(p),"exec")
    p.write_text(s)


if __name__=="__main__":
    repair(pathlib.Path.cwd(),pathlib.Path(sys.argv[1]))
