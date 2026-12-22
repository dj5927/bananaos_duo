/* Compare the byte actually loaded by the core from our synthetic cards;
 * never executes a card or reads any vendor firmware. */
#include <assert.h>
#include <stdlib.h>
#include <stdio.h>
#include <stdarg.h>
#include <string.h>
#include "libretro.h"
#include "mednafen/cdrom/cdromif.h"
extern unsigned char ROMSpace[];
static const char *shared, *version;
static void log_line(enum retro_log_level l, const char *f, ...) { (void)l; (void)f; }
static bool env(unsigned cmd, void *data)
{
   switch(cmd)
   {
      case RETRO_ENVIRONMENT_GET_VARIABLE:
      {
         struct retro_variable *var=data;
         if (strcmp(var->key,"pce_fast_cdbios")) return false;
         var->value=version;
         return true;
      }
      case RETRO_ENVIRONMENT_GET_LOG_INTERFACE:
         ((struct retro_log_callback *)data)->log=log_line;
         return true;
      case RETRO_ENVIRONMENT_GET_SYSTEM_DIRECTORY:
      case RETRO_ENVIRONMENT_GET_SAVE_DIRECTORY:
         *(const char **)data=shared;
         return true;
      case RETRO_ENVIRONMENT_SET_PIXEL_FORMAT:
         return true;
   }
   return false;
}
int main(int n,char **argv)
{
   assert(n==6);
   struct retro_game_info g={0};
   shared=argv[2]; version=argv[3];
   g.path=argv[1];
   int expected=atoi(argv[4]);
   retro_set_environment(env);
   retro_init();
   bool live=retro_load_game(&g);
   assert(live==(expected>=0));
   if(live)
   {
      assert(ROMSpace[0]==(unsigned char)expected);
      if(!strcmp(argv[5],"mixed"))
      {
         TOC t;
         CDIF *c=CDIF_Open(g.path,false);
         assert(c);
         CDIF_ReadTOC(c,&t);
         assert(t.first_track==1 && t.last_track==2);
         assert((t.tracks[1].control&4)==4 && (t.tracks[2].control&4)==0);
         CDIF_Close(c);
      }
      retro_unload_game();
   }
   retro_deinit();
   return 0;
}
