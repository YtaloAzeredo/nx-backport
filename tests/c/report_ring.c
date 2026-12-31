#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>

#include "o2n/report_ring.h"

#define FRAMES 600u
#define STAMPS 51u
#define COUNTS 394u

typedef struct {
    uint32_t frame;
    bool ns;
    bool live;
} Slot;

typedef struct {
    uint32_t stamps_lost;
    uint32_t counts_followed;
    uint32_t longest_gap;
} Run;

static Slot ring[O2N_REPORT_RING];
static uint32_t head, tail;

static void note(Run *r, uint32_t frame, bool ns, uint32_t keep, uint32_t *followed)
{
    uint32_t admit = o2n_report_admit(head - tail, keep, ns);
    if (admit == O2N_REPORT_SKIP) {
        return;
    }
    if (admit == O2N_REPORT_EVICT) {
        const Slot *o = &ring[tail++ % O2N_REPORT_RING];
        r->stamps_lost += o->live && o->ns;
    }
    Slot *s = &ring[head++ % O2N_REPORT_RING];
    s->frame = frame;
    s->ns = ns;
    s->live = true;
    *followed += !ns;
}

static void done_through(uint32_t frame)
{
    for (uint32_t i = tail; i != head; i++) {
        Slot *s = &ring[i % O2N_REPORT_RING];
        if (s->live && s->frame <= frame) {
            s->live = false;
        }
    }
    while (tail != head && !ring[tail % O2N_REPORT_RING].live) {
        tail++;
    }
}

static Run match(uint32_t keep)
{
    Run r = {0, 0, 0};
    uint32_t gap = 0;
    head = tail = 0;
    for (uint32_t f = 0; f < FRAMES; f++) {
        uint32_t followed = 0;
        for (uint32_t k = 0; k < STAMPS; k++) {
            note(&r, f, true, keep, &followed);
            if (k == STAMPS / 2) {
                for (uint32_t c = 0; c < COUNTS; c++) {
                    note(&r, f, false, keep, &followed);
                }
            }
        }
        r.counts_followed += followed;
        gap = followed ? 0 : gap + 1;
        r.longest_gap = gap > r.longest_gap ? gap : r.longest_gap;
        if (f) {
            done_through(f - 1);
        }
    }
    return r;
}

static int expect(const char *what, uint32_t got, uint32_t want)
{
    if (got != want) {
        printf("%s: %u, not %u\n", what, got, want);
        return 1;
    }
    return 0;
}

int main(void)
{
    int bad = 0;
    bad |= expect("a timestamp in a full ring", o2n_report_admit(O2N_REPORT_RING, 0, true),
                  O2N_REPORT_EVICT);
    bad |= expect("a timestamp with one slot left",
                  o2n_report_admit(O2N_REPORT_RING - 1, O2N_REPORT_KEEP, true), O2N_REPORT_TAKE);
    bad |= expect("a sample count in a full ring", o2n_report_admit(O2N_REPORT_RING, 0, false),
                  O2N_REPORT_SKIP);
    bad |= expect("a sample count with no room kept", o2n_report_admit(O2N_REPORT_RING - 1, 0, false),
                  O2N_REPORT_TAKE);
    bad |= expect("a sample count in the room kept for timestamps",
                  o2n_report_admit(O2N_REPORT_RING - O2N_REPORT_KEEP, O2N_REPORT_KEEP, false),
                  O2N_REPORT_SKIP);
    bad |= expect("a sample count before the room kept",
                  o2n_report_admit(O2N_REPORT_RING - O2N_REPORT_KEEP - 1, O2N_REPORT_KEEP, false),
                  O2N_REPORT_TAKE);
    bad |= expect("a sample count when all the ring is kept",
                  o2n_report_admit(0, O2N_REPORT_RING, false), O2N_REPORT_SKIP);
    bad |= expect("room kept below the ring", O2N_REPORT_KEEP < O2N_REPORT_RING, 1);

    Run before = match(0);
    if (!before.stamps_lost) {
        printf("with no room kept, a match frame lost no timestamp: the model does not show it\n");
        bad = 1;
    }
    Run after = match(O2N_REPORT_KEEP);
    bad |= expect("timestamps pushed out before their submit was done", after.stamps_lost, 0);
    bad |= expect("frames in a row with no sample count followed", after.longest_gap > 1, 0);
    if (!after.counts_followed) {
        printf("no sample count followed\n");
        bad = 1;
    }
    if (!bad) {
        printf("ok\n");
    }
    return bad;
}
