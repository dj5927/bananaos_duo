/* SPDX-License-Identifier: MIT */
#include "active_panels.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>
static uint32_t crtcs[] = {81, 77}, connectors[] = {31, 20}, encoders[] = {44, 51};
static drmModeConnector cs[2];
static drmModeEncoder es[2];
static drmModeCrtc ps[2];
static drmModeRes res;
static unsigned int gets, frees;
static drmModeConnectorPtr connector(int fd,uint32_t id) {
    assert(fd==3);
    for(int i=0;i<2;i++) if(cs[i].connector_id==id) {gets++; return &cs[i];}
    return NULL;
}
static drmModeEncoderPtr encoder(int fd,uint32_t id) {
    assert(fd==3);
    for(int i=0;i<2;i++) if(es[i].encoder_id==id) {gets++; return &es[i];}
    return NULL;
}
static drmModeCrtcPtr crtc(int fd,uint32_t id) {
    assert(fd==3);
    for(int i=0;i<2;i++) if(ps[i].crtc_id==id) {gets++; return &ps[i];}
    return NULL;
}
static void fc(drmModeConnectorPtr p) {assert(p); frees++;}
static void fe(drmModeEncoderPtr p) {assert(p); frees++;}
static void fp(drmModeCrtcPtr p) {assert(p); frees++;}
static const struct duo_panel_ops ops={connector,encoder,crtc,fc,fe,fp};
static void reset(void) {
    memset(cs,0,sizeof(cs)); memset(es,0,sizeof(es)); memset(ps,0,sizeof(ps));
    res=(drmModeRes){.count_crtcs=2,.crtcs=crtcs,.count_connectors=2,.connectors=connectors};
    for(int i=0;i<2;i++) {
        cs[i]=(drmModeConnector){.connector_id=connectors[i],
            .connector_type=i?DRM_MODE_CONNECTOR_DisplayPort:DRM_MODE_CONNECTOR_DSI,
            .connector_type_id=1,.encoder_id=encoders[i],.count_encoders=1,
            .encoders=&encoders[i],.connection=DRM_MODE_CONNECTED};
        es[i]=(drmModeEncoder){.encoder_id=encoders[i],.crtc_id=crtcs[1-i],
            .possible_crtcs=(uint32_t)(1u<<(1-i))};
        ps[i].crtc_id=es[i].crtc_id; ps[i].mode_valid=1;
        ps[i].mode.hdisplay=i?1280:1080; ps[i].mode.vdisplay=i?960:1920;
    }
    gets=frees=0;
}
static void check(uint32_t top,uint32_t bottom,int expected) {
    assert(duo_active_panels(3,&res,top,bottom,&ops)==expected);
    assert(gets==frees);
}
int main(void) {
    reset(); check(77,81,1);
    reset(); es[0].possible_crtcs=es[1].possible_crtcs=3; check(81,77,0);
    reset(); cs[1].connector_type=DRM_MODE_CONNECTOR_DSI; check(77,81,0);
    reset(); cs[1].connection=DRM_MODE_DISCONNECTED; check(77,81,0);
    reset(); cs[1].connector_type_id=2; check(77,81,0);
    reset(); cs[0].encoder_id=0; check(77,81,0);
    reset(); cs[1].encoders=&encoders[0]; check(77,81,0);
    reset(); es[0].possible_crtcs=1; check(77,81,0);
    reset(); es[0].crtc_id=81; check(77,81,0);
    reset(); ps[1].mode_valid=0; check(77,81,0);
    reset(); ps[0].mode.hdisplay=1920; ps[0].mode.vdisplay=1080; check(77,81,0);
    reset(); res.count_crtcs=33; check(77,81,0);
    reset(); check(77,77,0);
    reset(); check(77,91,0);
    reset(); cs[0].connector_id=9; check(77,81,0);
    reset(); es[1].encoder_id=9; check(77,81,0);
    reset(); ps[1].crtc_id=9; check(77,81,0);
    puts("EasyCast: 17 active-panel route fixtures passed (read-only mock)");
    return 0;
}
