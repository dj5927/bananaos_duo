# Duo Lite 2D 에뮬레이터

- **NES:** 기존 기본값은 그대로 두고, 기타 시스템의 NES 에뮬레이터 선택에 Nestopia UE와 Mesen을 추가합니다. 코어를 바꾸면 기존 코어의 즉시저장 파일을 이전 코어에서 다시 불러와야 할 수 있습니다.
- **PC Engine:** `roms/pcengine`에 `.pce` 게임을 넣습니다.
- **PC Engine CD:** `roms/pcenginecd`에 `.chd` 또는 `.cue`와 데이터 트랙을 함께 넣습니다. CloneCD라면 `.ccd`와 관련 파일을 함께 보관합니다. 가지고 있는 `syscard3.pce` BIOS는 `bios` 폴더에 넣습니다. 게임과 BIOS는 펌웨어에 포함하지 않습니다.
- 세 코어 모두 기존 Duo Lite RetroArch를 사용하므로 새 GPU 드라이버를 설치하거나 기본 NES 설정을 바꾸지 않습니다.
- [Nestopia UE 소스](https://github.com/libretro/nestopia/tree/d613c2c38f6d30aea69394f62d26a45a8a0932dc), [Mesen 소스](https://github.com/libretro/Mesen/tree/db07fcfce64cb09e95b4c61bff39d94c457eeddb), [Beetle PCE Fast 소스](https://github.com/libretro/beetle-pce-fast-libretro/tree/2e08e70fdb558ad865b738d48ffab5b03c4716e7)
