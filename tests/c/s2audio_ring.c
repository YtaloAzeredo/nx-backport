#include <stdio.h>

#include "o2n/s2audio.h"

static int fails;

static void check(int ok, const char *what)
{
    if (!ok) {
        printf("%s\n", what);
        fails++;
    }
}

#define SLOT O2N_S2AUDIO_SLOT_FRAMES

static void fill(O2nS2Clock *c, uint64_t wall, uint32_t slots)
{
    for (uint32_t q = 0; q < slots; q++) {
        o2n_s2audio_clock_sent(c, wall, q, SLOT);
    }
}

static uint32_t steady(O2nS2Clock *c, uint64_t *wall, uint32_t writes, uint32_t late_every,
                       uint32_t late)
{
    uint32_t dropped = 0;
    for (uint32_t k = 1; k <= writes; k++) {
        *wall += SLOT;
        uint64_t at = *wall;
        uint32_t queued = 3;
        if (late_every && k % late_every == 0) {
            o2n_s2audio_clock_look(c, at - 1, 1);
            at += 3 * SLOT + late;
            o2n_s2audio_clock_look(c, at, 0);
            queued = 0;
            *wall = at;
        }
        o2n_s2audio_clock_look(c, at, queued);
        dropped += o2n_s2audio_clock_drop(c, queued, SLOT);
        o2n_s2audio_clock_sent(c, at, queued, SLOT);
        for (uint32_t q = 1; q < 4 && queued == 0; q++) {
            o2n_s2audio_clock_sent(c, at, q, SLOT);
        }
    }
    return dropped;
}

int main(void)
{
    O2nS2Ring r;
    o2n_s2audio_ring_init(&r, 2048);
    check(r.slots == 4 && o2n_s2audio_ring_free(&r) == 4096,
          "a 2048-frame stream does not queue 4 slots of 1024 frames");
    o2n_s2audio_ring_init(&r, 8192);
    check(r.slots == 8, "an 8192-frame stream is not 8 slots");

    O2nS2Clock c;
    o2n_s2audio_clock_init(&c);
    o2n_s2audio_clock_look(&c, 5000, 0);
    check(!c.running && c.owed == 0 && c.silent == 0,
          "a look before AudioOut was sent anything counts silence");

    fill(&c, 10000, 4);
    check(c.running && c.end == 10000 + 4 * SLOT && c.owed == 0 && c.sent == 4,
          "four slots sent at once do not play back to back");
    check(c.waited == (0 + 1 + 2 + 3) * SLOT, "the slots sent at once do not wait their turn");
    o2n_s2audio_clock_look(&c, 10000 + SLOT, 3);
    o2n_s2audio_clock_sent(&c, 10000 + SLOT, 3, SLOT);
    check(c.end == 10000 + 5 * SLOT && c.waited == 9 * SLOT,
          "a slot sent behind three others does not wait three slots");

    o2n_s2audio_clock_init(&c);
    fill(&c, 0, 4);
    o2n_s2audio_clock_sent(&c, 3 * SLOT, 3, SLOT);
    check(c.end == 3 * SLOT + 2 * SLOT + SLOT && c.waited == 8 * SLOT,
          "AudioOut playing slower than the clock does not move the end later");
    o2n_s2audio_clock_init(&c);
    fill(&c, 0, 4);
    o2n_s2audio_clock_sent(&c, 512, 1, SLOT);
    check(c.end == 512 + SLOT + SLOT, "AudioOut playing faster than the clock does not move the "
                                      "end sooner");
    o2n_s2audio_clock_init(&c);
    o2n_s2audio_clock_sent(&c, 100, 2, SLOT);
    check(c.running && c.end == 100 + 3 * SLOT && c.waited == 2 * SLOT,
          "slots queued before the clock started are not played first");

    o2n_s2audio_clock_init(&c);
    fill(&c, 0, 4);
    o2n_s2audio_clock_look(&c, 4 * SLOT - 10, 1);
    o2n_s2audio_clock_look(&c, 4 * SLOT + 300, 0);
    o2n_s2audio_clock_look(&c, 4 * SLOT + 400, 0);
    o2n_s2audio_clock_sent(&c, 4 * SLOT + 500, 0, SLOT);
    check(c.owed == 500 && c.silent == 500 && c.end == 4 * SLOT + 500 + SLOT,
          "500 frames of silence after the last slot played are not counted once");
    check(o2n_s2audio_clock_drop(&c, 3, SLOT) == 0,
          "less than half a slot of silence starts a catch-up");

    o2n_s2audio_clock_init(&c);
    fill(&c, 0, 1);
    o2n_s2audio_clock_look(&c, 200, 1);
    o2n_s2audio_clock_look(&c, 900, 0);
    o2n_s2audio_clock_sent(&c, 3000, 0, SLOT);
    check(c.owed == 3000 - 900 && c.silent == c.owed,
          "AudioOut playing faster than the clock does not count the silence from the look that "
          "found it empty");
    o2n_s2audio_clock_init(&c);
    fill(&c, 0, 1);
    o2n_s2audio_clock_look(&c, 1500, 1);
    o2n_s2audio_clock_sent(&c, 2000, 0, SLOT);
    check(c.owed == 500, "AudioOut playing slower than the clock does not count the silence from "
                         "the last look that found it playing");

    o2n_s2audio_clock_init(&c);
    fill(&c, 0, 1);
    o2n_s2audio_clock_sent(&c, SLOT + 3000, 0, SLOT);
    check(c.owed == 3000, "3000 frames of silence are not owed");
    check(o2n_s2audio_clock_drop(&c, 0, SLOT) == 0, "frames are dropped while AudioOut is empty");
    check(o2n_s2audio_clock_drop(&c, 1, SLOT) == 0, "frames are dropped while the queue is low");
    check(o2n_s2audio_clock_drop(&c, 2, SLOT) == SLOT &&
              o2n_s2audio_clock_drop(&c, 2, SLOT) == SLOT,
          "a stream 3000 frames behind with 2 slots queued does not drop the next writes whole");
    check(o2n_s2audio_clock_drop(&c, 3, SLOT) == 3000 - 2 * SLOT && c.owed == 0,
          "a catch-up does not end on the clock");
    check(o2n_s2audio_clock_drop(&c, 3, SLOT) == 0 && !c.catching,
          "a stream on the clock keeps dropping");
    check(c.dropped == 3000 && c.drops == 3, "the dropped frames are not counted");

    o2n_s2audio_clock_init(&c);
    fill(&c, 0, 1);
    o2n_s2audio_clock_sent(&c, SLOT + 300, 0, SLOT);
    o2n_s2audio_clock_sent(&c, 2 * SLOT + 300 + 400, 0, SLOT);
    check(c.owed == 700, "two short silences do not add up");
    check(o2n_s2audio_clock_drop(&c, 2, 200) == 200 && o2n_s2audio_clock_drop(&c, 2, 200) == 200 &&
              o2n_s2audio_clock_drop(&c, 2, 1000) == 300 && c.owed == 0,
          "a catch-up does not go on below half a slot until the clock");

    o2n_s2audio_clock_init(&c);
    fill(&c, 0, 1);
    o2n_s2audio_clock_sent(&c, SLOT + O2N_S2AUDIO_PAUSE_FRAMES + 1, 0, SLOT);
    check(c.owed == 0 && c.pauses == 1 && c.moved == O2N_S2AUDIO_PAUSE_FRAMES + 1,
          "a silence of more than half a second is not let go");

    o2n_s2audio_clock_init(&c);
    uint64_t wall = 0;
    for (int k = 0; k < 6; k++) {
        o2n_s2audio_clock_sent(&c, wall, 0, SLOT);
        wall += SLOT + O2N_S2AUDIO_PAUSE_FRAMES - 1;
    }
    check(c.owed == 5 * (uint64_t)(O2N_S2AUDIO_PAUSE_FRAMES - 1) && c.pauses == 0,
          "silences just under half a second are not owed");
    check(o2n_s2audio_clock_drop(&c, 4, SLOT) == 0 && c.owed == 0 &&
              c.moved == 5 * (uint64_t)(O2N_S2AUDIO_PAUSE_FRAMES - 1),
          "more than the catch-up limit behind is caught up instead of let go");

    o2n_s2audio_clock_init(&c);
    wall = 0;
    fill(&c, wall, 4);
    uint32_t got = steady(&c, &wall, 1000, 0, 0);
    check(got == 0 && c.owed == 0 && c.silent == 0 && c.pauses == 0,
          "a stream with three slots ahead at every write is behind the clock");
    check(c.waited == (6 + 3 * 1000) * (uint64_t)SLOT && c.sent == 1004,
          "slots written behind three others do not wait three slots");

    o2n_s2audio_clock_init(&c);
    wall = 0;
    fill(&c, wall, 4);
    got = steady(&c, &wall, 1000, 50, 100);
    check(c.silent == 20 * 100 && got + c.owed == c.silent && c.owed < O2N_S2AUDIO_LATE_FRAMES,
          "a stream that runs dry for 100 frames every 50 writes does not stay within half a "
          "slot of the clock");
    got = steady(&c, &wall, 105, 10, 600);
    check(c.silent == 20 * 100 + 10 * 600 && got == 200 + 10 * 600 && c.owed == 0,
          "600 frames of silence are not caught up to the clock");

    O2nS2Clock never;
    o2n_s2audio_clock_init(&never);
    check(o2n_s2audio_clock_drop(&never, 4, SLOT) == 0 && never.owed == 0,
          "a stream AudioOut was never sent drops frames");

    static int16_t pcm[2 * 4000];
    O2nS2Onset on = {0};
    check(o2n_s2audio_onset(&on, pcm, 4000) == 0, "silence is a sound");
    pcm[2 * 10] = O2N_S2AUDIO_LOUD;
    check(o2n_s2audio_onset(&on, pcm, 4000) == 0 && on.quiet == 3989,
          "a sound after less than the quiet that counts is a new sound");
    pcm[2 * 10] = 0;
    for (uint32_t k = 0; k < O2N_S2AUDIO_QUIET_FRAMES / 4000; k++) {
        o2n_s2audio_onset(&on, pcm, 4000);
    }
    pcm[2 * 1500 + 1] = -O2N_S2AUDIO_LOUD + 1;
    pcm[2 * 1600] = O2N_S2AUDIO_LOUD - 1;
    pcm[2 * 1700 + 1] = -32768;
    pcm[2 * 1800] = O2N_S2AUDIO_LOUD;
    uint64_t quiet = on.quiet;
    check(o2n_s2audio_onset(&on, pcm, 4000) == 1701 && on.gap == quiet + 1700 &&
              on.quiet == 4000 - 1801,
          "the first loud frame after half a second of quiet is not found");
    check(o2n_s2audio_onset(&on, pcm, 4000) == 0, "a sound that goes on is found again");
    for (uint32_t k = 0; k < 4000; k++) {
        pcm[2 * k] = pcm[2 * k + 1] = 0;
    }
    on.quiet = O2N_S2AUDIO_QUIET_FRAMES - 100;
    pcm[2 * 99] = 300;
    check(o2n_s2audio_onset(&on, pcm, 200) == 0,
          "a sound before the quiet is long enough is found");
    pcm[2 * 99] = 0;
    on.quiet = O2N_S2AUDIO_QUIET_FRAMES - 100;
    pcm[2 * 100] = 300;
    check(o2n_s2audio_onset(&on, pcm, 200) == 101 && on.gap == O2N_S2AUDIO_QUIET_FRAMES,
          "a sound right after half a second of quiet is not found");

    if (fails) {
        return 1;
    }
    printf("ok\n");
    return 0;
}
