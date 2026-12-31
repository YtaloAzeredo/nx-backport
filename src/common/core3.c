#include "o2n/core3.h"

#define APP_CORES 0x7ull
#define CORE3 0x8ull

static bool blank(char c)
{
    return c == ' ' || c == '\t';
}

static const char *item(const char *s, const char **start, uint32_t *len)
{
    while (blank(*s)) {
        s++;
    }
    const char *e = s;
    while (*e && *e != ',') {
        e++;
    }
    const char *end = e;
    while (end > s && blank(end[-1])) {
        end--;
    }
    *start = s;
    *len = (uint32_t)(end - s);
    return e;
}

bool o2n_core3_add(O2nCore3Names *l, const char *val)
{
    for (int pass = 0; pass < 2; pass++) {
        uint32_t n = l->n;
        const char *s = val;
        for (;;) {
            const char *p;
            uint32_t len;
            const char *e = item(s, &p, &len);
            if (pass == 0) {
                if (len == 0 || len >= O2N_CORE3_NAME_LEN || n >= O2N_CORE3_NAMES_MAX) {
                    return false;
                }
                for (uint32_t i = 0; i < len; i++) {
                    if (p[i] < 0x20 || p[i] > 0x7E) {
                        return false;
                    }
                }
            } else {
                for (uint32_t i = 0; i < len; i++) {
                    l->name[n][i] = p[i];
                }
                l->name[n][len] = 0;
            }
            n++;
            if (!*e) {
                break;
            }
            s = e + 1;
        }
        if (pass == 1) {
            l->n = n;
        }
    }
    return true;
}

bool o2n_core3_match(const O2nCore3Names *l, const char *name)
{
    for (uint32_t k = 0; k < l->n && name[0]; k++) {
        const char *p = l->name[k];
        uint32_t i = 0;
        while (p[i] && name[i] == p[i]) {
            i++;
        }
        if (!p[i]) {
            return true;
        }
    }
    return false;
}

uint64_t o2n_core3_mask(uint64_t mask)
{
    return __builtin_popcountll(mask & APP_CORES) >= 2 ? mask | CORE3 : mask;
}

int32_t o2n_core3_name_offset(const uint32_t *code, uint32_t words)
{
    uint32_t i = 0;
    while (i < words && (code[i] & 0xFFFFF01Fu) == 0xD503201Fu) {
        i++;
    }
    if (i + 2 > words || (code[i] & 0xFFC003FFu) != 0xF9400000u) {
        return -1;
    }
    uint32_t ret = code[i + 1];
    if (ret != 0xD65F03C0u && ret != 0xD65F0BFFu && ret != 0xD65F0FFFu) {
        return -1;
    }
    int32_t off = (int32_t)(((code[i] >> 10) & 0xFFFu) * 8u);
    return off > 0 ? off : -1;
}

int o2n_core3_guard_step(O2nCore3Guard *g, uint64_t idle_ns, uint64_t now_ns)
{
    if (!g->have) {
        g->have = true;
        g->last_idle_ns = idle_ns;
        g->last_ns = now_ns;
        return O2N_CORE3_KEEP;
    }
    uint64_t dt = now_ns > g->last_ns ? now_ns - g->last_ns : 0;
    uint64_t di = idle_ns > g->last_idle_ns ? idle_ns - g->last_idle_ns : 0;
    if (di > dt) {
        di = dt;
    }
    g->last_idle_ns = idle_ns;
    g->last_ns = now_ns;
    g->idle_ns += di;
    g->span_ns += dt;
    if (g->off) {
        g->off_ns += dt;
        if (g->off_ns < O2N_CORE3_BACK_NS) {
            return O2N_CORE3_KEEP;
        }
        g->off = false;
        g->win_idle_ns = 0;
        g->win_ns = 0;
        return O2N_CORE3_GIVE;
    }
    g->win_idle_ns += di;
    g->win_ns += dt;
    if (g->win_ns < O2N_CORE3_WINDOW_NS) {
        return O2N_CORE3_KEEP;
    }
    g->windows++;
    bool short_idle = g->win_idle_ns * 100u < g->win_ns * O2N_CORE3_IDLE_MIN_PCT;
    g->win_idle_ns = 0;
    g->win_ns = 0;
    if (!short_idle) {
        return O2N_CORE3_KEEP;
    }
    g->off = true;
    g->off_ns = 0;
    g->taken++;
    return O2N_CORE3_TAKE;
}
