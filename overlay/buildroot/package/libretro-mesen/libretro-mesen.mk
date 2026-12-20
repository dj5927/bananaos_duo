# Native Linux libretro core. Use the Buildroot-selected CPU through TARGET_CC/CXX.
LIBRETRO_MESEN_VERSION = db07fcfce64cb09e95b4c61bff39d94c457eeddb
LIBRETRO_MESEN_SITE = $(call github,libretro,Mesen,$(LIBRETRO_MESEN_VERSION))
LIBRETRO_MESEN_LICENSE = GPL-3.0+
LIBRETRO_MESEN_LICENSE_FILES = LICENSE

define LIBRETRO_MESEN_BUILD_CMDS
	$(TARGET_MAKE_ENV) $(MAKE) -C $(@D)/Libretro platform=unix \
		CC="$(TARGET_CC)" CXX="$(TARGET_CXX)" \
		AR="$(TARGET_AR)" AS="$(TARGET_AS)" GIT_VERSION='"db07fcfc"'
endef

define LIBRETRO_MESEN_INSTALL_TARGET_CMDS
	$(INSTALL) -D -m 0644 $(@D)/Libretro/mesen_libretro.so \
		$(TARGET_DIR)/usr/lib/libretro/mesen_libretro.so
	$(INSTALL) -D -m 0644 $(@D)/LICENSE \
		$(TARGET_DIR)/usr/share/licenses/mesen-LICENSE.txt
endef

$(eval $(generic-package))
