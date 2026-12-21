// SPDX-License-Identifier: GPL-3.0-or-later
#include <stdio.h>
#include <string.h>
/* Separate non-LTO object: compiler must keep the full frontend linkage,
 * but this private executable can never enter its normal main body. */
int peel_duolite_link_gate(int argc, char **argv) {
    if (argc==2 && strcmp(argv[1],"--duolite-front-link-proof")==0) {
        puts("PEEL0211_DUO_FRONT_LINK_OK original_entry=disabled physical_adreno=not_tested");
        return 0;
    }
    fputs("PEEL0211_DUO_FRONT_LINK_DENIED no_game_or_device_entry\n",stderr);
    return 64;
}
