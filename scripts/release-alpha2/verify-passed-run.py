"""Verify the exact completed previous acceptance, without re-running it."""
import hashlib
import json
from pathlib import Path
import re
import sys

OTA = "fa8965665b6d8e409967b59dba42e1fc514d0c5deeb6701839aa7f6bab2faf36"
IMAGE = "3fa03356c9aba291b034a1c5c40cc5a3a9e583ec665f4303b9a5a8dd120bb36f"
PASSED = {"roundtrip_a", "roundtrip_b", "interrupt_a", "readback_b"}


def verify(lines):
    cases, rows = [], []
    for line in lines:
        line = line.partition(" ")[2].strip()
        case = re.fullmatch(r"PASS ([a-z_]+)", line)
        if case:
            cases.append(case[1])
        if line.startswith("{"):
            try:
                row = json.loads(line)
            except ValueError:
                continue
            if row.get("state") == "offline_file_backed_acceptance_passed":
                rows.append(row)
    if len(cases) != len(PASSED) or set(cases) != PASSED or len(rows) != 1:
        raise ValueError("original QA job lacks exact complete A/B success")
    row, = rows
    expected = {
        "run": "50941054996",
        "commit": "35b612d94d88a90bc1039cb5980eef37e9087487",
        "tree": "c4c5bedc4b0117f3dbfc8dec6d6d2fc315fee6f3",
        "kernelImageSha256": IMAGE,
        "otaSha256": OTA,
        "effectiveKernelConfigSha256": "1ec02850e10d4df0aa58872d0df574da03a6638fc23db0d0d8b5b49a4cb77fe4",
        "kernelInput": {
            "patch": "overlay/buildroot/board/duolite/linux-patches/4-0213-wifi-ath10k-send-pmf-peers-to-wmi-tlv-firmware.patch",
            "sha256": "6fb667db617e7db7adc9de1a08baa181a8f9534b372e6a24e667cdeb93325a51",
        },
        "sources": {"legalLinuxArchive": "source/legal-info/sources/linux-custom/linux-7.3.5.tar.xz",
                    "portPaths": 328, "preparedKernelPaths": 108},
    }
    if any(row.get(k) != v for k, v in expected.items()) or row.get("actualHardware") is not False:
        raise ValueError("original QA scope or immutable qualified digests changed")
    return row


def verify_receipt(raw):
    if hashlib.sha256(raw).hexdigest() != "d4b389c8c3b58ae30b8d4a4f422ad868476ddc160a8f706e60ce8fbcc392013a":
        raise ValueError("sealed connector receipt changed")
    evidence = json.loads(raw)
    origin = {
        "schema": 1,
        "repository": "dj5927/bananaos_duo",
        "qualificationRunId": "50955990316",
        "qualificationJobId": "157306721153",
        "qualificationHead": "17b1bdaf4e375903f10aa4fad680a67ee8297676",
        "qualifiedBuildArtifactId": "17501824637",
        "qualifiedBuildZipSha256": "12e8f8370123c1dfe4e01145f57a5bb67d3747923d211ad8ccf0a2cd71052ada",
    }
    if any(evidence.get(k) != v for k, v in origin.items()):
        raise ValueError("wrong authenticated acceptance or original artifact")
    if evidence["verdict"].get("publication") is not False:
        raise ValueError("receipt must not claim actual publication")
    times = [r["time"] for r in evidence["checks"]] + [evidence["verdictTime"]]
    if (len(times) != 5 or times != sorted(set(times)) or
            any(not re.fullmatch(r"2026-12-22T02:41:[0-5][0-9]\.[0-9]{7}Z", t) for t in times)):
        raise ValueError("original QA proof markers out of order or missing")
    messages = [r["time"] + " " + r["message"] for r in evidence["checks"]]
    return verify(messages + [evidence["verdictTime"] + " " + json.dumps(evidence["verdict"])])


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Provide the sealed sanitized connector receipt as a file.")
    print(json.dumps(verify_receipt(Path(sys.argv[1]).read_bytes()), sort_keys=True))
