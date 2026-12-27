#include "o2n/frame_history.h"

int o2n_frame_history_list(O2nFrameInfo *out, int count, uint32_t frames, const uint64_t *ticks)
{
    if (!out || count <= 0) {
        return O2N_FRAME_HISTORY_SLOTS;
    }
    uint32_t n = count < O2N_FRAME_HISTORY_SLOTS ? (uint32_t)count : O2N_FRAME_HISTORY_SLOTS;
    if (n > frames) {
        n = frames;
    }
    for (uint32_t i = 0; i < n; i++) {
        uint32_t frame = frames - i;
        uint64_t tick = ticks[frame % O2N_FRAME_HISTORY_SLOTS];
        out[i].kind = tick ? O2N_FRAME_KIND_SHOWN : O2N_FRAME_KIND_QUEUED;
        out[i].frame = frame;
        out[i].ticks[0] = tick;
        out[i].ticks[1] = tick;
        out[i].ticks[2] = tick;
    }
    return (int)n;
}
