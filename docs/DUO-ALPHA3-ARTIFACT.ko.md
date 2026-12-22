# Duo Lite 0.8.0-alpha.3 통합 검토 빌드

출발점은 이미 공개된 alpha.2 실물 빌드 35b612d와 그 직계 검토
커밋 f09f6aa → 7a105298 → 6a7c23c → 7941f8e입니다. 기존 공개
alpha.2 OTA·피드, 안정 채널, OpenABL, Android 내장 공간은 건드리지
않습니다.

- 상단 Pad Test가 실제 가로 너비를 사용합니다. 스틱 그래프 비율, 하단
  표시, 입력 좌표는 유지합니다. Nano DS 화면 이름과 일시정지/렌더러
  표시를 고치며 게임 렌더러를 강제로 바꾸지 않습니다.
- 메뉴 ALSA 복구는 무한 대기 대신 제한된 복구를 사용합니다. 첫 효과음
  프라임은 `BANANA_DUOLITE_MENU_AUDIO_PRIME=1`, 음향 로그는
  `BANANA_MENU_AUDIO_TRACE=1`일 때만 켜집니다. 로그는 스피커 지연
  측정이 아닙니다.
- 독립 HOME 출력은 `BANANA_DUO_HOME_INDEPENDENT_FLIP=1`,
  F 메뉴 실험은 `/run/banana/duo-fmenu-return-trial`이 있어야
  동작합니다. 기본은 두 기능 모두 꺼짐이며 alpha.2부터 있던 HOME
  출력 최적화 설정은 별개입니다.
- N64는 기본 해상도·코어·셰이더 옵션을 그대로 둡니다. 1회 계측은
  해당 네이티브 Mupen64Plus-Next 경로에서만 마커로 실행합니다.
- Qt는 저장소의 독립 오프스크린 **도구 소스**만 있습니다. Qt 런타임,
  DuckStation, MKXP, 신규 EasyRPG/EasyPSP/EasyCast, Native Kyuhachi는
  이 구성에 추가하지 않았습니다. 기존 PC-98 Kairo98 libretro와 기존
  알려진 코어는 그대로입니다. 게임/ROM과 미검증 바이너리를 넣지 않습니다.

정확한 전용 검토 브랜치의 push만 단일 네이티브 빌드를 시작합니다.
읽기 전용 GitHub 권한이며 릴리스·태그·OTA 업로드 단계가 없습니다.
원본 alpha.2 OTA 해시를 고정하고 새 이미지를 실물 SD 구조와 비교합니다.
대상 OTA는 런너 내부에서만 A→B/B→A·복귀·실패 보호에 사용하며, 검토
아티팩트에는 공장형 SD 이미지·대응 소스·검증 JSON만 남깁니다.
GitHub Actions의 공개 저장소 아티팩트를 비공개 설치 피드로 보지 마세요.

하드웨어 확인은 별도입니다. 추가 SD에서 부팅/종료, 4가지 HOME/F 조합,
양쪽 패널과 터치, F 메뉴에서 복귀·강제 종료, 잭 전환·일시정지/재개 후
소리, 같은 N64 장면의 계측, Nano DS 실제 게임 화면을 확인해야 합니다.
호스트/QEMU 시험은 드라이버 경계의 동작을 검증하며 실기 프레임률,
깜빡임, 오디오 지연, 입력감 또는 신규 코어 구동을 보증하지 않습니다.
