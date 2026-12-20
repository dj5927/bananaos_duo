#!/bin/bash
# Run only inside a private network/mount namespace (unshare --net --mount --propagation private).
set -euo pipefail
[ "$(readlink /proc/self/ns/net)" != "$(readlink /proc/1/ns/net)" ] || { echo 'Run in a private network namespace' >&2; exit 2; }
[ "$(readlink /proc/self/ns/mnt)" != "$(readlink /proc/1/ns/mnt)" ] || { echo 'Run in a private mount namespace' >&2; exit 2; }
D=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
B=${1:?pass the original Duo Lite alpha.61 SquashFS path}
H=$(mktemp -d /tmp/duolite-auth63.XXXXXXXX)
R="$H/root"
unsquashfs -no-progress -no-xattrs -d "$R" "$B" etc/passwd etc/group etc/shadow usr/sbin/dropbear usr/bin usr/lib usr/lib64 lib lib64 bin root 2>/dev/null || [ -x "$R/usr/sbin/dropbear" ]
mkdir -p "$R/dev" "$R/run/banana" "$R/data/banana/ssh" "$R/root" "$R/usr/libexec/banana"
for x in $(ldd /usr/bin/qemu-aarch64 | awk '/=> \/.* \(0x/ {print $3} /^\s*\/.*ld-linux/ {print $1}'); do
 mkdir -p "$R/$(dirname "$x")"; cp -L "$x" "$R/$x"
done
mkdir -p "$R/lib64" "$R/usr/libexec/qemu-binfmt"
cp -L /lib64/ld-linux-x86-64.so.2 "$R/lib64/ld-linux-x86-64.so.2"
cp -L /usr/libexec/qemu-binfmt/aarch64-binfmt-P "$R/usr/libexec/qemu-binfmt/aarch64-binfmt-P"
[ -e "$R/dev/null" ] || mknod -m 666 "$R/dev/null" c 1 3
[ -e "$R/dev/urandom" ] || mknod -m 666 "$R/dev/urandom" c 1 9
sed -i 's/^root:[^:]*/root:*/' "$R/etc/shadow"
shadow=$(sha256sum "$R/etc/shadow")
sed 's@-T 5 -r@-T 5 -p 127.0.0.1:22452 -r@' "$D/overlay/system/rootfs/usr/libexec/banana/ssh" >"$R/usr/libexec/banana/ssh"
chmod 755 "$R/usr/libexec/banana/ssh"
entry() { chroot "$R" /usr/libexec/banana/ssh "$@"; }
cleanup() { entry down 2>/dev/null || :; umount "$R/proc" 2>/dev/null || :; }
trap cleanup EXIT
mkdir -p "$R/proc"
mount -t proc proc "$R/proc"
ip link set lo up
printf 'ssh = off\n' >"$R/data/banana/settings.conf"
if entry up >"$H/no.log" 2>&1; then exit 4; fi
grep -Fq 'not started' "$H/no.log"
if printf 'short\n' | entry set-password; then exit 5; fi
PASS_FIXTURE='Local Fixture Only 63'
printf '%s\n' "$PASS_FIXTURE" | entry set-password
grep -Eq '^\$6\$' "$R/data/banana/ssh/password.hash"
! grep -Fq "$PASS_FIXTURE" "$R/data/banana/ssh/password.hash"
test ! -e "$R/run/banana/dropbear.pid"
printf 'ssh = on\n' >"$R/data/banana/settings.conf"
entry up
chroot "$R" /usr/bin/dropbearkey -y -f /data/banana/ssh/host_key_ed25519 | awk '/^ssh-ed25519 /{print "[127.0.0.1]:22452", $1,$2}' >"$H/known"
test -s "$H/known"
cat >"$H/ask" <<'EOF'
#!/bin/sh
printf '%s\n' "$PASS_FIXTURE"
EOF
chmod 700 "$H/ask"
opts=(-o ConnectTimeout=4 -o StrictHostKeyChecking=yes -o UserKnownHostsFile="$H/known" -o IdentitiesOnly=yes -p 22452 root@127.0.0.1)
auth() { env PASS_FIXTURE="$1" SSH_ASKPASS="$H/ask" SSH_ASKPASS_REQUIRE=force DISPLAY=none ssh -o NumberOfPasswordPrompts=1 -o PreferredAuthentications=password -o PubkeyAuthentication=no "${opts[@]}" 'printf "ARM_PASSWORD_OK\\n"'; }
auth "$PASS_FIXTURE" | grep -qx ARM_PASSWORD_OK
if auth 'Not The Test Password' >"$H/wrong" 2>&1; then exit 6; fi
entry down
test "$(sha256sum "$R/etc/shadow")" = "$shadow"
entry up
auth "$PASS_FIXTURE" | grep -qx ARM_PASSWORD_OK
entry clear-password
test ! -e "$R/data/banana/ssh/password.hash"
test "$(sha256sum "$R/etc/shadow")" = "$shadow"
if auth "$PASS_FIXTURE" >"$H/cleared" 2>&1; then exit 7; fi
ssh-keygen -qt ed25519 -N '' -f "$H/fixture"
cp "$H/fixture.pub" "$R/data/banana/ssh/authorized_keys"
entry up
ssh "${opts[@]}" -o BatchMode=yes -i "$H/fixture" 'printf "ARM_KEY_OK\n"' | grep -qx ARM_KEY_OK
if auth "$PASS_FIXTURE" >"$H/key-only" 2>&1; then exit 8; fi
echo DUOLITE_ARM_SSH_PASSWORD_AND_KEY_TEST_PASS
