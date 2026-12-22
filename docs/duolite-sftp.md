# Duo Lite Alpha 3 SFTP subsystem review

Scope: portable OpenSSH 10.2p1 sftp-server, built from the exact verified
release source, installed as /usr/libexec/sftp-server only. This uses the
subsystem path compiled into the existing Dropbear binary. No additional
daemon, service, listener, SSH port, key utility, default credentials,
authentication rules, startup, firewall or forwarding changes.
SSH is still opt-in in Settings > Network > File sharing > SSH / SFTP.
Existing shell and classic SCP remain handled by the same Dropbear.

Provenance: both RG DS and RG DS Plus .38 at 760dc2ac enable the Buildroot
OpenSSH server option; their firmware includes the external 165,800-byte
ARM SFTP subsystem. The RG .39 and .40 packagers verified byte-identical
unchanged rootfs files. Donor OpenSSH's other server executables are not
ported, and no RG DTB, board files, firewall or key files are copied.

Official archive SHA-256:
ccc42c0419937959263fa1dbd16dafc18c56b984c03562d2937ce56a60f798b2.
Portable OpenSSH's corresponding source and BSD/Public Domain notices
will be collected by normal Buildroot legal-info. No binary is kept in
the source tree. Build only make sftp-server; runtime needs existing libc
and the loader. The validated standalone reference is 145,504 bytes stripped.
This source-only review does not publish or build a firmware image.

Source test: python3 -B tests/test-duolite-sftp-package.py.
Once an Alpha 3 firmware is produced, also pass --rootfs PATH to verify
actual payload, expected ARM architecture, separately opt-in service and
absence of the OpenSSH daemon or init file. An existing valid public key or
configured password is still required. A working SFTP package does not
prove the handheld's Wi-Fi transport or GitHub OTA query.

Local evidence: the source recipe's actual install rule stages one 0755 file.
The exact candidate AArch64 sftp-server completed authenticated put/get over
an AF_UNIX pair with the stock Dropbear 2026.91 source in non-root test mode;
that fixture changes only its test subsystem path to the private chroot.
Classic SCP and shell succeeded in the same source fixture. Missing paths
and rejected keys were tested. The released ARM Dropbear binary separately
accepted the generated public key then was blocked by this cloud user
namespace's initgroups restriction; no device or full integration is implied.
All generated keys stayed in the local test and were removed afterward.

Buildroot package-only legal-info collected the pinned source archive and
verified matching LICENCE in the isolated local output.
