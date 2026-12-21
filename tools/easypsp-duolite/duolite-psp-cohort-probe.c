// SPDX-License-Identifier: GPL-2.0-or-later
#define _GNU_SOURCE
#include <stdbool.h>
#include <stdint.h>
#include <inttypes.h>
#include <stdio.h>
#include <string.h>
#include <fcntl.h>
#include <unistd.h>
#include <sys/stat.h>
#include <sys/sysmacros.h>
#include <drm_fourcc.h>
#include <xf86drm.h>
#include <xf86drmMode.h>
#include <vulkan/vulkan.h>

enum { CAP=256 };
static bool fits(size_t n,uint32_t off,uint32_t count,size_t len) {
    return off<=n && count<=(n-off)/len;
}
static int modifier(const void *buf,size_t n,uint32_t fourcc) {
    struct drm_format_modifier_blob b;
    if(!buf || n<sizeof(b) || n>65536) return -1;
    memcpy(&b,buf,sizeof(b));
    if(b.version!=1 || b.flags || b.formats_offset<sizeof(b) || b.modifiers_offset<sizeof(b) ||
       b.count_formats>1024 || b.count_modifiers>1024 ||
       !fits(n,b.formats_offset,b.count_formats,4) ||
       !fits(n,b.modifiers_offset,b.count_modifiers,sizeof(struct drm_format_modifier)) ||
       (b.count_formats && b.count_modifiers &&
       b.formats_offset < b.modifiers_offset+b.count_modifiers*sizeof(struct drm_format_modifier) &&
       b.modifiers_offset < b.formats_offset+b.count_formats*4)) return -1;
    const unsigned char *p=buf;
    int matched=0;
    for(uint32_t i=0;i<b.count_modifiers;i++) {
        struct drm_format_modifier m;
        memcpy(&m,p+b.modifiers_offset+i*sizeof(m),sizeof(m));
        if(m.pad || m.offset>b.count_formats ||
           (b.count_formats-m.offset<64 && (m.formats>>(b.count_formats-m.offset)))) return -1;
        if(m.modifier!=DRM_FORMAT_MOD_LINEAR) continue;
        for(uint32_t k=0;k<64 && k<b.count_formats-m.offset;k++) {
            uint32_t f;
            memcpy(&f,p+b.formats_offset+4*(m.offset+k),4);
            if(f==fourcc && ((m.formats>>k)&1)) matched=1;
        }
    }
    return matched;
}
static bool cap(int fd,uint64_t code,uint64_t bits) {
    uint64_t v=0;
    return !drmGetCap(fd,code,&v)&&(v&bits)==bits;
}
static int plane(int fd,uint32_t id,bool *rot270,uint64_t *current,uint32_t fourcc) {
    drmModeObjectPropertiesPtr props=drmModeObjectGetProperties(fd,id,DRM_MODE_OBJECT_PLANE);
    if(!props) return 0;
    bool primary=false, can270=false; uint64_t current_rotation=0; uint32_t blob=0;
    if(props->count_props<=CAP) for(uint32_t j=0;j<props->count_props;j++) {
        drmModePropertyPtr p=drmModeGetProperty(fd,props->props[j]);
        if(!p) continue;
        uint64_t value=props->prop_values[j];
        if(!strcmp(p->name,"type") && value==DRM_PLANE_TYPE_PRIMARY) primary=true;
        if(!strcmp(p->name,"IN_FORMATS") && (p->flags&DRM_MODE_PROP_BLOB) && value<=UINT32_MAX) blob=(uint32_t)value;
        if(!strcmp(p->name,"rotation") && (p->flags&DRM_MODE_PROP_BITMASK) &&
           p->count_enums>0 && p->count_enums<=CAP) {
            current_rotation=value;
            for(int k=0;k<p->count_enums;k++)
                if(p->enums[k].value<64 && (UINT64_C(1)<<p->enums[k].value)==DRM_MODE_ROTATE_270 &&
                   !strcmp(p->enums[k].name,"rotate-270")) can270=true;
        }
        drmModeFreeProperty(p);
    }
    drmModeFreeObjectProperties(props);
    if(!primary || !blob) return 0;
    drmModePropertyBlobPtr data=drmModeGetPropertyBlob(fd,blob);
    if(!data) return 0;
    int yes=modifier(data->data,data->length,fourcc);
    drmModeFreePropertyBlob(data);
    if(yes==1) { *rot270=can270; *current=current_rotation; }
    return yes==1;
}
struct panel_info { uint32_t w,h,crtc,plane; uint64_t current; bool rot270; };
static bool pair_ok(struct panel_info top,struct panel_info bottom) {
    return top.crtc && bottom.crtc && top.crtc!=bottom.crtc &&
       top.plane && bottom.plane && top.plane!=bottom.plane &&
       top.w==1080 && top.h==1920 && bottom.w==1280 && bottom.h==960 &&
       top.rot270 && bottom.current==DRM_MODE_ROTATE_0;
}
static bool kms(int fd,const char *panel,struct panel_info *info) {
    const bool upper=!strcmp(panel,"DSI-1");
    uint32_t *w=&info->w,*h=&info->h;
    drmVersionPtr v=drmGetVersion(fd);
    bool msm=v && v->name_len==3 && !memcmp(v->name,"msm",3);
    if(v) drmFreeVersion(v);
    if(!msm || !cap(fd,DRM_CAP_DUMB_BUFFER,1) || !cap(fd,DRM_CAP_PRIME,DRM_PRIME_CAP_EXPORT) ||
       !cap(fd,DRM_CAP_ADDFB2_MODIFIERS,1) || drmSetClientCap(fd,DRM_CLIENT_CAP_UNIVERSAL_PLANES,1)) return false;
    drmModeResPtr rs=drmModeGetResources(fd);
    if(!rs) return false;
    unsigned count=0; uint32_t mask=0;
    if(rs->count_connectors<=CAP && rs->count_crtcs>0 && rs->count_crtcs<=32) {
        for(int j=0;j<rs->count_connectors;j++) {
            drmModeConnectorPtr c=drmModeGetConnectorCurrent(fd,rs->connectors[j]);
            if(!c) continue;
            unsigned want=!strcmp(panel,"DSI-1") ? DRM_MODE_CONNECTOR_DSI : DRM_MODE_CONNECTOR_DisplayPort;
            if(c->connector_type==want && c->connector_type_id==1 &&
               c->connection==DRM_MODE_CONNECTED && c->count_modes>0 && c->encoder_id) {
                drmModeEncoderPtr e=drmModeGetEncoder(fd,c->encoder_id);
                if(e) {
                    for(int k=0;k<rs->count_crtcs;k++) if(e->crtc_id==rs->crtcs[k]) {
                        drmModeCrtcPtr cr=drmModeGetCrtc(fd,e->crtc_id);
                        if(cr && cr->mode_valid) {
                            *w=cr->mode.hdisplay; *h=cr->mode.vdisplay; info->crtc=e->crtc_id;
                            count++; mask=UINT32_C(1)<<k;
                        }
                        if(cr) drmModeFreeCrtc(cr);
                    }
                    drmModeFreeEncoder(e);
                }
            }
            drmModeFreeConnector(c);
        }
    }
    drmModeFreeResources(rs);
    if(count!=1 || !*w || !*h || *w>8192 || *h>8192) return false;
    drmModePlaneResPtr ps=drmModeGetPlaneResources(fd);
    if(!ps) return false;
    bool ready=false;
    if(ps->count_planes<=CAP) for(uint32_t i=0;i<ps->count_planes;i++) {
        drmModePlanePtr p=drmModeGetPlane(fd,ps->planes[i]);
        if(p) {
            bool rot270=false; uint64_t current=0;
            if((p->possible_crtcs&mask) && p->crtc_id==info->crtc &&
               plane(fd,p->plane_id,&rot270,&current,upper?DRM_FORMAT_ABGR8888:DRM_FORMAT_XRGB8888)) {
                if(!ready) { info->plane=p->plane_id; info->rot270=rot270; info->current=current; }
                else { drmModeFreePlane(p); drmModeFreePlaneResources(ps); return false; }
                ready=true;
            }
            drmModeFreePlane(p);
        }
    }
    drmModeFreePlaneResources(ps);
    return ready;
}
static bool gpu(VkPhysicalDevice g,dev_t render,uint32_t w,uint32_t h) {
    const char *names[]={VK_EXT_PHYSICAL_DEVICE_DRM_EXTENSION_NAME,
       VK_EXT_IMAGE_DRM_FORMAT_MODIFIER_EXTENSION_NAME,VK_EXT_EXTERNAL_MEMORY_DMA_BUF_EXTENSION_NAME,
       VK_KHR_EXTERNAL_MEMORY_FD_EXTENSION_NAME,VK_EXT_QUEUE_FAMILY_FOREIGN_EXTENSION_NAME};
    VkExtensionProperties e[CAP]; uint32_t n=CAP;
    if(vkEnumerateDeviceExtensionProperties(g,NULL,&n,e)!=VK_SUCCESS) return false;
    for(unsigned i=0;i<sizeof(names)/sizeof(*names);i++) {
        bool found=false;
        for(uint32_t j=0;j<n;j++) if(!strcmp(e[j].extensionName,names[i])) found=true;
        if(!found) return false;
    }
    VkPhysicalDeviceDrmPropertiesEXT d={.sType=VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_DRM_PROPERTIES_EXT};
    VkPhysicalDeviceProperties2 p={.sType=VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_PROPERTIES_2,.pNext=&d};
    vkGetPhysicalDeviceProperties2(g,&p);
    if(p.properties.vendorID!=0x5143 || !d.hasRender ||
       d.renderMajor!=(int64_t)major(render) || d.renderMinor!=(int64_t)minor(render)) return false;
    VkDrmFormatModifierPropertiesEXT props[CAP];
    VkDrmFormatModifierPropertiesListEXT modifiers={.sType=VK_STRUCTURE_TYPE_DRM_FORMAT_MODIFIER_PROPERTIES_LIST_EXT};
    VkFormatProperties2 fp={.sType=VK_STRUCTURE_TYPE_FORMAT_PROPERTIES_2,.pNext=&modifiers};
    vkGetPhysicalDeviceFormatProperties2(g,VK_FORMAT_R8G8B8A8_UNORM,&fp);
    if(!modifiers.drmFormatModifierCount || modifiers.drmFormatModifierCount>CAP) return false;
    modifiers.pDrmFormatModifierProperties=props;
    vkGetPhysicalDeviceFormatProperties2(g,VK_FORMAT_R8G8B8A8_UNORM,&fp);
    const VkFormatFeatureFlags want=VK_FORMAT_FEATURE_COLOR_ATTACHMENT_BIT|
       VK_FORMAT_FEATURE_TRANSFER_SRC_BIT|VK_FORMAT_FEATURE_TRANSFER_DST_BIT;
    bool linear=false;
    for(uint32_t i=0;i<modifiers.drmFormatModifierCount;i++)
        if(props[i].drmFormatModifier==DRM_FORMAT_MOD_LINEAR &&
           props[i].drmFormatModifierPlaneCount==1 && (props[i].drmFormatModifierTilingFeatures&want)==want) linear=true;
    if(!linear) return false;
    VkPhysicalDeviceImageDrmFormatModifierInfoEXT m={
       .sType=VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_IMAGE_DRM_FORMAT_MODIFIER_INFO_EXT,
       .drmFormatModifier=DRM_FORMAT_MOD_LINEAR,.sharingMode=VK_SHARING_MODE_EXCLUSIVE};
    VkPhysicalDeviceExternalImageFormatInfo ex={.sType=VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_EXTERNAL_IMAGE_FORMAT_INFO,
       .pNext=&m,.handleType=VK_EXTERNAL_MEMORY_HANDLE_TYPE_DMA_BUF_BIT_EXT};
    VkPhysicalDeviceImageFormatInfo2 in={.sType=VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_IMAGE_FORMAT_INFO_2,
       .pNext=&ex,.format=VK_FORMAT_R8G8B8A8_UNORM,.type=VK_IMAGE_TYPE_2D,.tiling=VK_IMAGE_TILING_DRM_FORMAT_MODIFIER_EXT,
       .usage=VK_IMAGE_USAGE_COLOR_ATTACHMENT_BIT|VK_IMAGE_USAGE_TRANSFER_SRC_BIT|VK_IMAGE_USAGE_TRANSFER_DST_BIT};
    VkExternalImageFormatProperties x={.sType=VK_STRUCTURE_TYPE_EXTERNAL_IMAGE_FORMAT_PROPERTIES};
    VkImageFormatProperties2 o={.sType=VK_STRUCTURE_TYPE_IMAGE_FORMAT_PROPERTIES_2,.pNext=&x};
    return vkGetPhysicalDeviceImageFormatProperties2(g,&in,&o)==VK_SUCCESS &&
       (x.externalMemoryProperties.externalMemoryFeatures&VK_EXTERNAL_MEMORY_FEATURE_IMPORTABLE_BIT) &&
       (x.externalMemoryProperties.compatibleHandleTypes&VK_EXTERNAL_MEMORY_HANDLE_TYPE_DMA_BUF_BIT_EXT) &&
       (o.imageFormatProperties.sampleCounts&VK_SAMPLE_COUNT_1_BIT) &&
       o.imageFormatProperties.maxExtent.width>=w && o.imageFormatProperties.maxExtent.height>=h;
}
static bool vkprobe(dev_t render,uint32_t w,uint32_t h) {
    VkApplicationInfo a={.sType=VK_STRUCTURE_TYPE_APPLICATION_INFO,.apiVersion=VK_API_VERSION_1_1,
                         .pApplicationName="Duo Lite PSP capability probe"};
    VkInstanceCreateInfo c={.sType=VK_STRUCTURE_TYPE_INSTANCE_CREATE_INFO,.pApplicationInfo=&a};
    VkInstance i;
    if(vkCreateInstance(&c,NULL,&i)!=VK_SUCCESS) return false;
    VkPhysicalDevice g[16]; uint32_t n=16; bool yes=false;
    if(vkEnumeratePhysicalDevices(i,&n,g)==VK_SUCCESS)
        for(uint32_t j=0;j<n;j++) if(gpu(g[j],render,w,h)) yes=true;
    vkDestroyInstance(i,NULL);
    return yes;
}
static bool node(const char *path,const char *prefix,struct stat *s) {
    size_t n=strlen(prefix);
    if(strncmp(path,prefix,n)) return false;
    size_t d=strspn(path+n,"0123456789");
    return d>0 && d<=3 && !path[n+d] && !lstat(path,s) && S_ISCHR(s->st_mode) && major(s->st_rdev)==226;
}
static int selftest(void) {
    struct {struct drm_format_modifier_blob h; uint32_t f[2]; struct drm_format_modifier m;} b={
        .h={.version=1,.count_formats=2,.formats_offset=24,.count_modifiers=1,.modifiers_offset=32},
        .f={DRM_FORMAT_XRGB8888,DRM_FORMAT_ABGR8888},.m={.formats=2}};
    if(modifier(&b,sizeof(b),DRM_FORMAT_ABGR8888)!=1 || modifier(&b,sizeof(b)-1,DRM_FORMAT_ABGR8888)!=-1) return 1;
    b.m.formats=1; if(modifier(&b,sizeof(b),DRM_FORMAT_ABGR8888)!=0 || modifier(&b,sizeof(b),DRM_FORMAT_XRGB8888)!=1) return 1;
    b.m.formats=4; if(modifier(&b,sizeof(b),DRM_FORMAT_ABGR8888)!=-1) return 1;
    struct panel_info a={1080,1920,11,33,DRM_MODE_ROTATE_0,true},
                      z={1280,960,22,44,DRM_MODE_ROTATE_0,false};
    if(!pair_ok(a,z)) return 1;
    a.rot270=false; if(pair_ok(a,z)) return 1; a.rot270=true;
    z.current=DRM_MODE_ROTATE_180; if(pair_ok(a,z)) return 1; z.current=DRM_MODE_ROTATE_0;
    z.crtc=11; if(pair_ok(a,z)) return 1; z.crtc=22;
    z.plane=33; if(pair_ok(a,z)) return 1; z.plane=44;
    if(pair_ok(z,a)) return 1;
    puts("PASS dual-cohort topology/format fixture (not hardware)");
    return 0;
}
int main(int argc,char **argv) {
    if(argc==2 && !strcmp(argv[1],"--self-test")) return selftest();
    if(argc!=4 || strcmp(argv[1],"--probe-only")) return 2;
    struct stat card,render,opened;
    if(!node(argv[2],"/dev/dri/card",&card) || minor(card.st_rdev)>=64 ||
       !node(argv[3],"/dev/dri/renderD",&render) || minor(render.st_rdev)<128) {
       puts("candidate=no reason=missing-drm-nodes fallback=ppsspp-libretro"); return 3;
    }
    // Only getter ioctls and per-descriptor enumeration capability are used. No lease or modeset.
    int fd=open(argv[2],O_RDONLY|O_CLOEXEC|O_NOFOLLOW);
    struct panel_info top={0},bottom={0};
    bool opened_ok=fd>=0 && !fstat(fd,&opened) && opened.st_rdev==card.st_rdev && S_ISCHR(opened.st_mode);
    bool u=opened_ok && kms(fd,"DSI-1",&top);
    bool l=opened_ok && kms(fd,"DP-1",&bottom);
    if(fd>=0) close(fd);
    bool imp=u && vkprobe(render.st_rdev,top.w,top.h);
    printf("connector=DSI-1 mode=%ux%u crtc=%u plane=%u current_rotation_mask=%" PRIu64 " rot270=%s linear_abgr=%s vulkan_import=%s\n",
           top.w,top.h,top.crtc,top.plane,top.current,top.rot270?"advertised":"not-confirmed",
           u?"advertised":"not-confirmed",imp?"advertised-only":"not-confirmed");
    printf("connector=DP-1 mode=%ux%u crtc=%u plane=%u current_rotation_mask=%" PRIu64 " linear_xrgb=%s vulkan_import=not-requested cpu_canvas=required\n",
           bottom.w,bottom.h,bottom.crtc,bottom.plane,bottom.current,l?"advertised":"not-confirmed");
    bool eligible=u && l && imp && pair_ok(top,bottom);
    printf("cohort=%s lease=not-requested scanout=unverified touch=untested fallback=ppsspp-libretro\n",
           eligible?"advertised-only":"not-confirmed");
    return eligible?0:4;
}
