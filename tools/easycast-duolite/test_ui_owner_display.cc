/* SPDX-License-Identifier: MIT */
#include "kms.h"
#include <cassert>
#include <cstdio>
#include <fcntl.h>
#include <unistd.h>
int main()
{
    banana::Display owner;
    int fds[2];
    assert(!pipe2(fds, O_CLOEXEC));
    assert(owner.easyCastOffscreenTrial(fds[0], 0) == DUO_OWNER_UNAVAILABLE);
    assert(owner.easyCastOffscreenTrial(fds[0], 0, true) == DUO_OWNER_UNAVAILABLE);
    assert(owner.easyCastOffscreenTrial(-1, 0, true) == DUO_OWNER_UNAVAILABLE);
    assert(fcntl(fds[0], F_GETFD) == FD_CLOEXEC);
    assert(!close(fds[0]) && !close(fds[1]));
    puts("Patched Display::easyCastOffscreenTrial: three fail-closed cases on an unopened Display");
}
