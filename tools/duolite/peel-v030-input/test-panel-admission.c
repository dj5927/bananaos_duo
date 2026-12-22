#include "duo-panel-admission.h"
#include <assert.h>
#include <stdio.h>
int main(void) {
    struct peel_duo_panel p[2]={{"DSI-1",3,40,7,1080,1920,270,0},{"DP-1",4,29,9,1280,960,0,1}};
    uint32_t fd_proof[]={29,3,40,7,9,4,44};
    assert(peel_duo_panel_admit(p,fd_proof,6));
    assert(!peel_duo_panel_admit(p,fd_proof,3)); /* old upper-only lease */
    assert(!peel_duo_panel_admit(p,fd_proof,7)); /* unexpected seat */
    p[1].crtc=p[0].crtc; assert(!peel_duo_panel_admit(p,fd_proof,6)); p[1].crtc=29;
    p[1].primary=p[0].primary; assert(!peel_duo_panel_admit(p,fd_proof,6)); p[1].primary=9;
    fd_proof[0]=fd_proof[1]; assert(!peel_duo_panel_admit(p,fd_proof,6)); fd_proof[0]=29;
    p[0].rotation=0; assert(!peel_duo_panel_admit(p,fd_proof,6)); p[0].rotation=270;
    p[1].height=1024; assert(!peel_duo_panel_admit(p,fd_proof,6)); p[1].height=960;
    p[0].lower_touch=1; assert(!peel_duo_panel_admit(p,fd_proof,6)); p[0].lower_touch=0;
    p[1].lower_touch=0; assert(!peel_duo_panel_admit(p,fd_proof,6)); p[1].lower_touch=1;
    p[0].name="DSI-2"; assert(!peel_duo_panel_admit(p,fd_proof,6));
    puts("PEEL030_PAIR_ADMISSION_OK cases=11 no_drm_open=1");
}
