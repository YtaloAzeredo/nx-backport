#pragma once

#include <stddef.h>
#include <stdint.h>

#define O2N_FRAME_HISTORY_SLOTS 8
#define O2N_FRAME_KIND_QUEUED 1u
#define O2N_FRAME_KIND_SHOWN 2u

typedef struct {
    uint64_t kind;
    uint64_t frame;
    uint64_t ticks[3];
} O2nFrameInfo;

_Static_assert(sizeof(O2nFrameInfo) == 0x28, "nn::vi::FrameInfo is 0x28 bytes");

int o2n_frame_history_list(O2nFrameInfo *out, int count, uint32_t frames, const uint64_t *ticks);
int o2n_frame_history_selftest(char *err, size_t errsz);
