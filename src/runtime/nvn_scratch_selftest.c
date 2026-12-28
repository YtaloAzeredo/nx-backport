#include <stdio.h>
#include "o2n/gfx.h"
#include "o2n/log.h"

typedef struct {
    uint32_t packs, need, want;
    const char *what;
} ScratchCase;

static const ScratchCase k_cases[] = {
    {0, 0, 0x1a000, "no pack opened"},
    {1, 0, 0x2000, "a pack whose graphics modules need no scratch"},
    {3, 0, 0x2000, "three parts whose graphics modules need no scratch"},
    {1, 0x1ff, 0x2000, "a need below the other queues' scratch"},
    {1, 0x2001, 0x2200, "a need between alignment steps"},
    {1, 0x1a000, 0x1a000, "an older pack that does not say"},
    {2, 0x30000, 0x20000, "a need above the ceiling"},
};

int o2n_nvn_scratch_selftest(char *err, size_t errsz)
{
    for (size_t i = 0; i < sizeof(k_cases) / sizeof(k_cases[0]); i++) {
        const ScratchCase *c = &k_cases[i];
        uint32_t got = o2n_nvn_queue_scratch(c->packs, c->need);
        if (got != c->want) {
            snprintf(err, errsz, "first queue scratch for %s: 0x%x per warp, not 0x%x", c->what,
                     (unsigned)got, (unsigned)c->want);
            O2N_ERR("selftest: %s", err);
            return -1;
        }
    }
    O2N_INFO("selftest: first queue scratch: %u cases ok",
             (unsigned)(sizeof(k_cases) / sizeof(k_cases[0])));
    return 0;
}
