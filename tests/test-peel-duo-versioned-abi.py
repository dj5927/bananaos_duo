#!/usr/bin/env python3
"""Offline evidence: equal SONAME and exported symbol do not imply ABI compatibility."""
import importlib.util
import subprocess
import sys
import tempfile
from pathlib import Path

spec = importlib.util.spec_from_file_location("audit", Path(__file__).with_name("audit-peel-duo-runtime.py"))
audit = importlib.util.module_from_spec(spec)
sys.dont_write_bytecode = True
spec.loader.exec_module(audit)

with tempfile.TemporaryDirectory(prefix="peel-duo-abi-") as tmp:
    d = Path(tmp)
    (d / "provider.c").write_text("int synthetic_input(void) { return 42; }\n")
    (d / "consumer.c").write_text("extern int synthetic_input(void); int run(void) { return synthetic_input(); }\n")

    def cc(*args):
        subprocess.run(["cc", *args], cwd=d, check=True)

    def metadata(name, flag):
        return subprocess.check_output(["readelf", "-W", flag, d / name], text=True)

    for version in ("INPUT_1.0", "INPUT_2.0"):
        (d / "exports.map").write_text(f"{version} {{ global: synthetic_input; local: *; }};\n")
        cc("-shared", "-fPIC", "-nostdlib", "provider.c", "-Wl,-soname,libinput-test.so.1",
           "-Wl,--version-script=exports.map", "-o", f"{version}.so")
    cc("-shared", "-fPIC", "-nostdlib", "consumer.c", "./INPUT_2.0.so", "-o", "consumer.so")
    needs, _ = audit.version_tables(metadata("consumer.so", "--version-info"))
    assert needs == {"libinput-test.so.1": {"INPUT_2.0"}}
    for v in (1, 2):
        lib = f"INPUT_{v}.0.so"
        assert "libinput-test.so.1" in metadata(lib, "-d")
        assert f"synthetic_input@@INPUT_{v}.0" in metadata(lib, "--dyn-syms")
    good = audit.version_tables(metadata("INPUT_2.0.so", "--version-info"))[1]
    old = audit.version_tables(metadata("INPUT_1.0.so", "--version-info"))[1]
    audit.require_versions("consumer.so", needs, {"libinput-test.so.1": good})
    try:
        audit.require_versions("consumer.so", needs, {"libinput-test.so.1": old})
    except ValueError as e:
        assert "libinput-test.so.1 lacks required ABI version(s): INPUT_2.0" in str(e), e
        print(f"PASS expected same-SONAME ABI rejection: {e}")
    else:
        raise AssertionError("same SONAME with old ABI passed")
print("PASS versioned provider match and older-provider rejection (no fixture was executed)")

