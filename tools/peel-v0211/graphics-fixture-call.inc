    bufs[0].tex=tex[0]; top_panel[0].tex=tex[1]; duo_lower_panel[0].tex=tex[2];
    for (unsigned i=0;i<2;i++) {
        scr[i].mode.hdisplay=w[i]; scr[i].mode.vdisplay=h[i]; duo_rows[i]=flip[i];
        scr[i].plane=i+1; scr[i].crtc=7+i; scr[i].p_crtc=1;
        scr[i].p_sx=2; scr[i].p_sy=3; scr[i].p_sw=4; scr[i].p_sh=5;
        scr[i].p_cx=6; scr[i].p_cy=7; scr[i].p_cw=8; scr[i].p_ch=9; scr[i].p_rot=10; scr[i].rot_0=1;
    }
    drmModeAtomicReq atomic={0};
    duo_plane(&atomic,0,0,0,w[0],h[0]); duo_plane(&atomic,1,0,0,w[1],h[1]);
    for (unsigned i=0;i<2;i++) {
        CHECK(atomic.prop[i][1]==scr[i].crtc && atomic.prop[i][10]==1);
        CHECK(atomic.prop[i][4]==((uint64_t)w[i]<<16));
        CHECK(atomic.prop[i][5]==((uint64_t)h[i]<<16));
        CHECK(atomic.prop[i][8]==(uint64_t)w[i] && atomic.prop[i][9]==(uint64_t)h[i]);
    }
    compose_duo(0);
    CHECK(panel_fit[0]==FIT_ASPECT);
