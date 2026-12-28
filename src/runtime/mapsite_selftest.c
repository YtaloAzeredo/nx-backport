#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "o2n/log.h"
#include "o2n/mapsite.h"

static int fail(char *err, size_t errsz, const char *what)
{
    snprintf(err, errsz, "game memory by caller: %s", what);
    O2N_ERR("selftest: %s", err);
    return -1;
}

static void chain(uint64_t *at, uint32_t n, uint64_t seed)
{
    for (uint32_t i = 0; i < n; i++) {
        at[i] = 0x8000000000ull + seed * 0x10000ull + i * 4u;
    }
}

static const O2nMapSite *find(const O2nMapSites *t, const uint64_t *at, uint32_t depth)
{
    uint64_t key = o2n_mapsite_key(at, depth);
    for (uint32_t i = 0; i < O2N_MAPSITE_SLOTS; i++) {
        if (t->slot[i].ready && t->slot[i].key == key) {
            return &t->slot[i];
        }
    }
    return NULL;
}

static uint32_t used(const O2nMapSites *t)
{
    uint32_t n = 0;
    for (uint32_t i = 0; i < O2N_MAPSITE_SLOTS; i++) {
        n += t->slot[i].ready != 0;
    }
    return n;
}

static int run(O2nMapSites *t, char *err, size_t errsz)
{
    uint64_t a[32], b[32], c[32], e[32];
    chain(a, 32, 1);
    chain(e, 32, 2);
    chain(b, 32, 1);
    b[O2N_MAPSITE_KEY_DEPTH + 2] ^= 0x100;
    chain(c, 32, 1);
    c[3] ^= 0x100;
    if (o2n_mapsite_key(a, 0) == 0 || o2n_mapsite_key(a, 20) == 0) {
        return fail(err, errsz, "a chain's key is 0, the empty slot's");
    }
    if (o2n_mapsite_key(a, 20) != o2n_mapsite_key(b, 20) ||
        o2n_mapsite_key(a, 20) == o2n_mapsite_key(c, 20) ||
        o2n_mapsite_key(a, 20) == o2n_mapsite_key(a, O2N_MAPSITE_KEY_DEPTH - 2) ||
        o2n_mapsite_key(a, 20) != o2n_mapsite_key(a, O2N_MAPSITE_KEY_DEPTH + 2)) {
        return fail(err, errsz, "the key does not follow the first frames and the depth");
    }
    o2n_mapsite_add(t, a, 20, 0x10000);
    o2n_mapsite_add(t, a, 20, 0x30000);
    o2n_mapsite_add(t, b, 20, 0x5000);
    const O2nMapSite *s = find(t, a, 20);
    if (!s || used(t) != 1 || s->bytes != 0x45000 || s->maps != 3 || s->depth != 20 ||
        memcmp(s->at, a, 20 * sizeof(a[0])) != 0) {
        return fail(err, errsz, "one chain's maps are not summed in one slot with its frames");
    }
    o2n_mapsite_add(t, c, 20, 0x2000);
    o2n_mapsite_add(t, e, 30, 0x100000);
    const O2nMapSite *sc = find(t, c, 20), *sd = find(t, e, 30);
    if (!sc || !sd || used(t) != 3 || sc->bytes != 0x2000 || sc->maps != 1 ||
        sd->depth != O2N_MAPSITE_DEPTH || sd->bytes != 0x100000 ||
        memcmp(sd->at, e, O2N_MAPSITE_DEPTH * sizeof(e[0])) != 0) {
        return fail(err, errsz, "a new chain does not get its own slot, or a deep one is not cut");
    }
    uint32_t top[4];
    memset(top, 0xff, sizeof(top));
    if (o2n_mapsite_top(t, top, 2) != 2 || &t->slot[top[0]] != sd || &t->slot[top[1]] != s ||
        top[2] != 0xffffffffu) {
        return fail(err, errsz, "the top two are not the largest first");
    }
    if (o2n_mapsite_top(t, top, 4) != 3 || &t->slot[top[2]] != sc) {
        return fail(err, errsz, "the top list does not stop at the chains seen");
    }
    uint64_t total = 0x45000 + 0x2000 + 0x100000;
    for (uint32_t i = 0; i < O2N_MAPSITE_SLOTS + 40; i++) {
        uint64_t d[8];
        chain(d, 8, 100 + i);
        o2n_mapsite_add(t, d, 8, 0x1000);
        total += 0x1000;
    }
    uint64_t sum = t->other_bytes, maps = t->other_maps;
    for (uint32_t i = 0; i < O2N_MAPSITE_SLOTS; i++) {
        sum += t->slot[i].bytes;
        maps += t->slot[i].maps;
    }
    if (used(t) != O2N_MAPSITE_SLOTS || sum != total || maps != 5 + O2N_MAPSITE_SLOTS + 40) {
        return fail(err, errsz, "a full table loses bytes");
    }
    if (t->evictions != 40 + 3 || !find(t, c, 20) || find(t, c, 20)->err_bytes != 0) {
        return fail(err, errsz, "a full table does not take the place of its smallest chains");
    }
    o2n_mapsite_add(t, a, 20, 0x1000);
    if (s->bytes != 0x46000) {
        return fail(err, errsz, "a full table does not keep adding to a chain it has");
    }
    uint64_t h[32];
    chain(h, 32, 7);
    for (uint32_t i = 0; i < 100; i++) {
        uint64_t d[8];
        chain(d, 8, 1000 + i);
        o2n_mapsite_add(t, d, 8, 0x1000);
        if (i % 10 == 0) {
            o2n_mapsite_add(t, h, 12, 0x10000);
        }
    }
    const O2nMapSite *sh = find(t, h, 12);
    if (o2n_mapsite_top(t, top, 3) != 3 || &t->slot[top[0]] != sd || &t->slot[top[1]] != sh ||
        sh->bytes != 0xa1000 || sh->err_bytes != 0x1000 || sh->maps != 11 || sh->err_maps != 1) {
        return fail(err, errsz, "a chain that grows after the table filled is not kept with "
                                "what it may hold of others");
    }
    return 0;
}

int o2n_mapsite_selftest(char *err, size_t errsz)
{
    O2nMapSites *t = calloc(1, sizeof(*t));
    if (!t) {
        return fail(err, errsz, "no memory for the test's table");
    }
    int rc = run(t, err, errsz);
    free(t);
    if (rc == 0) {
        O2N_INFO("selftest: game memory by caller: chains, depth cut, top list, a full table "
                 "and its smallest chains given up ok");
    }
    return rc;
}
