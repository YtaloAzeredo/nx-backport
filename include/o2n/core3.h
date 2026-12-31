#ifndef O2N_CORE3_H
#define O2N_CORE3_H

#include <stdbool.h>
#include <stdint.h>

#define O2N_SDK_THREAD_NAME_POINTER "_ZN2nn2os20GetThreadNamePointerEPKNS0_10ThreadTypeE"

#define O2N_CORE3_NAMES_MAX 8
#define O2N_CORE3_NAME_LEN 32

typedef struct {
    char name[O2N_CORE3_NAMES_MAX][O2N_CORE3_NAME_LEN];
    uint32_t n;
} O2nCore3Names;

bool o2n_core3_add(O2nCore3Names *l, const char *val);
bool o2n_core3_match(const O2nCore3Names *l, const char *name);
uint64_t o2n_core3_mask(uint64_t mask);
int32_t o2n_core3_name_offset(const uint32_t *code, uint32_t words);

#define O2N_CORE3_WINDOW_NS 100000000ull
#define O2N_CORE3_BACK_NS 20000000ull
#define O2N_CORE3_IDLE_MIN_PCT 5u

enum { O2N_CORE3_KEEP = 0, O2N_CORE3_TAKE = 1, O2N_CORE3_GIVE = 2 };

typedef struct {
    bool have, off;
    uint64_t last_idle_ns, last_ns;
    uint64_t win_idle_ns, win_ns;
    uint64_t off_ns;
    uint64_t windows, taken;
    uint64_t idle_ns, span_ns;
} O2nCore3Guard;

int o2n_core3_guard_step(O2nCore3Guard *g, uint64_t idle_ns, uint64_t now_ns);

#endif
