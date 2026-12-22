import importlib.machinery
import importlib.util
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

def mod(which):
    path = Path(which) / "system/rootfs/usr/libexec/banana/duolite-wifi-event-scan"
    load = importlib.machinery.SourceFileLoader(which, str(path))
    m = importlib.util.module_from_spec(importlib.util.spec_from_loader(which, load))
    load.exec_module(m)
    return m

HDR=b"bssid / frequency / signal level / flags / ssid\n"
OLD=HDR+b"02:00:00:00:00:01\t2437\t-42\t[WPA2-PSK]\tshared"
NEW=OLD+b"\n02:00:00:00:00:02\t5180\t-65\t[WPA2-PSK]\tshared"
EVENT=b"<3>CTRL-EVENT-SCAN-RESULTS"
TAGGED=EVENT+b" id=42"

class Model:
    def __init__(self, early=False):
        self.queue=[]
        self.cache=OLD
        self.early=early
        self.sent=[]
    def __enter__(self): return self
    def __exit__(self,*_): pass
    def bind(self,_): pass
    def connect(self,_): pass
    def settimeout(self,_): pass
    def send(self,payload):
        self.sent.append(payload)
        # Exact same unrelated completion and eventual newly-completed 5GHz cache.
        if payload == b"SCAN":
            self.queue += [(b"OK", None), (EVENT, OLD), (EVENT, NEW)] if not self.early else [(EVENT, NEW), (b"OK", None)]
        elif payload == b"SCAN use_id=1":
            self.queue += [(b"42", None), (EVENT, OLD), (TAGGED, NEW)] if not self.early else [(TAGGED, NEW), (b"42", None)]
        elif payload == b"SCAN_RESULTS":
            self.queue = [(self.cache, None)]
        else:
            self.queue += [(b"OK", None)]
    def recvmsg(self,_):
        if not self.queue: raise TimeoutError
        value, cache = self.queue.pop(0)
        if cache is not None: self.cache = cache
        return value, (), 0, None

def run(which, early, expected):
    m=mod(which)
    with TemporaryDirectory(dir=".") as tmp:
        model = Model(early)
        with patch.object(m.socket, "socket", return_value=model):
            assert m.scan(tmp+"/fake",tmp,wait=.125)==expected
    assert sum(x.startswith(b"SCAN") and x!=b"SCAN_RESULTS" for x in model.sent)==1

run("scan-base", False, (0, OLD+b"\n"))
run("scan-next", False, (0, NEW+b"\n"))
run("scan-base", True, (3, b""))
run("scan-next", True, (0, NEW+b"\n"))
print("Before/after: old mislabeled stale 2.4-only cache and lost early completion; new exact ID captures simulated 5GHz row without second scan (4/4)")
