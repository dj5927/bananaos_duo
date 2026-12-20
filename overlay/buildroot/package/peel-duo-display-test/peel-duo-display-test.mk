PEEL_DUO_DISPLAY_TEST_VERSION = 0.2.10
PEEL_DUO_DISPLAY_TEST_SOURCE = Peel-3DS-v$(PEEL_DUO_DISPLAY_TEST_VERSION)-source.tar.gz
PEEL_DUO_DISPLAY_TEST_SITE = https://github.com/ievy3/Peel-3DS/releases/download/v$(PEEL_DUO_DISPLAY_TEST_VERSION)
PEEL_DUO_DISPLAY_TEST_LICENSE = GPL-3.0-or-later, MIT, BSD-2-Clause and individual component notices
PEEL_DUO_DISPLAY_TEST_LICENSE_FILES = licenses/PeeledOS-LICENSE-MIT.txt standalone/vendor/THIRD-PARTY-NOTICES.txt core/LICENSE.txt core/externals/xxHash/LICENSE
PEEL_DUO_DISPLAY_TEST_DEPENDENCIES = mesa3d-adreno libdrm libpng freetype alsa-lib host-python3 host-pkgconf

define PEEL_DUO_DISPLAY_TEST_BUILD_CMDS
	$(TARGET_MAKE_ENV) CC="$(TARGET_CC)" CXX="$(TARGET_CXX)" \
		CPPFLAGS="$(TARGET_CPPFLAGS)" CFLAGS="$(TARGET_CFLAGS)" CXXFLAGS="$(TARGET_CXXFLAGS)" \
		LDFLAGS="$(TARGET_LDFLAGS)" PKG_CONFIG="$(PKG_CONFIG_HOST_BINARY)" PYTHON="$(HOST_DIR)/bin/python3" \
		sh $(PEEL_DUO_DISPLAY_TEST_PKGDIR)/files/build-display-only.sh $(@D) $(@D)/duo-display-build
endef

define PEEL_DUO_DISPLAY_TEST_INSTALL_TARGET_CMDS
	$(INSTALL) -D -m 0755 $(@D)/duo-display-build/peel-duo-display $(TARGET_DIR)/usr/libexec/banana/peel-duo-display
	$(INSTALL) -D -m 0755 $(@D)/duo-display-build/peel-duo-display-probe $(TARGET_DIR)/usr/libexec/banana/peel-duo-display-probe
	$(INSTALL) -D -m 0644 $(@D)/duo-display-build/peel-duo-display-pattern.so $(TARGET_DIR)/usr/libexec/banana/peel-duo-display-pattern.so
	$(INSTALL) -D -m 0755 $(PEEL_DUO_DISPLAY_TEST_PKGDIR)/files/run-peel-duo-display $(TARGET_DIR)/usr/libexec/banana/run-peel-duo-display
	$(INSTALL) -D -m 0644 $(PEEL_DUO_DISPLAY_TEST_PKGDIR)/files/display.peelqa "$(TARGET_DIR)/usr/share/banana/apps/Peel 3DS Display Test.peelqa"
	$(INSTALL) -D -m 0644 $(@D)/licenses/PeeledOS-LICENSE-MIT.txt $(TARGET_DIR)/usr/share/banana/licenses/peel-duo-display/PeeledOS-LICENSE-MIT.txt
	$(INSTALL) -D -m 0644 $(@D)/standalone/vendor/THIRD-PARTY-NOTICES.txt $(TARGET_DIR)/usr/share/banana/licenses/peel-duo-display/THIRD-PARTY-NOTICES.txt
	$(INSTALL) -D -m 0644 $(@D)/core/LICENSE.txt $(TARGET_DIR)/usr/share/banana/licenses/peel-duo-display/COPYING.GPL-3.0
	$(INSTALL) -D -m 0644 $(@D)/core/externals/xxHash/LICENSE $(TARGET_DIR)/usr/share/banana/licenses/peel-duo-display/LICENSE.xxHash
endef

$(eval $(generic-package))
