# PortMaster on Duo Lite

On a fresh SD card, **Ports → PortMaster** is available after boot. No network request is made at boot. Open it with Wi-Fi once to install the original, checksum-verified PortMaster; there is no separate installer app to open. Existing PortMaster installations open without downloading again, and their own updates are not overwritten. Port downloads, updates, and games with missing runtime downloads still require a network connection.

If you already have the exact official [PortMaster.zip (2026.10.03-1041)](https://github.com/PortsMaster/PortMaster-GUI/releases/tag/2026.10.03-1041), you can put it in `roms/ports/PortMaster.zip` and open the same entry without downloading the package again. Keep it as a ZIP. The installer verifies SHA-256 `6e4fa938c39efdb9237aa9973b3ce3f318242ada171f26cd72511b09e393fdf2`. An incomplete existing `roms/ports/PortMaster` is left in place, not overwritten. Use the official PortMaster installer to repair it. Initial setup errors are recorded in `roms/ports/.portmaster-bootstrap.log` on the SD card.

**OTA:** This removes only the bundled Slopetanium app and home tile. It does not delete `/data/slopetanium`, user-managed native app tiles, port files, or saves. Existing `roms/ports/PortMaster.sh` is kept, including one maintained by PortMaster itself.

## Source and license

The upstream [PortMaster GUI source at this tag](https://github.com/PortsMaster/PortMaster-GUI/tree/2026.10.03-1041) uses the [MIT license](https://github.com/PortsMaster/PortMaster-GUI/blob/2026.10.03-1041/LICENSE). The official ZIP also contains multiple third-party compiled components and assets, each with its own notices in `PortMaster/licenses/`. It is retrieved directly from the official release at first use, not included in this firmware, its source archive, or OTA. A distributable firmware seed would first need a license/source inventory with pinned corresponding sources and notices for each such binary and asset, or a compatible source-built minimal seed that is separately audited and tested. The GUI’s MIT license alone does not establish that. The user-provided official ZIP path above is the offline option.

## 한국어

새 SD에서도 **Ports → PortMaster**가 바로 보여요. 처음 열 때 Wi-Fi로 공식 파일을 자동 설치하며, 별도 앱을 실행할 필요는 없어요. 이미 설치된 PortMaster와 자체 업데이트는 그대로 사용해요. 같은 버전의 공식 ZIP을 직접 가지고 있다면 `roms/ports/PortMaster.zip`에 넣어 첫 설치도 오프라인으로 진행할 수 있어요. OTA는 Slopetanium 기본 앱만 빼며 기존 데이터, 포트, 세이브는 삭제하지 않아요.
