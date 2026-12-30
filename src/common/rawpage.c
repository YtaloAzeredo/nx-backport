#include "o2n/rawpage.h"

static uint32_t get(const uint64_t *b, uint32_t i)
{
    return (uint32_t)(b[i >> 6] >> (i & 63u)) & 1u;
}

static void put(uint64_t *b, uint32_t i, uint32_t v)
{
    uint64_t m = 1ull << (i & 63u);
    b[i >> 6] = v ? b[i >> 6] | m : b[i >> 6] & ~m;
}

static uint32_t state_of(const O2nRawPages *p, uint32_t i)
{
    if (!get(p->swapped, i)) {
        return O2N_RAWPAGE_NEW;
    }
    return get(p->init, i) ? O2N_RAWPAGE_AFTER_INIT : O2N_RAWPAGE_AFTER_SWAP;
}

static void put_state(O2nRawPages *p, uint32_t i, uint32_t state, uint16_t now)
{
    put(p->swapped, i, state != O2N_RAWPAGE_NEW);
    put(p->init, i, state == O2N_RAWPAGE_AFTER_INIT);
    p->when[i] = now;
}

static uint32_t room(const O2nRawPages *p, uint32_t first, uint32_t n)
{
    if (first >= p->cap) {
        return 0;
    }
    return n < p->cap - first ? n : p->cap - first;
}

uint16_t o2n_rawpage_clock(uint64_t ms)
{
    return (uint16_t)(ms / O2N_RAWPAGE_MS);
}

void o2n_rawpage_set(O2nRawPages *p, uint32_t first, uint32_t n, uint32_t state, uint16_t now)
{
    n = room(p, first, n);
    for (uint32_t i = 0; i < n; i++) {
        put_state(p, first + i, state, now);
    }
}

uint32_t o2n_rawpage_swap(O2nRawPages *p, uint32_t page, uint16_t now, uint32_t *since_ms)
{
    *since_ms = 0;
    if (page >= p->cap) {
        return O2N_RAWPAGE_NEW;
    }
    uint32_t was = state_of(p, page);
    if (was != O2N_RAWPAGE_NEW) {
        *since_ms = (uint32_t)(uint16_t)(now - p->when[page]) * O2N_RAWPAGE_MS;
    }
    put_state(p, page, O2N_RAWPAGE_AFTER_SWAP, now);
    return was;
}

void o2n_rawpage_move(O2nRawPages *p, uint32_t to, uint32_t from, uint32_t n)
{
    n = room(p, from, n);
    n = room(p, to, n);
    if (to == from || !n) {
        return;
    }
    if (to < from) {
        for (uint32_t i = 0; i < n; i++) {
            put_state(p, to + i, state_of(p, from + i), p->when[from + i]);
        }
        return;
    }
    for (uint32_t i = n; i-- > 0;) {
        put_state(p, to + i, state_of(p, from + i), p->when[from + i]);
    }
}
