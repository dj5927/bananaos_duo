################################################################################
#
# azahar-rf
#
################################################################################

AZAHAR_RF_VERSION = b36570a5ad88ab60a60714a3f1634e0df85a6371
AZAHAR_RF_SITE = https://github.com/rfandango/azahar-rf.git
AZAHAR_RF_SITE_METHOD = git
AZAHAR_RF_GIT_SUBMODULES = YES
AZAHAR_RF_LICENSE = GPL-3.0-or-later, bundled component licenses
AZAHAR_RF_LICENSE_FILES = LICENSE.txt
AZAHAR_RF_SUPPORTS_IN_SOURCE_BUILD = NO
AZAHAR_RF_DEPENDENCIES = host-pkgconf alsa-lib sdl2 zlib qt6base qt6multimedia qt6wayland vulkan-loader
AZAHAR_RF_CONF_OPTS = \
	-DCMAKE_BUILD_TYPE=Release \
	-DCMAKE_POLICY_VERSION_MINIMUM=3.5 \
	-DUSE_SYSTEM_QT=ON \
	-DQT_HOST_PATH=$(HOST_DIR) \
	-DQT_TARGET_PATH=$(STAGING_DIR)/usr \
	-DENABLE_QT=ON \
	-DENABLE_QT_TRANSLATION=OFF \
	-DENABLE_QT_UPDATE_CHECKER=OFF \
	-DENABLE_SDL2=ON \
	-DENABLE_OPENAL=OFF \
	-DENABLE_LIBUSB=OFF \
	-DENABLE_FFMPEG=OFF \
	-DENABLE_OPENGL=OFF \
	-DENABLE_VULKAN=ON \
	-DENABLE_ROOM=OFF \
	-DENABLE_ROOM_STANDALONE=OFF \
	-DENABLE_TESTS=OFF \
	-DENABLE_WEB_SERVICE=OFF \
	-DENABLE_SCRIPTING=OFF \
	-DENABLE_GDBSTUB=OFF \
	-DENABLE_DISCORD_RPC=OFF \
	-DENABLE_BUILTIN_KEYBLOB=OFF \
	-DENABLE_LTO=OFF \
	-DCITRA_WARNINGS_AS_ERRORS=OFF

define AZAHAR_RF_INSTALL_TARGET_CMDS
	$(INSTALL) -D -m 0755 $(AZAHAR_RF_BUILDDIR)/bin/Release/azahar \
		$(TARGET_DIR)/usr/bin/azahar-rf
	$(INSTALL) -D -m 0755 $(AZAHAR_RF_PKGDIR)/run-azahar-rf-qa \
		$(TARGET_DIR)/usr/libexec/banana/run-azahar-rf-qa
endef

$(eval $(cmake-package))
