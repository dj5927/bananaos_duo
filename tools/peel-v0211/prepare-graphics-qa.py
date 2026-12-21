#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Apply .11 Duo patches to archived frontend-only sources in a disposable tree."""
import argparse
import json
from pathlib import Path
import re
import shutil
import subprocess
import tarfile

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("archive",type=Path)
    p.add_argument("scratch_parent",type=Path)
    a=p.parse_args()
    home=Path(__file__).resolve().parent
    # The prerequisite independently verifies the whole archive digest.
    stage=Path(subprocess.check_output([home/"prepare-input-qa.py",a.archive,a.scratch_parent],text=True).strip())
    repo=home.parent.parent
    duo=repo/"overlay/buildroot/package/peel-duo-display-test/files"
    exact={
        "front/font.h","standalone/play-card/card.cpp","standalone/play-card/rooms.cpp",
        "standalone/play-card/keyboard.cpp","standalone/settings.h","standalone/graphics.h",
        "standalone/sound.h","standalone/button-editor.h","standalone/button-view.h",
        "zest/light/framegen.c","zest/framegen.h",
        "core/externals/xxHash/xxhash.h","core/externals/xxHash/xxh3.h",
        "core/externals/json/json.hpp","core/src/core/frontend/applets/swkbd.h",
        "core/src/common/common_types.h","core/src/common/bit_field.h","core/src/common/assert.h",
        "core/src/common/common_funcs.h","core/src/common/fs/path_util.h","core/src/common/fs/file.h",
        "core/src/common/string_util.h",
    }
    allow=re.compile(r"(standalone/(play-card|state)/[^/]+\.h|zest/light/[^/]+\.comp|"
                     r"core/externals/fmt/include/fmt/[^/]+\.h|core/src/common/logging/[^/]+\.h)")
    metrics_name="standalone/r25.2/cia/peel_api.h"
    with tarfile.open(a.archive,"r|gz") as t:
        for m in t:
            n=m.name.removeprefix("./")
            if n not in exact and not allow.fullmatch(n) and n!=metrics_name:
                continue
            if not m.isfile() or m.size>1500000:
                p.error("unexpected frontend-only archive member")
            data=t.extractfile(m).read()
            if n==metrics_name:
                # panel-sampler needs just this exact public, inert struct
                # definition and version. No title/installer interfaces.
                data=data.decode()
                version=re.search(r"(?m)^#define PEEL_METRICS_VERSION[^\n]+",data)
                fields=re.search(r"(?ms)^struct peel_metrics \{\n.*?^\};",data)
                if not version or not fields:
                    p.error("missing panel metrics ABI declaration")
                data=("#pragma once\n#include <stdint.h>\n"+version.group(0)+"\n"+fields.group(0)+"\n").encode()
            target=stage/n
            target.parent.mkdir(parents=True,exist_ok=True)
            target.write_bytes(data)
    front=stage/"front"
    shutil.copyfile(stage/"standalone/play-card/panel-setup.h",front/"panel-setup.h")
    for n in ("duo_touch.h","duo-route.h","duo-peel-compose.h"):
        shutil.copyfile(duo/n,front/n)
    patch=subprocess.check_output(["patch","--batch","--fuzz=0","-d",front,"-p1"],
                                  input=(home/"duolite-graphics-bridge.patch").read_bytes())
    (stage/"graphics-patch.log").write_bytes(patch)
    (stage/"state").symlink_to(stage/"standalone/state",target_is_directory=True)
    zest=front/"zest"
    zest.mkdir()
    for f in (stage/"zest/light").glob("*.comp"):
        (zest/(f.stem+".inc")).write_text(json.dumps(f.read_text()))

    # Only the QA copy is linkable into an executable. The separate gate
    # is opaque to the compiler, even though at runtime it always denies
    # normal entry, keeping dependencies and graphics code in the link.
    src=(front/"peel.c").read_text()
    anchor="int main(int argc, char **argv) {"
    if src.count(anchor)!=1:
        p.error("ambiguous official frontend main")
    guard=("extern int peel_duolite_link_gate(int argc, char **argv);\n"+anchor+
           "\n    int gated=peel_duolite_link_gate(argc,argv);\n    if (gated>=0) return gated;\n")
    (front/"peel-link-qa.c").write_text(src.replace(anchor,guard))
    print(stage)

if __name__=="__main__":
    main()
