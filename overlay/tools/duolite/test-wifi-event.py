import importlib.machinery
import importlib.util
import socket
from pathlib import Path
import tempfile
from unittest.mock import patch
import unittest

path=Path(__file__).resolve().parents[2]/"system/rootfs/usr/libexec/banana/duolite-wifi-event-scan"
loader=importlib.machinery.SourceFileLoader("scan", str(path))
spec=importlib.util.spec_from_loader("scan", loader)
scan=importlib.util.module_from_spec(spec)
loader.exec_module(scan)
HEADER=b"bssid / frequency / signal level / flags / ssid"
RESULT=HEADER+b"\n02:00:00:00:00:00\t5180\t-48\t[WPA2]\n"
EVENT=b"<3>CTRL-EVENT-SCAN-RESULTS "

class TestScan(unittest.TestCase):
    def run_case(self, sequence, expected, fresh=False):
        commands=[]
        class Model:
            def __init__(self):
                self.replies=[]
                self.phases=iter(sequence)
            def __enter__(self): return self
            def __exit__(self,*_): pass
            def bind(self,_): pass
            def connect(self,_): pass
            def settimeout(self,_): pass
            def send(self,command):
                if command == b"DETACH":
                    self.replies.append(b"OK")
                else:
                    self.replies.extend(next(self.phases))
                    commands.append(command)
            def recvmsg(self,_):
                if not self.replies:
                    raise TimeoutError
                return self.replies.pop(0), (), 0, None
        with tempfile.TemporaryDirectory(prefix="duo-qa.") as tmp:
            with patch.object(scan.socket,"socket",return_value=Model()):
                status, value=scan.scan(tmp+"/fake",tmp,wait=.25)
            self.assertFalse(list(Path(tmp).iterdir()))
        self.assertEqual(status,expected)
        self.assertEqual(value,RESULT if fresh else b"")
        return commands

    def test_waits_for_scan_finished_and_reads_new_cache(self):
        self.assertEqual(self.run_case([[b"OK"],[b"OK",EVENT.rstrip()],[RESULT]],0,True),
                         [b"ATTACH",b"SCAN",b"SCAN_RESULTS"])

    def test_busy_waits_instead_of_restarting(self):
        self.assertEqual(self.run_case([[b"OK"],[EVENT.rstrip(),b"FAIL-BUSY"],[RESULT]],0,True),
                         [b"ATTACH",b"SCAN",b"SCAN_RESULTS"])

    def test_unrelated_or_stale_event_does_not_finish_new_scan(self):
        self.assertEqual(self.run_case([[b"OK"],[EVENT.rstrip(),b"OK",b"<3>CONNECTED"]],3),
                         [b"ATTACH",b"SCAN"])

    def test_scan_failed_falls_back_to_cache_without_new_scan(self):
        self.assertEqual(self.run_case([[b"OK"],[b"OK",b"<3>CTRL-EVENT-SCAN-FAILED ret=-16"]],3),
                         [b"ATTACH",b"SCAN"])

    def test_unavailable_control_does_not_scan(self):
        self.assertEqual(self.run_case([[b"FAIL"]],2),[b"ATTACH"])

if __name__=="__main__":
    unittest.main()
