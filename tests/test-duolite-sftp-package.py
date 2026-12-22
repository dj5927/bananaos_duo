#!/usr/bin/env python3
"""Source contract and optional proof against the built Duo SquashFS."""
import argparse
import pathlib
import re
import subprocess

root=pathlib.Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser();p.add_argument("--rootfs",type=pathlib.Path);p.add_argument("--unsquashfs",default="unsquashfs");o=p.parse_args()
br=root/"overlay/buildroot"
cfg=(br/"configs/banana_duolite_defconfig").read_text()
assert re.search(r"^BR2_PACKAGE_DROPBEAR=y$",cfg,re.M)
assert re.search(r"^BR2_PACKAGE_BANANA_SFTP_SERVER=y$",cfg,re.M)
assert not re.search(r"^BR2_PACKAGE_OPENSSH(?:_.*)?=y$",cfg,re.M)
pkg=br/"package/banana-sftp-server"
mk=(pkg/"banana-sftp-server.mk").read_text()
assert "BANANA_SFTP_SERVER_MAKE_OPTS = sftp-server" in mk
assert "BANANA_SFTP_SERVER_LICENSE_FILES = LICENCE" in mk
a=mk.index("define BANANA_SFTP_SERVER_INSTALL_TARGET_CMDS")
b=mk.index("\nendef",a)
assert mk[a:b].splitlines()[1:]==["\t$(INSTALL) -D -m 0755 $(@D)/sftp-server $(TARGET_DIR)/usr/libexec/sftp-server"]
assert "depends on BR2_PACKAGE_DROPBEAR" in (pkg/"Config.in").read_text()
patch=(root/"patches/0015-duolite-sftp-subsystem.patch").read_text()
assert '::access("/usr/libexec/sftp-server", X_OK) == 0' in patch
assert 'sftp ? "SSH / SFTP" : "SSH"' in patch
if o.rootfs:
 def fs(*args):return subprocess.check_output([o.unsquashfs,*args],timeout=90)
 names=set(fs("-ls",str(o.rootfs)).decode().splitlines())
 assert "squashfs-root/usr/libexec/sftp-server" in names
 assert "squashfs-root/usr/bin/scp" in names and "squashfs-root/usr/sbin/dropbear" in names
 assert not names.intersection({"squashfs-root/usr/sbin/sshd","squashfs-root/usr/libexec/sshd-auth","squashfs-root/usr/libexec/sshd-session","squashfs-root/etc/init.d/S50sshd"})
 def cat(path):return fs("-cat",str(o.rootfs),path)
 image=cat("usr/libexec/sftp-server")
 assert image.startswith(b"\x7fELF\x02\x01") and int.from_bytes(image[18:20],"little")==183
 assert b"/usr/libexec/sftp-server" in cat("usr/sbin/dropbear")
 default=cat("etc/banana/settings.conf").decode()
 assert re.search(r"^\s*ssh\s*=\s*off\s*$",default,re.M)
 boot=cat("etc/init.d/rcS").decode()
 assert 'ssh up' in boot and 'ssh[[:space:]]*=[[:space:]]*on' in boot
 print("Duo firmware: exactly the AArch64 subsystem, stock Dropbear/SCP, SSH off default, no other daemon.")
print("SFTP-only source/package contract passed.")
