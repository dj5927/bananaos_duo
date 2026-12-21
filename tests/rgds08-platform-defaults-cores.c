/* The headless fixture reports exactly these two cores as present, but never loads one. */
#include <string.h>

int __real_access(const char *, int);
int __wrap_access(const char *path, int mode)
{
	if (strcmp(path, "/usr/lib/libretro/mgba_libretro.so") == 0 ||
	    strcmp(path, "/usr/lib/libretro/gpsp_libretro.so") == 0)
		return 0;
	if (strncmp(path, "/usr/lib/libretro/", sizeof "/usr/lib/libretro/" - 1) == 0 ||
	    strncmp(path, "/data/retroarch/cores/", sizeof "/data/retroarch/cores/" - 1) == 0)
		return -1;
	return __real_access(path, mode);
}
