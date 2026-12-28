#pragma once

#include <stddef.h>
#include <stdint.h>

#define O2N_MAPSITE_DEPTH 24u
#define O2N_MAPSITE_KEY_DEPTH 8u
#define O2N_MAPSITE_SLOTS 512u
#define O2N_MAPSITE_PROBES O2N_MAPSITE_SLOTS

typedef struct {
    uint64_t key;
    uint64_t bytes;
    uint64_t maps;
    uint64_t err_bytes;
    uint64_t err_maps;
    uint32_t ready;
    uint32_t depth;
    uint64_t at[O2N_MAPSITE_DEPTH];
} O2nMapSite;

typedef struct {
    O2nMapSite slot[O2N_MAPSITE_SLOTS];
    uint64_t other_bytes;
    uint64_t other_maps;
    uint64_t evictions;
    uint32_t evicting;
} O2nMapSites;

uint64_t o2n_mapsite_key(const uint64_t *at, uint32_t depth);
void o2n_mapsite_add(O2nMapSites *t, const uint64_t *at, uint32_t depth, uint64_t bytes);
uint32_t o2n_mapsite_top(const O2nMapSites *t, uint32_t *out, uint32_t n);
int o2n_mapsite_selftest(char *err, size_t errsz);
