#ifndef O2N_RAWPAGE_H
#define O2N_RAWPAGE_H

#include <stdint.h>

#define O2N_RAWPAGE_MS 16u
#define O2N_RAWPAGE_WORDS(n) (((n) + 63u) / 64u)

enum {
    O2N_RAWPAGE_NEW,
    O2N_RAWPAGE_AFTER_INIT,
    O2N_RAWPAGE_AFTER_SWAP,
};

typedef struct {
    uint64_t *swapped;
    uint64_t *init;
    uint16_t *when;
    uint32_t cap;
} O2nRawPages;

uint16_t o2n_rawpage_clock(uint64_t ms);
void o2n_rawpage_set(O2nRawPages *p, uint32_t first, uint32_t n, uint32_t state, uint16_t now);
uint32_t o2n_rawpage_swap(O2nRawPages *p, uint32_t page, uint16_t now, uint32_t *since_ms);
void o2n_rawpage_move(O2nRawPages *p, uint32_t to, uint32_t from, uint32_t n);

#endif
