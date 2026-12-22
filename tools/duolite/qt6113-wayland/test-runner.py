import os, socket, subprocess, tempfile
from pathlib import Path
script=Path(__file__).resolve().with_name("run-private-headless.sh")
with tempfile.TemporaryDirectory() as tmp:
    p=Path(tmp)
    compositor=p/"mock-weston"
    client=p/"mock-client"
    compositor.write_text("""#!/usr/bin/python3
import os, socket, sys, time
assert sys.argv[1:]==['--backend=headless','--renderer=pixman','--shell=kiosk-shell.so','--no-config','--socket=wayland-duo-smoke']
assert 'DISPLAY' not in os.environ and 'WAYLAND_DISPLAY' not in os.environ
try:
    s=socket.socket(socket.AF_UNIX)
except PermissionError:
    print(os.environ['XDG_RUNTIME_DIR'],flush=True); sys.exit(7)
s.bind(os.environ['XDG_RUNTIME_DIR']+'/wayland-duo-smoke')
s.listen()
time.sleep(30)
""")
    client.write_text("""#!/usr/bin/python3
import os,socket
assert os.environ['QT_QPA_PLATFORM']=='wayland' and 'DISPLAY' not in os.environ
assert 'BANANA_DRM_LEASE_FD' not in os.environ
path=os.environ['XDG_RUNTIME_DIR']
assert os.stat(path).st_mode & 0o777 == 0o700
s=socket.socket(socket.AF_UNIX)
s.connect(path+'/'+os.environ['WAYLAND_DISPLAY'])
print(path)
""")
    for f in (client,compositor): f.chmod(0o755)
    def run(**env):
        return subprocess.run(['/bin/sh',str(script),str(compositor),str(client)],
             env={"PATH":"/usr/bin:/bin",**env},capture_output=True,text=True,timeout=14)
    assert run().returncode==78
    assert run(DUO_WAYLAND_QA="1",BANANA_DRM_LEASE_FD="").returncode==78
    assert run(DUO_WAYLAND_QA="1",WAYLAND_SOCKET="5").returncode==78
    result=run(DUO_WAYLAND_QA="1",DISPLAY=":99",WAYLAND_DISPLAY="unrelated")
    try:
        with socket.socket(socket.AF_UNIX): pass
    except PermissionError:
        assert result.returncode == 78, result
        msg = "PASS 4 guard, invocation and cleanup cases; positive bind blocked by environment"
    else:
        assert result.returncode == 0, result
        msg = "PASS 4 private Wayland runner/mock socket cases"
    assert result.stdout.strip() and not Path(result.stdout.strip()).exists(),result
    print(msg + "; no Qt, Weston or DRM executed")
