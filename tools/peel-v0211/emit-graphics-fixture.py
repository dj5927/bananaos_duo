#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Use the patched real Duo layout callbacks in a no-device Mesa fixture."""
import argparse
from pathlib import Path
import re

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("prepared_frontend",type=Path)
    p.add_argument("fixture_output",type=Path)
    a=p.parse_args()
    home=Path(__file__).resolve().parent
    src=a.prepared_frontend.read_text()
    functions=[]
    for name in ("screen_rect","compose_duo","duo_plane"):
        fn=re.findall(rf"(?ms)^static void {name}\([^;\n]*\) \{{\n.*?^\}}",src)
        if len(fn)!=1:
            p.error(f"ambiguous frontend display callback {name}")
        functions.extend(fn)
    template=(home/"graphics-fixture-template.c").read_text()
    s=template.replace("/* FRONTEND_EXACT_CALLBACKS */","\n".join(functions))
    s=s.replace("    /* FRONTEND_TEST_CALL */\n",(home/"graphics-fixture-call.inc").read_text())
    a.fixture_output.write_text(s)

if __name__=="__main__":
    main()
