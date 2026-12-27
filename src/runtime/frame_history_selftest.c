#include <stdbool.h>
#include <stdio.h>
#include <string.h>
#include "o2n/frame_history.h"
#include "o2n/log.h"

#define UNTOUCHED 0xA5A5A5A5A5A5A5A5ull

static int fail(char *err, size_t errsz, const char *what)
{
    snprintf(err, errsz, "vi frame history: %s", what);
    O2N_ERR("selftest: %s", err);
    return -1;
}

static void clear(O2nFrameInfo *info, size_t n)
{
    memset(info, 0xA5, n * sizeof(*info));
}

static bool untouched(const O2nFrameInfo *info, size_t from, size_t n)
{
    for (size_t i = from; i < n; i++) {
        if (info[i].kind != UNTOUCHED || info[i].frame != UNTOUCHED ||
            info[i].ticks[0] != UNTOUCHED || info[i].ticks[1] != UNTOUCHED ||
            info[i].ticks[2] != UNTOUCHED) {
            return false;
        }
    }
    return true;
}

static bool shown(const O2nFrameInfo *e, uint32_t frame, const uint64_t *ticks)
{
    uint64_t t = ticks[frame % O2N_FRAME_HISTORY_SLOTS];
    return e->kind == O2N_FRAME_KIND_SHOWN && e->frame == frame && e->ticks[0] == t &&
           e->ticks[1] == t && e->ticks[2] == t;
}

int o2n_frame_history_selftest(char *err, size_t errsz)
{
    uint64_t ticks[O2N_FRAME_HISTORY_SLOTS];
    for (uint32_t i = 0; i < O2N_FRAME_HISTORY_SLOTS; i++) {
        ticks[i] = 100u + i;
    }
    enum { N = O2N_FRAME_HISTORY_SLOTS + 2 };
    O2nFrameInfo info[N];
    clear(info, N);
    if (o2n_frame_history_list(NULL, 0, 20, ticks) != O2N_FRAME_HISTORY_SLOTS ||
        o2n_frame_history_list(info, 0, 3, ticks) != O2N_FRAME_HISTORY_SLOTS ||
        o2n_frame_history_list(info, -1, 3, ticks) != O2N_FRAME_HISTORY_SLOTS ||
        !untouched(info, 0, N)) {
        return fail(err, errsz, "the size query is not the history's 8 slots, or it wrote");
    }
    if (o2n_frame_history_list(info, O2N_FRAME_HISTORY_SLOTS, 0, ticks) != 0 ||
        !untouched(info, 0, N)) {
        return fail(err, errsz, "frames listed before the first present");
    }
    if (o2n_frame_history_list(info, O2N_FRAME_HISTORY_SLOTS, 3, ticks) != 3 ||
        !shown(&info[0], 3, ticks) || !shown(&info[1], 2, ticks) || !shown(&info[2], 1, ticks) ||
        !untouched(info, 3, N)) {
        return fail(err, errsz, "three presents are not shown frames 3, 2 and 1 at their ticks");
    }
    clear(info, N);
    if (o2n_frame_history_list(info, N, 20, ticks) != O2N_FRAME_HISTORY_SLOTS ||
        !shown(&info[0], 20, ticks) || !shown(&info[7], 13, ticks) ||
        !untouched(info, O2N_FRAME_HISTORY_SLOTS, N)) {
        return fail(err, errsz, "the newest 8 of 20 presents are not frames 20 to 13");
    }
    clear(info, N);
    if (o2n_frame_history_list(info, 2, 20, ticks) != 2 || !shown(&info[0], 20, ticks) ||
        !shown(&info[1], 19, ticks) || !untouched(info, 2, N)) {
        return fail(err, errsz, "two entries asked of 20 presents are not frames 20 and 19");
    }
    ticks[19 % O2N_FRAME_HISTORY_SLOTS] = 0;
    o2n_frame_history_list(info, O2N_FRAME_HISTORY_SLOTS, 20, ticks);
    if (info[1].kind != O2N_FRAME_KIND_QUEUED) {
        return fail(err, errsz, "a present with no tick is a shown frame");
    }
    O2N_INFO("selftest: vi frame history: 8 slots, newest first, frame numbers of the runtime's "
             "presents");
    return 0;
}
