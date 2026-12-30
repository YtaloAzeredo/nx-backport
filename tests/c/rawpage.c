#include <stdio.h>
#include <string.h>

#include "o2n/rawpage.h"

#define CAP 300u

static uint64_t swapped[O2N_RAWPAGE_WORDS(CAP)], init[O2N_RAWPAGE_WORDS(CAP)];
static uint16_t when[CAP];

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
    O2nRawPages p = {swapped, init, when, CAP};
    uint32_t since = 77;
    int bad = 0;
    memset(swapped, 0xFF, sizeof(swapped));
    memset(init, 0xFF, sizeof(init));
    o2n_rawpage_set(&p, 0, CAP, O2N_RAWPAGE_NEW, 0);
    bad |= expect("clock of 32 ms", o2n_rawpage_clock(32), 2);
    bad |= expect("clock wraps", o2n_rawpage_clock((uint64_t)O2N_RAWPAGE_MS << 16 | 48), 3);
    bad |= expect("a page never swapped", o2n_rawpage_swap(&p, 70, 10, &since), O2N_RAWPAGE_NEW);
    bad |= expect("its time then", since, 0);
    bad |= expect("the same page again", o2n_rawpage_swap(&p, 70, 25, &since),
                  O2N_RAWPAGE_AFTER_SWAP);
    bad |= expect("ms since that swap", since, 15 * O2N_RAWPAGE_MS);
    bad |= expect("a neighbour untouched", o2n_rawpage_swap(&p, 71, 25, &since), O2N_RAWPAGE_NEW);
    o2n_rawpage_set(&p, 100, 10, O2N_RAWPAGE_AFTER_INIT, 0xFFF0);
    bad |= expect("a page converted at init", o2n_rawpage_swap(&p, 105, 0x10, &since),
                  O2N_RAWPAGE_AFTER_INIT);
    bad |= expect("ms across the wrap", since, 0x20 * O2N_RAWPAGE_MS);
    bad |= expect("that page after its swap", o2n_rawpage_swap(&p, 105, 0x11, &since),
                  O2N_RAWPAGE_AFTER_SWAP);
    bad |= expect("past the range set", o2n_rawpage_swap(&p, 110, 0x11, &since), O2N_RAWPAGE_NEW);
    o2n_rawpage_set(&p, 100, 10, O2N_RAWPAGE_NEW, 0);
    bad |= expect("a range watched again", o2n_rawpage_swap(&p, 101, 1, &since), O2N_RAWPAGE_NEW);
    o2n_rawpage_set(&p, 200, 8, O2N_RAWPAGE_NEW, 0);
    o2n_rawpage_set(&p, 203, 1, O2N_RAWPAGE_AFTER_INIT, 40);
    (void)o2n_rawpage_swap(&p, 206, 50, &since);
    o2n_rawpage_move(&p, 130, 200, 8);
    bad |= expect("moved: converted at init", o2n_rawpage_swap(&p, 133, 60, &since),
                  O2N_RAWPAGE_AFTER_INIT);
    bad |= expect("moved: its time", since, 20 * O2N_RAWPAGE_MS);
    bad |= expect("moved: swapped", o2n_rawpage_swap(&p, 136, 60, &since),
                  O2N_RAWPAGE_AFTER_SWAP);
    bad |= expect("moved: its time too", since, 10 * O2N_RAWPAGE_MS);
    bad |= expect("moved: never swapped", o2n_rawpage_swap(&p, 137, 60, &since),
                  O2N_RAWPAGE_NEW);
    o2n_rawpage_set(&p, 0, 64, O2N_RAWPAGE_NEW, 0);
    o2n_rawpage_set(&p, 60, 8, O2N_RAWPAGE_AFTER_SWAP, 5);
    o2n_rawpage_move(&p, 1, 60, 8);
    bad |= expect("an overlapping move", o2n_rawpage_swap(&p, 8, 6, &since),
                  O2N_RAWPAGE_AFTER_SWAP);
    o2n_rawpage_set(&p, CAP - 2, 10, O2N_RAWPAGE_AFTER_SWAP, 0);
    bad |= expect("set clamped at the end", o2n_rawpage_swap(&p, CAP - 1, 1, &since),
                  O2N_RAWPAGE_AFTER_SWAP);
    bad |= expect("a page past the end", o2n_rawpage_swap(&p, CAP, 1, &since), O2N_RAWPAGE_NEW);
    bad |= expect("and its time", since, 0);
    o2n_rawpage_move(&p, 0, CAP - 1, 5);
    bad |= expect("a move clamped at the end", o2n_rawpage_swap(&p, 0, 2, &since),
                  O2N_RAWPAGE_AFTER_SWAP);
    if (!bad) {
        printf("ok\n");
    }
    return bad;
}
