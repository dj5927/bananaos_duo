/* SPDX-License-Identifier: MIT */
#ifndef EASYCAST_DUO_OFFSCREEN_PAIR_H
#define EASYCAST_DUO_OFFSCREEN_PAIR_H
#include "offscreen_import.h"

/* Private diagnostic. Called only after qualification on an already-opened
 * render FD with the unique corresponding physical GPU. Does not close the
 * caller's FD or submit any GPU work. Both images are bound before cleanup. */
int duo_probe_offscreen_pair(int render_fd, VkPhysicalDevice physical, uint64_t modifier,
                             const char *const *extensions, uint32_t count);
#endif
