# 듀오 라이트 Windows SD 시험판 설치

- 대상은 Retroid Pocket Duo Lite(QCS6125)뿐입니다. **Duo Lite Plus에는 쓰지 마세요.**
- 이미 외부 SD 부팅이 가능한 기기용입니다. 이 팩은 Android 내장 저장소나 ABL을 설치·변경하지 않습니다.
- 설치 대상은 내용이 지워져도 되는 여분의 microSD입니다. 기존 Android와 기존 카드는 건드리지 않습니다.

1. 릴리스의 이미지, `SHA256SUMS-duolite.txt`, Windows 도구 ZIP을 같은 폴더에 둡니다. ZIP을 풀고 `Check-DuoLite-SD.cmd`를 실행해 SHA-256 통과를 확인합니다.
2. Raspberry Pi Imager의 **Use custom**에서 검증된 `.img.gz`를 고릅니다. 대상이 여분의 microSD인지 이름과 용량을 확인한 뒤 씁니다.
3. 카드를 안전하게 제거해 듀오 라이트에 넣습니다. 기존 외부 부팅 메뉴에서 **Retroid Pocket Duo Lite**를 선택합니다. 첫 부팅을 한 번 끝내야 게임·세이브용 `BANANA` 데이터 영역이 만들어집니다.
4. 기기에서 정상 종료하고 카드를 뺀 뒤 Windows에 연결합니다. 게임은 `BANANA/roms`에 넣습니다. Windows가 포맷하라고 하면 취소합니다.

## SSH 및 지원 로그

SSH는 기본 꺼짐입니다. 기기에서 **설정 → 네트워크 → 파일 공유 → SSH password**를 열고 자신의 암호를 두 번 입력한 뒤 SSH를 켭니다. 접속 계정은 `root`, 포트는 22입니다. 공용 기본 암호는 없습니다. 기존 공개키도 계속 사용할 수 있고, **SSH key only**를 두 번 선택하면 암호 로그인만 제거할 수 있습니다. 현재 듀오 릴리스의 파일 전송 지원 범위는 RG DS와 다를 수 있습니다.

지원 요약은 `BANANA/banana/logs/support-summary.txt`입니다. SSID, 주소, 키를 제외한 상태만 담습니다.

## 검증 범위

공식 alpha.61 커널과 보드 파일은 그대로 사용합니다. 4:3, 상·하단 화면, 에뮬레이터 동작은 공식 기반을 유지하며 이 이미지의 실제 듀오 부팅은 아직 확인하지 못했습니다. Windows 테스트 범위는 릴리스 안내를 참고하세요. 새 카드 설치용이며 RG DS·Plus OTA와는 무관합니다.

## 부팅용 SD를 인식하지 못하는 경우

기존 alpha.62/63 이미지는 부팅 파티션이 FAT32였습니다.
Windows 자동 드라이브 문자 방지와 A/B PARTUUID는 유지하고,
새 설치 이미지에서는 실물 Duo Lite에서 Rufus로 기록해 부팅을 확인한
FAT16 형식을 사용합니다. Windows 재연결 후 부팅은 별개의 검사입니다.
