/* SPDX-License-Identifier: MIT */
#include "fence_contract.h"
#include <assert.h>
#include <stdio.h>

struct fake { int attempts, rc, closed[32], imports[2], import_ok, out[2]; };
static int submit(void *cookie, const int input[2], int output[2])
{
    struct fake *f = cookie;
    ++f->attempts;
    assert(input[0] == 10 && input[1] == 11);
    output[0] = f->out[0];
    output[1] = f->out[1];
    return f->rc;
}
static void close_fake(void *cookie, int fd)
{
    struct fake *f = cookie;
    assert(fd >= 0 && fd < 32 && !f->closed[fd]);
    f->closed[fd] = 1;
}
static int import_fake(void *cookie, unsigned panel, int fd)
{
    struct fake *f = cookie;
    ++f->imports[panel];
    assert(fd == f->out[panel]);
    return f->import_ok;
}
int main(void)
{
    struct duo_fence_pair pair;
    struct fake f = {.rc = -1, .out = {12,12}};
    const struct duo_fence_ops ops = {
        .userdata = &f, .present = submit,
        .import_retirement = import_fake, .close_fd = close_fake
    };
    duo_fence_init(&pair);
    assert(!duo_take_ready(&pair, -1, 11));
    assert(!duo_take_ready(&pair, 11, 11));
    assert(duo_take_ready(&pair, 10, 11));
    assert(duo_present_ready(&pair, &ops) == DUO_SYNC_RETRY);
    assert(pair.ready[0] == 10 && pair.ready[1] == 11);
    assert(f.closed[12] && !f.closed[10] && !f.closed[11]);
    f.rc = 0; f.out[0] = 13; f.out[1] = 14;
    assert(duo_present_ready(&pair, &ops) == DUO_SYNC_ACCEPTED);
    assert(f.closed[10] && f.closed[11] && pair.retire[0] == 13 && pair.retire[1] == 14);
    assert(!duo_take_ready(&pair, 15, 16));
    assert(!duo_import_old(&pair, &ops, 0));
    assert(pair.retire[0] == 13 && !f.closed[13]);
    f.import_ok = 1;
    assert(duo_import_old(&pair, &ops, 0) && pair.retire[0] == -1);
    assert(!duo_import_old(&pair, &ops, 0));
    assert(!duo_take_ready(&pair, 15, 16));
    assert(duo_import_old(&pair, &ops, 1) && pair.retire[1] == -1);
    assert(f.imports[0] == 2 && f.imports[1] == 1 && !f.closed[14]);
    assert(duo_take_ready(&pair, 15, 16));

    duo_fence_init(&pair);
    f = (struct fake){.out = {12,-1}};
    assert(duo_take_ready(&pair, 10, 11));
    assert(duo_present_ready(&pair, &ops) == DUO_SYNC_QUARANTINED);
    assert(f.closed[10] && f.closed[11] && pair.retire[0] == 12);
    assert(!duo_import_old(&pair, &ops, 0) && !duo_take_ready(&pair, 15, 16));
    assert(duo_present_ready(&pair, &ops) == DUO_SYNC_QUARANTINED && f.attempts == 1);

    duo_fence_init(&pair);
    f = (struct fake){.out = {10,10}};
    assert(duo_take_ready(&pair, 10, 11));
    assert(duo_present_ready(&pair, &ops) == DUO_SYNC_QUARANTINED);
    assert(f.closed[10] && f.closed[11] && pair.retire[0] == -1 && pair.retire[1] == -1);
    puts("paired fence mock: retry retention, Vulkan consumption, no unsafe slot reuse or duplicate close verified");
    return 0;
}
