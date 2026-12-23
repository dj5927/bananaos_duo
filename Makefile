.PHONY: prepare build check test release clean-source

prepare:
	python3 scripts/prepare.py

build:
	sh scripts/build.sh all

check:
	docker run --rm --user $$(id -u):$$(id -g) -v $(CURDIR)/build/source:/source:ro -v $(CURDIR)/build/work:/work banana-duolite-native-builder:bookworm python3 /source/tools/duolite/check-image.py --images /work/native/images --tools /work/native/host/bin
	docker run --rm --user $$(id -u):$$(id -g) -v $(CURDIR)/build/source:/source:ro -v $(CURDIR)/build/work:/work banana-duolite-native-builder:bookworm python3 /source/tools/duolite/test-headphone-pa.py /work/native/build/linux-custom/sound/soc/codecs/wcd937x.c
	docker run --rm --user $$(id -u):$$(id -g) -v $(CURDIR)/build/source:/source:ro -v $(CURDIR)/build/work:/work banana-duolite-native-builder:bookworm python3 /source/tools/duolite/test-rumble.py /work/native/build/linux-custom/drivers/input/misc/aw86927.c /work/native/build/linux-custom/drivers/input/joystick/rsinput.c
	docker run --rm --user $$(id -u):$$(id -g) -v $(CURDIR)/build/source:/source:ro -v $(CURDIR)/build/work:/work banana-duolite-native-builder:bookworm python3 /source/tools/duolite/test-wifi-roaming.py /work/native/build/linux-custom/drivers/net/wireless/ath/ath10k

test: prepare
	python3 tests/test-root-ownership.py
	python3 tests/test-prepare.py
	python3 tests/test-update.py
	python3 -B tests/test-ota-refresh.py
	python3 -B tests/test-pc98-evdev.py
	python3 tests/test-emulator-settings.py
	python3 tests/test-secure-ssh-and-summary.py
	python3 tests/test-portmaster.py
	python3 tests/test-touch.py
	python3 tests/test-duolite-wifi-power-save.py
	python3 -B build/source/tools/duolite/test-wifi-event.py
	python3 tests/test-peel-duo-display.py
	python3 build/source/tools/duolite/test-systems-registry.py
	python3 -B build/source/tools/duolite/test-runtime-launchers.py
	python3 -B build/source/tools/duolite/test-bananafront-opt-in.py
	sh tests/test-duolite-menu-audio-worker.sh build/source
	python3 -B tests/test-duo-game-menu.py
	python3 -B tests/test-duo-game-menu-host.py
	python3 -B build/source/system/tests/port-gpu-duolite-test.py
	python3 -B build/source/system/tests/duolite-nanods-routing-test.py
	bash build/source/ui/tests/update-apply.sh
	python3 build/source/system/bananad/tests/test-duolite-hardware.py
	python3 build/source/tools/duolite/test-clock.py

release: build check test
	sh scripts/build.sh legal-info
	python3 scripts/package.py --images build/work/native/images --source build/source --legal build/work/native/legal-info --output dist

clean-source:
	python3 -c "import shutil; shutil.rmtree('build/source', ignore_errors=True); shutil.rmtree('build/source.new', ignore_errors=True)"
