#include "o2n/ubo_sbuf.h"

bool o2n_ubo_sbuf_read(const uint32_t *words, uint32_t nwords, uint32_t idx, uint64_t *addr,
                       uint32_t *size)
{
    *addr = 0;
    *size = 0;
    uint64_t w = (uint64_t)idx * 2u;
    if (!words || w + 3u > nwords) {
        return false;
    }
    *addr = (uint64_t)words[w] | (uint64_t)words[w + 1] << 32;
    *size = words[w + 2];
    return *addr != 0;
}

bool o2n_ubo_sbuf_shader_pool(uint64_t addr, uint32_t pools, uint32_t *slot, uint64_t *off)
{
    uint64_t lo = (1ull << 40) + (1ull << 32);
    uint64_t hi = (1ull << 40) + (((uint64_t)pools + 1u) << 32);
    if (addr < lo || addr >= hi) {
        return false;
    }
    *slot = (uint32_t)((addr - (1ull << 40)) >> 32);
    *off = addr & 0xFFFFFFFFull;
    return true;
}

uint32_t o2n_ubo_sbuf_words(uint32_t idx)
{
    return idx * 2u + 3u;
}
