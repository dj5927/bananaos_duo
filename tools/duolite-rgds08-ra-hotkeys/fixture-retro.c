/* Original no-content RetroArch runtime fixture. Never attaches real input. */
#define _POSIX_C_SOURCE 200809L
#include <SDL2/SDL.h>
#include <libretro.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

#define REQUIRE(x) do { if (!(x)) { fprintf(stderr, "Duo fixture line %d: %s failed; SDL: %s\n", __LINE__, #x, SDL_GetError()); abort(); } } while (0)

_Static_assert(SDL_CONTROLLER_BUTTON_GUIDE == 5 && SDL_CONTROLLER_BUTTON_LEFTSHOULDER == 9 &&
    SDL_CONTROLLER_BUTTON_RIGHTSHOULDER == 10 && SDL_CONTROLLER_AXIS_TRIGGERLEFT == 4 &&
    SDL_CONTROLLER_AXIS_TRIGGERRIGHT == 5, "unexpected SDL canonical IDs");

static retro_environment_t env;
static retro_video_refresh_t video;
static retro_input_poll_t poll_input;
static retro_input_state_t input;
static SDL_Joystick *virt;
static int virtual_index = -1;
static unsigned frame;
static bool previous_ff;
static uint32_t image[64 * 48];
static const char *seq;

static void raw_button(unsigned code, int active)
{
    REQUIRE(SDL_JoystickSetVirtualButton(virt, (int)code, (Uint8)active) == 0);
    SDL_JoystickUpdate();
}

static void attach_fixture(void)
{
    char source[512], mapping[512], guid[33];
    const char *map_file = getenv("DUO_RA_QA_MAPPING");
    SDL_VirtualJoystickDesc desc = {0};
    FILE *f = map_file ? fopen(map_file, "r") : NULL;
    REQUIRE(f && fgets(source, sizeof source, f));
    fclose(f);
    const char *suffix = strchr(source, ',');
    REQUIRE(suffix && strlen(suffix) + 33 <= sizeof mapping);
    REQUIRE(SDL_InitSubSystem(SDL_INIT_GAMECONTROLLER) == 0);
    /* A named virtual joystick has a different GUID; reuse only exact stock
       mapping fields, changing the GUID to address that virtual device. */
    desc.version = SDL_VIRTUAL_JOYSTICK_DESC_VERSION;
    desc.type = SDL_JOYSTICK_TYPE_UNKNOWN;
    desc.naxes = 4;
    desc.nbuttons = 17;
    desc.vendor_id = 0x2f24;
    desc.product_id = 1;
    desc.name = "Duo Lite QA virtual fixture";
    virtual_index = SDL_JoystickAttachVirtualEx(&desc);
    REQUIRE(virtual_index >= 0);
    SDL_JoystickGetGUIDString(SDL_JoystickGetDeviceGUID(virtual_index), guid, sizeof guid);
    snprintf(mapping, sizeof mapping, "%s%s", guid, suffix);
    mapping[strcspn(mapping, "\r\n")] = '\0';
    REQUIRE(SDL_GameControllerAddMapping(mapping) >= 0 &&
        SDL_IsGameController(virtual_index) && SDL_NumJoysticks() == 1);
    SDL_GameController *pad = SDL_GameControllerOpen(virtual_index);
    REQUIRE(pad);
    virt = SDL_GameControllerGetJoystick(pad);
    REQUIRE(virt);
    /* Verify canonical bindings through actual stock SDL, rather than using
       a directly canonical virtual controller. */
    SDL_GameControllerButton canon[] = {
        SDL_CONTROLLER_BUTTON_GUIDE, SDL_CONTROLLER_BUTTON_LEFTSHOULDER,
        SDL_CONTROLLER_BUTTON_RIGHTSHOULDER
    };
    unsigned raw[] = { 10, 4, 5 };
    for (unsigned i = 0; i < sizeof(raw)/sizeof(raw[0]); i++) {
        raw_button(raw[i], 1);
        REQUIRE(SDL_GameControllerGetButton(pad, canon[i]) != 0);
        raw_button(raw[i], 0);
        REQUIRE(SDL_GameControllerGetButton(pad, canon[i]) == 0);
    }
    raw_button(6, 1);
    REQUIRE(SDL_GameControllerGetAxis(pad, SDL_CONTROLLER_AXIS_TRIGGERLEFT) == 32767 &&
        SDL_GameControllerGetAxis(pad, SDL_CONTROLLER_AXIS_TRIGGERRIGHT) == 0);
    raw_button(6, 0);
    raw_button(7, 1);
    REQUIRE(SDL_GameControllerGetAxis(pad, SDL_CONTROLLER_AXIS_TRIGGERRIGHT) == 32767 &&
        SDL_GameControllerGetAxis(pad, SDL_CONTROLLER_AXIS_TRIGGERLEFT) == 0);
    raw_button(7, 0);
    puts("Duo fixture: exact stock mapping -> canonical GUIDE=5 L1=9 R1=10 L2=+4 R2=+5");
}

void retro_set_environment(retro_environment_t cb) { env = cb; }
void retro_set_video_refresh(retro_video_refresh_t cb) { video = cb; }
void retro_set_input_poll(retro_input_poll_t cb) { poll_input = cb; }
void retro_set_input_state(retro_input_state_t cb) { input = cb; }
void retro_set_audio_sample(retro_audio_sample_t cb) { (void)cb; }
void retro_set_audio_sample_batch(retro_audio_sample_batch_t cb) { (void)cb; }

void retro_init(void)
{
    seq = getenv("DUO_RA_QA_SEQUENCE");
    REQUIRE(seq && (!strcmp(seq, "chords") || !strcmp(seq, "unmodified") || !strcmp(seq, "parse")));
    if (strcmp(seq, "parse")) attach_fixture();
}
void retro_deinit(void) { }
unsigned retro_api_version(void) { return RETRO_API_VERSION; }
void retro_get_system_info(struct retro_system_info *info)
{
    *info = (struct retro_system_info){ "Duo hotkeys fixture", "1.0", "fixture", false, false };
}
void retro_get_system_av_info(struct retro_system_av_info *info)
{
    *info = (struct retro_system_av_info){ {64, 48, 64, 48, 4.f/3.f}, {60.0, 48000.0} };
}
void retro_set_controller_port_device(unsigned p, unsigned d) { (void)p; (void)d; }
void retro_reset(void) { }
bool retro_load_game(const struct retro_game_info *info)
{
    enum retro_pixel_format format = RETRO_PIXEL_FORMAT_XRGB8888;
    return info && env(RETRO_ENVIRONMENT_SET_PIXEL_FORMAT, &format);
}
bool retro_load_game_special(unsigned t, const struct retro_game_info *info, size_t n)
{ (void)t; (void)info; (void)n; return false; }
void retro_unload_game(void) { }
unsigned retro_get_region(void) { return RETRO_REGION_NTSC; }
size_t retro_serialize_size(void) { return sizeof(uint32_t); }
bool retro_serialize(void *buf, size_t n)
{
    const uint32_t cookie = 0x64756f31;
    if (n != sizeof(cookie)) return false;
    memcpy(buf, &cookie, n);
    printf("Duo fixture: SAVE serializer frame %u\n", frame);
    return true;
}
bool retro_unserialize(const void *buf, size_t n)
{
    uint32_t cookie;
    if (n != sizeof(cookie)) return false;
    memcpy(&cookie, buf, n);
    if (cookie != 0x64756f31) return false;
    printf("Duo fixture: LOAD serializer frame %u\n", frame);
    return true;
}
void retro_cheat_reset(void) { }
void retro_cheat_set(unsigned i, bool on, const char *code) { (void)i; (void)on; (void)code; }
void *retro_get_memory_data(unsigned id) { (void)id; return NULL; }
size_t retro_get_memory_size(unsigned id) { (void)id; return 0; }

void retro_run(void)
{
    bool ff = false;
    const bool with_f = !strcmp(seq, "chords");
    frame++;
    if (virt) switch (frame) {
    case 12: if (with_f) raw_button(10, 1); break;
    case 22: raw_button(5, 1); break;
    case 30: raw_button(5, 0); break;
    case 72: raw_button(4, 1); break;
    case 80: raw_button(4, 0); break;
    case 88: raw_button(7, 1); break;
    case 95: raw_button(7, 0); break;
    case 106: raw_button(6, 1); break;
    case 113: raw_button(6, 0); break;
    case 120: if (with_f) raw_button(7, 1); break;
    case 126: if (with_f) raw_button(7, 0); break;
    case 134: if (with_f) raw_button(10, 0); break;
    }
    /* Give asynchronous state I/O normal runloop time between chords. */
    if (virt) { const struct timespec tick = { 0, 4000000 }; nanosleep(&tick, NULL); }
    poll_input();
    if (env(RETRO_ENVIRONMENT_GET_FASTFORWARDING, &ff) && ff != previous_ff)
        printf("Duo fixture: fast forward=%d frame %u\n", ff, frame);
    previous_ff = ff;
    if (virt && (frame == 25 || frame == 75 || frame == 91 || frame == 110))
        printf("Duo fixture: game buttons L=%d R=%d L2=%d R2=%d frame %u\n",
            input(0, RETRO_DEVICE_JOYPAD, 0, RETRO_DEVICE_ID_JOYPAD_L),
            input(0, RETRO_DEVICE_JOYPAD, 0, RETRO_DEVICE_ID_JOYPAD_R),
            input(0, RETRO_DEVICE_JOYPAD, 0, RETRO_DEVICE_ID_JOYPAD_L2),
            input(0, RETRO_DEVICE_JOYPAD, 0, RETRO_DEVICE_ID_JOYPAD_R2), frame);
    image[0] = frame;
    video(image, 64, 48, 64 * sizeof(uint32_t));
}
