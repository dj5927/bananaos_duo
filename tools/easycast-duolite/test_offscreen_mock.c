/* SPDX-License-Identifier: MIT */
/* Linker-isolated Vulkan/GBM/DRM mock. No real device, driver, image or FD. */
#define _DEFAULT_SOURCE
#define _LARGEFILE64_SOURCE
#include "offscreen_import.h"
#include "shared_format.h"
#include <assert.h>
#include <fcntl.h>
#include <stdio.h>
#include <string.h>
#include <sys/stat.h>
#include <sys/sysmacros.h>
#include <unistd.h>
#include <xf86drm.h>

#define GBM ((struct gbm_device *)(uintptr_t)0x8100)
#define BO ((struct gbm_bo *)(uintptr_t)0x8200)
#define PHYSICAL ((VkPhysicalDevice)(uintptr_t)0x8300)
#define DEVICE ((VkDevice)(uintptr_t)0x8400)
#define IMAGE ((VkImage)(uintptr_t)0x8500)
#define MEMORY ((VkDeviceMemory)(uintptr_t)0x8600)
#define STRIDE 4352u
#define OFFSET 0u
#define TOTAL ((off64_t)(STRIDE*1920u))
#define MODIFIER 17u
#define DRM_FD 39
#define DMA_FD 42

static int queried, started, query_mode, dmajor;
static int dminor, wrong_plane, fail_image, fail_allocation, fail_bind;
static int bo_count, image_count, memory_count, user_closes, driver_consumes;

int __wrap_fstat64(int fd, struct stat64 *st)
{
    assert(fd == DRM_FD);
    memset(st,0,sizeof(*st));
    st->st_mode = S_IFCHR;
    st->st_rdev = makedev(226,128);
    return 0;
}
int __wrap_fcntl64(int fd,int cmd,...)
{
    assert(fd == DMA_FD && cmd == F_GETFD);
    return FD_CLOEXEC;
}
off64_t __wrap_lseek64(int fd,off64_t offset,int whence)
{
    assert(fd == DMA_FD && offset == 0 && (whence == SEEK_END || whence == SEEK_SET));
    return whence == SEEK_END ? TOTAL : 0;
}
int __wrap_close(int fd)
{
    assert(fd == DMA_FD && !user_closes && !driver_consumes);
    ++user_closes;
    return 0;
}
int gbm_device_get_fd(struct gbm_device *gbm)
{
    assert(gbm == GBM);
    return DRM_FD;
}
int drmGetNodeTypeFromFd(int fd)
{
    assert(fd == DRM_FD);
    return DRM_NODE_RENDER;
}
drmVersionPtr drmGetVersion(int fd)
{
    assert(fd == DRM_FD);
    static drmVersion version = {.name = "msm"};
    return &version;
}
void drmFreeVersion(drmVersionPtr version)
{
    assert(version && strcmp(version->name,"msm")==0);
}
void vkGetPhysicalDeviceProperties2(VkPhysicalDevice physical, VkPhysicalDeviceProperties2 *props)
{
    assert(physical == PHYSICAL);
    VkPhysicalDeviceDrmPropertiesEXT *drm = props->pNext;
    assert(drm && drm->sType == VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_DRM_PROPERTIES_EXT);
    props->properties.apiVersion = VK_API_VERSION_1_1;
    drm->hasRender=VK_TRUE;
    drm->renderMajor = dmajor;
    drm->renderMinor = dminor;
}
VkResult vkGetPhysicalDeviceImageFormatProperties2(VkPhysicalDevice physical,
    const VkPhysicalDeviceImageFormatInfo2 *p, VkImageFormatProperties2 *props)
{
    assert(physical == PHYSICAL && p->format == VK_FORMAT_R8G8B8A8_UNORM &&
           p->type == VK_IMAGE_TYPE_2D && !p->flags &&
           p->tiling == VK_IMAGE_TILING_DRM_FORMAT_MODIFIER_EXT &&
           p->usage == (VK_IMAGE_USAGE_COLOR_ATTACHMENT_BIT|VK_IMAGE_USAGE_TRANSFER_DST_BIT));
    const VkPhysicalDeviceExternalImageFormatInfo *external = p->pNext;
    assert(external && external->sType == VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_EXTERNAL_IMAGE_FORMAT_INFO &&
           external->handleType == VK_EXTERNAL_MEMORY_HANDLE_TYPE_DMA_BUF_BIT_EXT);
    const VkPhysicalDeviceImageDrmFormatModifierInfoEXT *mod = external->pNext;
    assert(mod && mod->sType == VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_IMAGE_DRM_FORMAT_MODIFIER_INFO_EXT &&
           mod->drmFormatModifier == MODIFIER && mod->sharingMode == VK_SHARING_MODE_EXCLUSIVE);
    VkExternalImageFormatProperties *x = props->pNext;
    assert(x && x->sType == VK_STRUCTURE_TYPE_EXTERNAL_IMAGE_FORMAT_PROPERTIES);
    ++queried;
    if (query_mode == 1) return VK_ERROR_FORMAT_NOT_SUPPORTED;
    props->imageFormatProperties = (VkImageFormatProperties){
        .maxExtent = {1280,query_mode == 4 ? 1919 : 1920,1},
        .maxMipLevels = 1, .maxArrayLayers = 1,
        .sampleCounts = query_mode == 5 ? VK_SAMPLE_COUNT_2_BIT : VK_SAMPLE_COUNT_1_BIT
    };
    x->externalMemoryProperties = (VkExternalMemoryProperties){
        .compatibleHandleTypes = query_mode == 2 ? VK_EXTERNAL_MEMORY_HANDLE_TYPE_OPAQUE_FD_BIT : external->handleType,
        .externalMemoryFeatures = query_mode == 3 ? VK_EXTERNAL_MEMORY_FEATURE_EXPORTABLE_BIT :
            VK_EXTERNAL_MEMORY_FEATURE_IMPORTABLE_BIT | VK_EXTERNAL_MEMORY_FEATURE_DEDICATED_ONLY_BIT,
    };
    return VK_SUCCESS;
}
struct gbm_bo *gbm_bo_create_with_modifiers2(struct gbm_device *gbm,
    uint32_t width,uint32_t height,uint32_t format,const uint64_t *mods,
    const unsigned count,uint32_t flags)
{
    assert(gbm == GBM && width==1080 && height==1920 && format==DUO_FOURCC &&
           count==1 && mods[0]==MODIFIER &&
           flags==(GBM_BO_USE_SCANOUT|GBM_BO_USE_RENDERING));
    ++bo_count;
    ++started;
    return BO;
}
uint32_t gbm_bo_get_format(struct gbm_bo *bo) { assert(bo==BO); return DUO_FOURCC; }
uint64_t gbm_bo_get_modifier(struct gbm_bo *bo) { assert(bo==BO); return MODIFIER; }
uint32_t gbm_bo_get_width(struct gbm_bo *bo) { assert(bo==BO); return 1080; }
uint32_t gbm_bo_get_height(struct gbm_bo *bo) { assert(bo==BO); return 1920; }
int gbm_bo_get_plane_count(struct gbm_bo *bo) { assert(bo==BO); return wrong_plane?2:1; }
uint32_t gbm_bo_get_stride_for_plane(struct gbm_bo *bo,int plane)
{ assert(bo==BO && plane==0); return STRIDE; }
uint32_t gbm_bo_get_offset(struct gbm_bo *bo,int plane) { assert(bo==BO && plane==0); return OFFSET; }
int gbm_bo_get_fd_for_plane(struct gbm_bo *bo,int plane) { assert(bo==BO && plane==0); return DMA_FD; }
void gbm_bo_destroy(struct gbm_bo *bo)
{
    assert(bo==BO && bo_count==1 && !image_count && !memory_count);
    --bo_count;
}
VkResult vkCreateImage(VkDevice d,const VkImageCreateInfo *p,const VkAllocationCallbacks *a,VkImage *image)
{
    const VkExternalMemoryImageCreateInfo *external = p->pNext;
    const VkImageDrmFormatModifierExplicitCreateInfoEXT *layout = external->pNext;
    assert(d==DEVICE && !a && external->handleTypes==VK_EXTERNAL_MEMORY_HANDLE_TYPE_DMA_BUF_BIT_EXT &&
        layout->drmFormatModifier==MODIFIER && layout->drmFormatModifierPlaneCount==1 &&
        layout->pPlaneLayouts[0].rowPitch==STRIDE && layout->pPlaneLayouts[0].offset==OFFSET &&
        !layout->pPlaneLayouts[0].size && p->extent.width==1080 && p->extent.height==1920 &&
        p->format==VK_FORMAT_R8G8B8A8_UNORM && p->initialLayout==VK_IMAGE_LAYOUT_UNDEFINED);
    /* Even if an implementation writes a handle on error it is not owned. */
    *image=IMAGE;
    if (fail_image)
        return VK_ERROR_OUT_OF_DEVICE_MEMORY;
    ++image_count;
    return VK_SUCCESS;
}
void vkDestroyImage(VkDevice d,VkImage image,const VkAllocationCallbacks *a)
{
    assert(d==DEVICE && image==IMAGE && !a && image_count==1);
    --image_count;
}
void vkGetImageMemoryRequirements(VkDevice d,VkImage image,VkMemoryRequirements *req)
{
    assert(d==DEVICE && image==IMAGE);
    *req=(VkMemoryRequirements){.size=TOTAL,.alignment=4096,.memoryTypeBits=6};
}
static VkResult get_fd_props(VkDevice d,VkExternalMemoryHandleTypeFlagBits type,int fd,
                             VkMemoryFdPropertiesKHR *p)
{
    assert(d==DEVICE && type==VK_EXTERNAL_MEMORY_HANDLE_TYPE_DMA_BUF_BIT_EXT && fd==DMA_FD);
    p->memoryTypeBits=2;
    return VK_SUCCESS;
}
PFN_vkVoidFunction vkGetDeviceProcAddr(VkDevice d,const char *n)
{
    assert(d==DEVICE && strcmp(n,"vkGetMemoryFdPropertiesKHR")==0);
    return (PFN_vkVoidFunction)get_fd_props;
}
void vkGetPhysicalDeviceMemoryProperties(VkPhysicalDevice p,VkPhysicalDeviceMemoryProperties *types)
{
    assert(p==PHYSICAL);
    *types=(VkPhysicalDeviceMemoryProperties){.memoryTypeCount=3,.memoryTypes={
        {VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT,0},{VK_MEMORY_PROPERTY_DEVICE_LOCAL_BIT,0},
        {VK_MEMORY_PROPERTY_PROTECTED_BIT,0}
    }};
}
VkResult vkAllocateMemory(VkDevice d,const VkMemoryAllocateInfo *m,
                            const VkAllocationCallbacks *a,VkDeviceMemory *memory)
{
    const VkImportMemoryFdInfoKHR *fd=m->pNext;
    const VkMemoryDedicatedAllocateInfo *dedicated=fd->pNext;
    assert(d==DEVICE && !a && m->allocationSize==TOTAL && m->memoryTypeIndex==1 &&
        fd->fd==DMA_FD && fd->handleType==VK_EXTERNAL_MEMORY_HANDLE_TYPE_DMA_BUF_BIT_EXT &&
        dedicated->image==IMAGE && !dedicated->buffer);
    *memory=MEMORY;
    if (fail_allocation)
        return VK_ERROR_OUT_OF_DEVICE_MEMORY;
    ++memory_count;
    ++driver_consumes;
    return VK_SUCCESS;
}
VkResult vkBindImageMemory(VkDevice d,VkImage i,VkDeviceMemory m,VkDeviceSize offset)
{
    assert(d==DEVICE && i==IMAGE && m==MEMORY && offset==0);
    return fail_bind ? VK_ERROR_OUT_OF_DEVICE_MEMORY : VK_SUCCESS;
}
void vkFreeMemory(VkDevice d,VkDeviceMemory m,const VkAllocationCallbacks *a)
{
    assert(d==DEVICE && m==MEMORY && !a && !image_count && memory_count==1);
    --memory_count;
}
static void expect(enum duo_import_status status,int uc,int dc)
{
    struct duo_imported_buffer result={0};
    user_closes=driver_consumes=queried=started=0;
    assert(duo_try_offscreen_import(GBM,PHYSICAL,DEVICE,1080,1920,MODIFIER,&result)==status);
    if (status==DUO_IMPORT_OK) {
        assert(result.bo==BO && result.image==IMAGE && result.memory==MEMORY);
        assert(bo_count==1 && image_count==1 && memory_count==1);
        duo_release_unused_import(DEVICE,&result);
    }
    assert(!result.bo && !result.image && !result.memory);
    assert(!bo_count && !image_count && !memory_count);
    assert(user_closes==uc && driver_consumes==dc);
    assert(queried == (status != DUO_IMPORT_SAME_RENDER_DEVICE));
    assert(started == (status != DUO_IMPORT_SAME_RENDER_DEVICE &&
                       status != DUO_IMPORT_UNSUPPORTED_VK_TUPLE));
}
int main(void)
{
    dmajor=225; dminor=128; expect(DUO_IMPORT_SAME_RENDER_DEVICE,0,0);
    dmajor=226; dminor=129; expect(DUO_IMPORT_SAME_RENDER_DEVICE,0,0);
    dminor=128;
    for(query_mode=1; query_mode<=5; ++query_mode)
        expect(DUO_IMPORT_UNSUPPORTED_VK_TUPLE,0,0);
    query_mode=0; wrong_plane=1; expect(DUO_IMPORT_LAYOUT,0,0);
    wrong_plane=0; fail_image=1; expect(DUO_IMPORT_VK_IMAGE,1,0);
    fail_image=0; fail_allocation=1; expect(DUO_IMPORT_MEMORY,1,0);
    fail_allocation=0; fail_bind=1; expect(DUO_IMPORT_BIND,0,1);
    fail_bind=0; expect(DUO_IMPORT_OK,0,1);
    puts("mock GBM-to-VkImage lifecycle: 12 cases: exact node and import tuple gate allocation; layout and DMA ownership verified");
    return 0;
}
