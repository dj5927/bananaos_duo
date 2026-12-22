#!/usr/bin/env python3
"""Once-qualified Ports entry contract, using only synthetic temp paths."""
import os
import subprocess
import tempfile
from pathlib import Path

with tempfile.TemporaryDirectory(prefix="psp-probe-wrapper-") as path:
    tmp = Path(path)
    tools = tmp / "bin"
    tools.mkdir()
    (tools / "uname").write_text("#!/bin/sh\nprintf '%s\\n' aarch64\n")
    (tools / "uname").chmod(0o755)
    etc = tmp / "etc"
    etc.mkdir()
    (etc / "board").write_text("duolite\n")
    (etc / "release").write_text("0.8.0-alpha.2\n")
    icd = tmp / "stock-icd.json"
    icd.write_text("{}\n")
    driver = tmp / "stock-libvulkan.so"
    driver.write_text("never loaded\n")
    script = tmp / "test.sh"
    body = Path(__file__).with_name("EasyPSP-Import-Smoke.sh").read_text()
    script.write_text(
        body.replace("/etc/banana", str(etc))
            .replace("/usr/share/vulkan/icd.d/freedreno_icd.cortex-a73.json", str(icd))
            .replace("/usr/lib/libvulkan_freedreno.so", str(driver))
            .replace("PATH=/usr/bin:/bin\n", f"PATH={tools}:/usr/bin:/bin\n")
    )
    hidden = tmp / ".easypsp-import"
    hidden.mkdir()
    probe = hidden / "probe"
    probe.write_text("""#!/bin/sh
set -eu
[ "$#" = 1 ]
[ "$1" = 8 ]
[ "$HOME" = /nonexistent ]
[ "$VK_DRIVER_FILES" = "$VK_ICD_FILENAMES" ]
[ "$MESA_SHADER_CACHE_DISABLE" = true ]
[ "$VK_LOADER_LAYERS_DISABLE" = '~all~' ]
[ "${EASYPSP_DUOLITE_TOP_ONLY:-}" = '' ]
[ "${BANANA_ROM:-}" = '' ]
[ "${LD_LIBRARY_PATH:-}" = '' ]
grep -q 'fixture-inherited-fd' "/proc/self/fd/$1"
printf '%s\n' TEST-PROBE-RAN
""")
    probe.chmod(0o755)
    f = tmp / "fd"
    f.write_text("fixture-inherited-fd\n")
    baseline = {"PATH":"/usr/bin:/bin", "BANANA_SYSTEM":"ports", "BANANA_PORT_GPU_DRIVER":"freedreno",
         "BANANA_DRM_LEASE_FD":"8", "EASYPSP_DUOLITE_TOP_ONLY":"1", "BANANA_ROM":"/bad/game-path",
         "VK_ICD_FILENAMES":"/bad/driver", "LD_LIBRARY_PATH":"/bad/libs"}
    def run(check, updates=None, args=()):
        env = baseline | (updates or {})
        cmd = ["/bin/sh", "-c", 'exec /bin/sh "$@" 8<"$FIXTURE"', "ports-test", str(script), *args]
        o = subprocess.run(cmd, env=env | {"FIXTURE":str(f)}, capture_output=True, text=True)
        if check == "ok":
            assert o.returncode == 0 and o.stdout.strip()=="TEST-PROBE-RAN", o
        else:
            assert o.returncode == 78 and check in o.stderr and "TEST-PROBE-RAN" not in o.stdout, o
    run("ok")
    run("no-options-or-game-launch", args=("--game-test",))
    run("start-from-Ports", {"BANANA_SYSTEM":"ssh"})
    run("stock-freedreno", {"BANANA_PORT_GPU_DRIVER":"mali"})
    run("stock-top-lease-required", {"BANANA_DRM_LEASE_FD":""})
    run("stock-top-lease-required", {"BANANA_DRM_LEASE_FD":"8;bad"})
    (etc / "release").write_text("0.8.0-alpha.1\n")
    run("requires-measured-alpha.2-base")
    (etc / "release").write_text("0.8.0-alpha.2\n")
    (etc / "board").write_text("rgds\n")
    run("wrong-board")
    (etc / "board").write_text("duolite\n")
    icd.unlink()
    run("stock-Turnip-unavailable")
print("PASS 9 Ports entry acceptance/denial cases (mocked probe only)")
