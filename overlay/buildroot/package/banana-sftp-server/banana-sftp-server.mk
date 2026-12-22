################################################################################
#
# banana-sftp-server
#
################################################################################

BANANA_SFTP_SERVER_VERSION = 10.2p1
BANANA_SFTP_SERVER_SOURCE = openssh-$(BANANA_SFTP_SERVER_VERSION).tar.gz
BANANA_SFTP_SERVER_SITE = https://cdn.openbsd.org/pub/OpenBSD/OpenSSH/portable
BANANA_SFTP_SERVER_DL_SUBDIR = openssh
BANANA_SFTP_SERVER_LICENSE = BSD-3-Clause, BSD-2-Clause, Public Domain
BANANA_SFTP_SERVER_LICENSE_FILES = LICENCE
BANANA_SFTP_SERVER_DEPENDENCIES = host-pkgconf openssl zlib
BANANA_SFTP_SERVER_CPE_ID_VENDOR = openbsd
BANANA_SFTP_SERVER_CPE_ID_PRODUCT = openssh
BANANA_SFTP_SERVER_CPE_ID_VERSION = 10.2
BANANA_SFTP_SERVER_CPE_ID_UPDATE = p1

BANANA_SFTP_SERVER_CONF_ENV = LD="$(TARGET_CC)"
BANANA_SFTP_SERVER_CONF_OPTS = 	--libexecdir=/usr/libexec 	--sysconfdir=/etc/ssh 	--with-pid-dir=/var/run 	--disable-lastlog 	--disable-utmp 	--disable-utmpx 	--disable-wtmp 	--disable-wtmpx 	--disable-strip 	--without-pam 	--without-selinux 	--without-audit 	--without-ssl-engine

BANANA_SFTP_SERVER_MAKE_OPTS = sftp-server

# Leave Dropbear's listener and built-in classic SCP symlink untouched.
define BANANA_SFTP_SERVER_INSTALL_TARGET_CMDS
	$(INSTALL) -D -m 0755 $(@D)/sftp-server $(TARGET_DIR)/usr/libexec/sftp-server
endef

$(eval $(autotools-package))
