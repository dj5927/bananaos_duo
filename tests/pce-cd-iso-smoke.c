/* Link with the patched Beetle PCE Fast objects (without link.T export
 * restrictions) and run with tests/test-pce-cd-iso.sh. No copyrighted ROMs
 * or firmware. Checks the real sector and libretro entry points. */
#include <assert.h>
#include <stdarg.h>
#include <stdio.h>
#include <string.h>
#include "libretro.h"
#include "mednafen/cdrom/cdromif.h"

static const char *fixtures;

static void log_line(enum retro_log_level level, const char *fmt, ...)
{
   va_list a;
   va_start(a, fmt);
   if (level >= RETRO_LOG_ERROR)
      vfprintf(stderr, fmt, a);
   va_end(a);
}

static bool env(unsigned cmd, void *data)
{
   switch (cmd)
   {
      case RETRO_ENVIRONMENT_GET_LOG_INTERFACE:
         ((struct retro_log_callback *)data)->log = log_line;
         return true;
      case RETRO_ENVIRONMENT_GET_SYSTEM_DIRECTORY:
      case RETRO_ENVIRONMENT_GET_SAVE_DIRECTORY:
         *(const char **)data = fixtures;
         return true;
      case RETRO_ENVIRONMENT_SET_PIXEL_FORMAT:
         return true;
   }
   return false;
}

static void filepath(char out[4096], const char *name)
{
   int n = snprintf(out, 4096, "%s/%s", fixtures, name);
   assert(n > 0 && n < 4096);
}

static void compare_tracks(const char *iso_name, bool cache)
{
   static const int sample[] = {-150, -1, 0, 1, 16, 23, 24};
   CDIF *a, *b;
   char iso[4096], cue[4096];
   uint8_t xa[2352 + 96], xb[2352 + 96];
   TOC ta, tb;
   unsigned i;

   filepath(iso, iso_name);
   filepath(cue, "reference.cue");
   a = CDIF_Open(iso, cache);
   b = CDIF_Open(cue, cache);
   assert(a && b);
   CDIF_ReadTOC(a, &ta);
   CDIF_ReadTOC(b, &tb);
   assert(ta.first_track == 1 && ta.last_track == 1);
   assert(ta.tracks[1].lba == 0 && ta.tracks[100].lba == 24);
   assert(ta.disc_type == tb.disc_type);
   assert(ta.tracks[1].control == tb.tracks[1].control);
   for (i = 0; i < sizeof(sample) / sizeof(sample[0]); ++i)
   {
      memset(xa, 0, sizeof(xa));
      memset(xb, 0, sizeof(xb));
      assert(CDIF_ReadRawSector(a, xa, sample[i]));
      assert(CDIF_ReadRawSector(b, xb, sample[i]));
      assert(!memcmp(xa, xb, sizeof(xa)));
   }
   CDIF_Close(a);
   CDIF_Close(b);
}

static void load_game(const char *name, bool success)
{
   char path[4096];
   struct retro_game_info game = {0};
   filepath(path, name);
   game.path = path;
   assert(retro_load_game(&game) == success);
   if (success)
      retro_unload_game();
}

int main(int argc, char **argv)
{
   struct retro_system_info info;
   char invalid[4096];
   assert(argc == 3);
   fixtures = argv[1];
   retro_set_environment(env);
   retro_init();
   if (!strcmp(argv[2], "through-core"))
   {
      retro_get_system_info(&info);
      assert(strstr(info.valid_extensions, "|iso"));
      load_game("공백 있는 Track.ISO", true);
      load_game("pce-ipl.iso", true);
      load_game("reference.cue", true);
      load_game("disc-list.m3u", true);
      load_game("raw-2352.iso", false);
      load_game("misaligned.iso", false);
      load_game("unrecognized.iso", false);
   }
   else
   {
      compare_tracks("공백 있는 Track.ISO", false);
      compare_tracks("공백 있는 Track.ISO", true);
      filepath(invalid, "pce-ipl.iso");
      CDIF *valid = CDIF_Open(invalid, false);
      assert(valid);
      CDIF_Close(valid);
      filepath(invalid, "raw-2352.iso");
      assert(!CDIF_Open(invalid, false));
      filepath(invalid, "misaligned.iso");
      assert(!CDIF_Open(invalid, false));
      filepath(invalid, "unrecognized.iso");
      assert(!CDIF_Open(invalid, true));
   }
   retro_deinit();
   puts("PCE-CD ISO fixture passed");
   return 0;
}
