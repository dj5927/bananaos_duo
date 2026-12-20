# Retroid Pocket Duo Lite eMMC: offline preflight only

This folder is independent of the BananaOS SD image. **It is not an eMMC installer.** It does not inspect a physical device, unlock or root it, interact with boot security, make backups, move data, write partitions, or issue flashing commands. It only reads a local regular JSON file and prints an assessment. Genuine 64/128 GB hardware layouts have **not** been measured or verified for this tool. The two included example layouts are fictional.

## Run

Python 3.10+ (standard library only):

    python duolite_emmc_preflight.py synthetic-64gb.json --requested-mib 4096
    python duolite_emmc_preflight.py synthetic-128gb.json
    python -B test_preflight.py

On Windows, use `py -3` instead of `python` if needed. Exit code **2** is intentional: layout parsed but installation remains blocked. Exit code **1** means an invalid report (malformed command syntax itself uses argparse's exit code 2 and prints usage to stderr).

## What belongs in a report

Use the two JSON examples as the schema. Record the *measured* logical sector size and sector count; do not estimate them from the advertised 64 or 128 GB. Use inclusive LBA bounds and all entries from an authorized, complete GPT layout report. The fields `model` and `board` are normalized declaration tokens (`Retroid Pocket Duo Lite` and `duolite`), not independent hardware identification. If the exporter cannot provide usable LBA bounds and a complete entry list, stop rather than inventing values. Do not include serial numbers, paths, user/volume labels, GPT GUIDs, keys, Android contents or backups. Only standard, sanitized ASCII partition names and sector geometry belong in these files. Copy exported reports to a normal local file before analysis; a disk/image/device path is not accepted.

A canonical SHA-256 is calculated from the declared model/board, capacity/geometry and sorted partition names/ranges. The only embedded known hashes are those of the two synthetic examples. Formatting and entry order do not affect the hash; a partition bound or name change does. A hash match is not authorization, hardware attestation, nor evidence of valid on-device GPT copies or signature/boot status.

The result separately lists outside-usable reservations, declared existing partitions, and gaps in the supplied geometry. Even when a gap is numerically larger than the requested size it cannot establish what may be used. Alignment, firmware reservations, Android dynamic partition ownership, boot areas and support for recovery are not determined by this report. No existing storage is counted as reclaimable and data preservation is not claimed.

Any future factory-reset installation must be a separate explicit opt-in, only after genuine 64 and 128 GB devices, supported install and recovery paths, complete raw GPT validation, hardware tests, and tested external backup/restore. Assume all device-local data would be lost. If there is no supported install/unlock path, stop. Keep SD boot as the non-destructive option.

## 한국어 안내

이 도구는 **설치 도구가 아니라 오프라인 사전 검토용**이에요. SD 릴리스와 별개이고 기기나 파티션은 열거나 수정하지 않아요. 예제 두 개는 가짜 배치이고 실제 64/128GB 기기에서 검증된 자료는 아직 없어요. 결과에서 빈 구간이 충분해 보여도 실제로 설치 가능한 공간이라는 뜻은 아니에요. 실제 설치는 두 용량의 기기 검증과 백업·복구 확인 이후, 데이터가 지워질 수 있음을 이해하고 공장초기화 방식을 별도로 선택하는 경우에만 검토할 수 있어요. 지금은 SD 부팅을 그대로 사용하세요.

Before any future device-specific support, independently verify the QCS6125 eMMC model (not the 128 GB Q-7790 Plus), Android update/snapshot state and userdata update headroom. This offline report intentionally does not inspect those states.
