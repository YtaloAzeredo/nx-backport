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

static void mark(O2nMapSites *t, const O2nMapSite *s, uint64_t addr, uint64_t size);

static void take_smallest(O2nMapSites *t, uint64_t key, const uint64_t *at, uint32_t depth,
                          uint64_t addr, uint64_t size, uint64_t bytes)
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
    __atomic_add_fetch(&s->gen, 1u, __ATOMIC_RELAXED);
    __atomic_store_n(&s->big, bytes, __ATOMIC_RELAXED);
    __atomic_store_n(&s->key, key, __ATOMIC_RELEASE);
    __atomic_store_n(&s->ready, 1u, __ATOMIC_RELEASE);
    mark(t, s, addr, size);
    __atomic_add_fetch(&t->evictions, 1, __ATOMIC_RELAXED);
    __atomic_store_n(&t->evicting, 0u, __ATOMIC_RELEASE);
}

#define TAG_SLOT_MASK ((1u << O2N_MAPSITE_TAG_SLOT_BITS) - 1u)
#define TAG_GEN_MASK ((1u << (16u - O2N_MAPSITE_TAG_SLOT_BITS)) - 1u)

void o2n_mapsite_own(O2nMapSites *t, uint16_t *owner, uint64_t base, uint64_t chunks)
{
    t->own_base = base;
    t->own_chunks = chunks;
    __atomic_store_n(&t->owner, owner, __ATOMIC_RELEASE);
}

static uint16_t tag_of(const O2nMapSites *t, const O2nMapSite *s)
{
    uint32_t i = (uint32_t)(s - t->slot);
    uint32_t gen = __atomic_load_n(&s->gen, __ATOMIC_RELAXED) & TAG_GEN_MASK;
    return (uint16_t)((i + 1u) | (gen << O2N_MAPSITE_TAG_SLOT_BITS));
}

static bool own_range(const O2nMapSites *t, uint64_t addr, uint64_t size, uint64_t *first,
                      uint64_t *last)
{
    if (!size || addr < t->own_base) {
        return false;
    }
    uint64_t lo = (addr - t->own_base) >> O2N_MAPSITE_CHUNK_SHIFT;
    uint64_t hi = (addr - t->own_base + size - 1u) >> O2N_MAPSITE_CHUNK_SHIFT;
    if (lo >= t->own_chunks) {
        return false;
    }
    *first = lo;
    *last = hi < t->own_chunks ? hi : t->own_chunks - 1u;
    return true;
}

static void mark(O2nMapSites *t, const O2nMapSite *s, uint64_t addr, uint64_t size)
{
    uint16_t *owner = __atomic_load_n(&t->owner, __ATOMIC_ACQUIRE);
    uint64_t lo, hi;
    if (!owner || !own_range(t, addr, size, &lo, &hi)) {
        return;
    }
    uint16_t tag = tag_of(t, s);
    for (uint64_t c = lo; c <= hi; c++) {
        uint16_t none = 0;
        __atomic_compare_exchange_n(&owner[c], &none, tag, false, __ATOMIC_RELAXED,
                                    __ATOMIC_RELAXED);
    }
}

static void lose(O2nMapSites *t, uint64_t bytes)
{
    __atomic_add_fetch(&t->lost_bytes, bytes, __ATOMIC_RELAXED);
    __atomic_add_fetch(&t->lost_frees, 1, __ATOMIC_RELAXED);
}

void o2n_mapsite_free(O2nMapSites *t, uint64_t addr, uint64_t size, uint64_t gone)
{
    uint16_t *owner = __atomic_load_n(&t->owner, __ATOMIC_ACQUIRE);
    uint64_t lo, hi;
    if (!owner || !own_range(t, addr, size, &lo, &hi)) {
        lose(t, gone);
        return;
    }
    uint64_t left = gone, nobody = 0;
    uint32_t last = O2N_MAPSITE_SLOTS;
    for (uint64_t c = lo; c <= hi; c++) {
        uint64_t cs = t->own_base + (c << O2N_MAPSITE_CHUNK_SHIFT);
        uint64_t ce = cs + (1ull << O2N_MAPSITE_CHUNK_SHIFT);
        uint64_t from = addr > cs ? addr : cs, to = addr + size < ce ? addr + size : ce;
        uint64_t n = to - from < left ? to - from : left;
        left -= n;
        uint16_t tag = __atomic_exchange_n(&owner[c], (uint16_t)0, __ATOMIC_RELAXED);
        uint32_t i = (tag & TAG_SLOT_MASK) ? (tag & TAG_SLOT_MASK) - 1u : O2N_MAPSITE_SLOTS;
        O2nMapSite *s = i < O2N_MAPSITE_SLOTS ? &t->slot[i] : NULL;
        if (!s || !__atomic_load_n(&s->ready, __ATOMIC_ACQUIRE) || tag_of(t, s) != tag) {
            nobody += n;
            continue;
        }
        __atomic_add_fetch(&s->freed, n, __ATOMIC_RELAXED);
        if (i != last) {
            __atomic_add_fetch(&s->frees, 1, __ATOMIC_RELAXED);
            last = i;
        }
    }
    nobody += left;
    if (nobody) {
        lose(t, nobody);
    }
}

static void note_big(O2nMapSite *s, uint64_t bytes)
{
    uint64_t big = __atomic_load_n(&s->big, __ATOMIC_RELAXED);
    while (bytes > big && !__atomic_compare_exchange_n(&s->big, &big, bytes, true,
                                                       __ATOMIC_RELAXED, __ATOMIC_RELAXED)) {
    }
}

void o2n_mapsite_add(O2nMapSites *t, const uint64_t *at, uint32_t depth, uint64_t addr,
                     uint64_t size, uint64_t bytes)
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
            note_big(s, bytes);
            mark(t, s, addr, size);
            return;
        }
    }
    take_smallest(t, key, at, depth, addr, size, bytes);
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
