#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Host-only tests: mock RF; no compositor, graphics device or ROM parsing."""
import os
from pathlib import Path
import socket
import subprocess
import tempfile


LAUNCH = (Path(__file__).resolve().parents[3]
          / "overlay/buildroot/package/azahar-rf/run-azahar-rf-qa")


def main():
    with tempfile.TemporaryDirectory(prefix="rf-qa-test-") as tmp:
        root = Path(tmp)
        mock = root / "mock-rf"
        mock.write_text('#!/bin/sh\nprintf "%s\\n" "$QT_QPA_PLATFORM" "$HOME" '
                        '"${ROCKNIX_AZAHAR_RF_NCE-unset}" "$@"\n')
        mock.chmod(0o755)
        script = root / "launch"
        source = LAUNCH.read_text()
        assert source.count("exec /usr/bin/azahar-rf ") == 1
        script.write_text(source.replace("exec /usr/bin/azahar-rf ", f'exec "{mock}" '))
        socket_path = root / "test-wayland"
        content = root / "fixture with space.3ds"
        content.touch()
        env = {"PATH": os.defpath, "DUO_AZAHAR_RF_QA": "1", "XDG_RUNTIME_DIR": tmp,
               "DUO_RF_QA_STATE": tmp, "WAYLAND_DISPLAY": socket_path.name,
               "ROCKNIX_AZAHAR_RF_NCE": "1"}
        def run(overrides=None, *args):
            return subprocess.run(["sh", str(script), *args], capture_output=True, text=True,
                                  env={**env, **(overrides or {})}, check=False)
        assert run().returncode == 78  # no socket
        with socket.socket(socket.AF_UNIX) as test_socket:
            test_socket.bind(str(socket_path))
            assert run({"DUO_AZAHAR_RF_QA": "0"}).returncode == 78
            assert run({"BANANA_DRM_LEASE_FD": "3"}).returncode == 78
            assert run({"WAYLAND_SOCKET": "3"}).returncode == 78
            assert run({"WAYLAND_DISPLAY": "../wrong"}).returncode == 78
            assert run(None, "relative.3ds").returncode == 64
            assert run(None, "/missing.3ds").returncode == 66
            result = run(None, str(content))
            assert result.returncode == 0, result.stderr
            qpa, home, nce, arg = result.stdout.splitlines()
            assert (qpa, nce, arg) == ("wayland", "unset", str(content))
            assert Path(home).parent == root and Path(home).name.startswith("azahar-rf.")
    print("PASS: Azahar RF QA launch guards, private state and argument handling (mock)")


if __name__ == "__main__":
    main()
