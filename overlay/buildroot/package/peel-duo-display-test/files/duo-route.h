/* SPDX-License-Identifier: MIT */
#ifndef DUO_ROUTE_H
#define DUO_ROUTE_H
#include <stdint.h>
#include <string.h>
static inline int duo_panel_role(const char *type,unsigned id) {
    if (id!=1 || !type) return -1;
    if (!strcmp(type,"DSI")) return 0;
    if (!strcmp(type,"DP")) return 1;
    return -1;
}
static inline int duo_route_pair(const uint32_t masks[2],const int current[2],
        const uint32_t *plane,int n,int chosen[2]) {
    if (n<2 || n>32) return 0;
    int best=-1;
    for(int a=0;a<n;a++) for(int b=0;b<n;b++) {
        if(a==b || !plane[a] || !plane[b] || plane[a]==plane[b] ||
            !(masks[0]&(UINT32_C(1)<<a)) || !(masks[1]&(UINT32_C(1)<<b))) continue;
        int score=(a==current[0])+(b==current[1]);
        if(score>best) { chosen[0]=a;chosen[1]=b;best=score; }
    }
    return best>=0;
}
struct duo_plane_candidate { uint32_t id, mask, attached; };
static inline int duo_route_all(const uint32_t masks[2],const int current[2],
        const uint32_t *crtcs,int n,const struct duo_plane_candidate *planes,unsigned count,
        int chosen[2],uint32_t plane_id[2]) {
    int best=-1;
    if(n<2 || n>32) return 0;
    for(int a=0;a<n;a++) for(int b=0;b<n;b++) {
        if(a==b || !(masks[0]&(UINT32_C(1)<<a)) || !(masks[1]&(UINT32_C(1)<<b))) continue;
        for(unsigned x=0;x<count;x++) for(unsigned y=0;y<count;y++) {
            const struct duo_plane_candidate *p=&planes[x],*q=&planes[y];
            if(!p->id || !q->id || p->id==q->id || !(p->mask&(UINT32_C(1)<<a)) || !(q->mask&(UINT32_C(1)<<b))) continue;
            int score=4*((a==current[0])+(b==current[1]))+
                2*((p->attached==crtcs[a])+(q->attached==crtcs[b]))+
                (!p->attached)+(!q->attached);
            if(score>best) { best=score; chosen[0]=a;chosen[1]=b;plane_id[0]=p->id;plane_id[1]=q->id; }
        }
    }
    return best>=0;
}
#endif