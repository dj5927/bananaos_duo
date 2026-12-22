"""Verify the exact completed previous acceptance, without re-running it."""
import json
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


if __name__ == "__main__":
    print(json.dumps(verify(sys.stdin), sort_keys=True))
