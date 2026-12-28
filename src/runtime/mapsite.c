#include "o2n/mapsite.h"

#include <stdbool.h>

uint64_t o2n_mapsite_key(const uint64_t *at, uint32_t depth)
{
    uint32_t n = depth < O2N_MAPSITE_KEY_DEPTH ? depth : O2N_MAPSITE_KEY_DEPTH;
    uint64_t h = 0xcbf29ce484222325ull ^ n;
    for (uint32_t i = 0; i < n; i++) {
        uint64_t v = at[i];
        for (int b = 0; b < 8; b++) {
            h = (h ^ (v & 0xffu)) * 0x100000001b3ull;
            v >>= 8;
        }
    }
    return h ? h : 1;
}

static void take_smallest(O2nMapSites *t, uint64_t key, const uint64_t *at, uint32_t depth,
                          uint64_t bytes)
{
    uint32_t idle = 0;
    if (!__atomic_compare_exchange_n(&t->evicting, &idle, 1u, false, __ATOMIC_ACQUIRE,
                                     __ATOMIC_RELAXED)) {
        __atomic_add_fetch(&t->other_bytes, bytes, __ATOMIC_RELAXED);
        __atomic_add_fetch(&t->other_maps, 1, __ATOMIC_RELAXED);
        return;
    }
    uint32_t least = O2N_MAPSITE_SLOTS;
    uint64_t low = 0;
    for (uint32_t i = 0; i < O2N_MAPSITE_SLOTS; i++) {
        const O2nMapSite *s = &t->slot[i];
        uint64_t b = __atomic_load_n(&s->bytes, __ATOMIC_RELAXED);
        if (__atomic_load_n(&s->ready, __ATOMIC_ACQUIRE) &&
            (least == O2N_MAPSITE_SLOTS || b < low)) {
            least = i;
            low = b;
        }
    }
    if (least == O2N_MAPSITE_SLOTS) {
        __atomic_add_fetch(&t->other_bytes, bytes, __ATOMIC_RELAXED);
        __atomic_add_fetch(&t->other_maps, 1, __ATOMIC_RELAXED);
        __atomic_store_n(&t->evicting, 0u, __ATOMIC_RELEASE);
        return;
    }
    O2nMapSite *s = &t->slot[least];
    __atomic_store_n(&s->ready, 0u, __ATOMIC_RELEASE);
    uint64_t maps = __atomic_load_n(&s->maps, __ATOMIC_RELAXED);
    __atomic_store_n(&s->err_bytes, low, __ATOMIC_RELAXED);
    __atomic_store_n(&s->err_maps, maps, __ATOMIC_RELAXED);
    __atomic_store_n(&s->bytes, low + bytes, __ATOMIC_RELAXED);
    __atomic_store_n(&s->maps, maps + 1, __ATOMIC_RELAXED);
    uint32_t d = depth < O2N_MAPSITE_DEPTH ? depth : O2N_MAPSITE_DEPTH;
    for (uint32_t j = 0; j < d; j++) {
        s->at[j] = at[j];
    }
    s->depth = d;
    __atomic_store_n(&s->key, key, __ATOMIC_RELEASE);
    __atomic_store_n(&s->ready, 1u, __ATOMIC_RELEASE);
    __atomic_add_fetch(&t->evictions, 1, __ATOMIC_RELAXED);
    __atomic_store_n(&t->evicting, 0u, __ATOMIC_RELEASE);
}

void o2n_mapsite_add(O2nMapSites *t, const uint64_t *at, uint32_t depth, uint64_t bytes)
{
    uint64_t key = o2n_mapsite_key(at, depth);
    uint32_t i = (uint32_t)key & (O2N_MAPSITE_SLOTS - 1u);
    for (uint32_t p = 0; p < O2N_MAPSITE_PROBES; p++, i = (i + 1u) & (O2N_MAPSITE_SLOTS - 1u)) {
        O2nMapSite *s = &t->slot[i];
        uint64_t k = __atomic_load_n(&s->key, __ATOMIC_ACQUIRE);
        if (k == 0) {
            if (__atomic_compare_exchange_n(&s->key, &k, key, false, __ATOMIC_ACQ_REL,
                                            __ATOMIC_ACQUIRE)) {
                uint32_t d = depth < O2N_MAPSITE_DEPTH ? depth : O2N_MAPSITE_DEPTH;
                for (uint32_t j = 0; j < d; j++) {
                    s->at[j] = at[j];
                }
                s->depth = d;
                __atomic_store_n(&s->ready, 1u, __ATOMIC_RELEASE);
                k = key;
            }
        }
        if (k == key) {
            __atomic_add_fetch(&s->bytes, bytes, __ATOMIC_RELAXED);
            __atomic_add_fetch(&s->maps, 1, __ATOMIC_RELAXED);
            return;
        }
    }
    take_smallest(t, key, at, depth, bytes);
}

uint32_t o2n_mapsite_top(const O2nMapSites *t, uint32_t *out, uint32_t n)
{
    uint32_t got = 0;
    while (got < n) {
        uint32_t best = O2N_MAPSITE_SLOTS;
        uint64_t most = 0;
        for (uint32_t i = 0; i < O2N_MAPSITE_SLOTS; i++) {
            const O2nMapSite *s = &t->slot[i];
            uint64_t b = __atomic_load_n(&s->bytes, __ATOMIC_RELAXED);
            if (!__atomic_load_n(&s->ready, __ATOMIC_ACQUIRE) || b == 0 || b < most ||
                (b == most && best < i)) {
                continue;
            }
            bool taken = false;
            for (uint32_t j = 0; j < got && !taken; j++) {
                taken = out[j] == i;
            }
            if (!taken) {
                best = i;
                most = b;
            }
        }
        if (best == O2N_MAPSITE_SLOTS) {
            break;
        }
        out[got++] = best;
    }
    return got;
}
