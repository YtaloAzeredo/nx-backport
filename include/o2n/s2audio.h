#pragma once

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#define O2N_S2AUDIO_STREAMS 4u
#define O2N_S2AUDIO_SLOT_FRAMES 1024u
#define O2N_S2AUDIO_SLOTS_MIN 2u
#define O2N_S2AUDIO_SLOTS_MAX 8u
#define O2N_S2AUDIO_RATE 48000u
#define O2N_S2AUDIO_CHANNELS_MAX 8u
#define O2N_S2AUDIO_FMT_S16 2u
#define O2N_S2AUDIO_FMT_FLOAT 5u
#define O2N_S2AUDIO_STOPPED 1u
#define O2N_S2AUDIO_STARTED 2u

typedef struct {
    uint32_t slots;
    uint32_t head;
    uint32_t queued;
    uint32_t fill;
} O2nS2Ring;

void o2n_s2audio_ring_init(O2nS2Ring *r, int frames);
uint32_t o2n_s2audio_ring_free(const O2nS2Ring *r);
uint32_t o2n_s2audio_ring_room(const O2nS2Ring *r, uint32_t want);
bool o2n_s2audio_ring_commit(O2nS2Ring *r, uint32_t n, uint32_t *slot);
void o2n_s2audio_ring_release(O2nS2Ring *r);
bool o2n_s2audio_format_ok(uint32_t format, uint32_t channels, uint32_t rate);
void o2n_s2audio_to_s16(int16_t *out, const void *in, uint32_t frames, uint32_t channels,
                        uint32_t format, float gain);

int o2n_s2audio_selftest(char *err, size_t errsz);

#define O2N_S2AUDIO_SDK_COUNT 13u
extern const char *const g_o2n_s2audio_sdk_names[O2N_S2AUDIO_SDK_COUNT];
void o2n_s2audio_set_sdk(const uint64_t *fns);

typedef struct {
    uint64_t v[3];
} O2nS2StreamStats;

uint32_t o2n_s2audio_open_event_flags(void *s, void *event, void *buf, size_t size,
                                      const void *device, const uint32_t *format, int frames,
                                      int threshold, uint32_t flags);
uint32_t o2n_s2audio_open_event(void *s, void *event, void *buf, size_t size, const void *device,
                                const uint32_t *format, int frames, int threshold);
uint32_t o2n_s2audio_open_flags(void *s, void *buf, size_t size, const void *device,
                                const uint32_t *format, int frames, uint32_t flags);
uint32_t o2n_s2audio_open(void *s, void *buf, size_t size, const void *device,
                          const uint32_t *format, int frames);
uint32_t o2n_s2audio_start(void *s);
uint32_t o2n_s2audio_stop(void *s);
uint32_t o2n_s2audio_purge(void *s);
void o2n_s2audio_close(void *s);
int o2n_s2audio_write(void *s, const void *data, int frames);
int o2n_s2audio_free_frames(const void *s);
uint32_t o2n_s2audio_state(const void *s);
void o2n_s2audio_set_gain(void *s, float gain, int64_t fade);
O2nS2StreamStats o2n_s2audio_statistics(void *s, bool reset);
