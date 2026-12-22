// SPDX-License-Identifier: 0BSD
#include <pspkernel.h>
#include <pspctrl.h>
#include <pspdisplay.h>
#include <pspge.h>
#include "pattern.h"

PSP_MODULE_INFO("Duo PSP QA Witness", PSP_MODULE_USER, 1, 0);
PSP_MAIN_THREAD_ATTR(PSP_THREAD_ATTR_USER | PSP_THREAD_ATTR_VFPU);

static unsigned normalized(unsigned b)
{
    return ((b & PSP_CTRL_UP) ? UP : 0) | ((b & PSP_CTRL_RIGHT) ? RIGHT : 0)
         | ((b & PSP_CTRL_DOWN) ? DOWN : 0) | ((b & PSP_CTRL_LEFT) ? LEFT : 0)
         | ((b & PSP_CTRL_CROSS) ? CROSS : 0) | ((b & PSP_CTRL_CIRCLE) ? CIRCLE : 0);
}

int main(void)
{
    struct witness w = { .lx = 128, .ly = 128 };
    const unsigned fb_bytes = STRIDE * HEIGHT * sizeof(uint32_t);
    uintptr_t base = (uintptr_t)sceGeEdramGetAddr();
    int status = 0;
    if (!base || (unsigned)sceGeEdramGetSize() < 2u * fb_bytes ||
        sceDisplaySetMode(PSP_DISPLAY_MODE_LCD, WIDTH, HEIGHT) < 0 ||
        sceCtrlSetSamplingCycle(0) < 0 || sceCtrlSetSamplingMode(PSP_CTRL_MODE_ANALOG) < 0)
        status = 1;

    /* Uncached EDRAM pointer for CPU stores, ordinary address for display. */
    while (!status && w.frames < FRAME_LIMIT) {
        SceCtrlData ctrl = {0};
        if (sceCtrlPeekBufferPositive(&ctrl, 1) != 1) {
            status = 2;
            break;
        }
        const uintptr_t next = base + (w.frames & 1u) * fb_bytes;
        advance(&w, normalized(ctrl.Buttons), ctrl.Lx, ctrl.Ly);
        paint((uint32_t *)(next | UINT32_C(0x40000000)), &w);
        if (sceDisplaySetFrameBuf((void *)next, STRIDE, PSP_DISPLAY_PIXEL_FORMAT_8888,
                                 PSP_DISPLAY_SETBUF_NEXTVSYNC) < 0 ||
            sceDisplayWaitVblankStart() < 0)
            status = 3;
    }
    /* Start/Home/F are intentionally not guest commands; host exit is separate. */
    sceKernelExitGame();
    return status;
}
