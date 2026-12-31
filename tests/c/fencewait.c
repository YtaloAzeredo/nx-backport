#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>

#include "o2n/fencewait.h"

typedef struct {
    uint64_t t;
    uint64_t pass_at;
    uint32_t pass_value;
    uint32_t sem;
    uint32_t pauses;
    uint32_t sleeps;
    uint64_t longest_sleep;
    bool stuck;
} Gpu;

static void advance(Gpu *g, uint64_t ns)
{
    g->t += ns;
    if (g->t >= g->pass_at) {
        g->sem = g->pass_value;
    }
}

static uint64_t now_ns(void *ctx)
{
    return ((Gpu *)ctx)->t;
}

static void pause_(void *ctx)
{
    Gpu *g = ctx;
    g->pauses++;
    advance(g, 1000);
}

static void sleep_ns(void *ctx, uint64_t ns)
{
    Gpu *g = ctx;
    g->sleeps++;
    if (ns > g->longest_sleep) {
        g->longest_sleep = ns;
    }
    advance(g, ns);
}

static bool stuck(void *ctx)
{
    return ((Gpu *)ctx)->stuck;
}

static int fails;

static void check(bool ok, const char *what)
{
    if (!ok) {
        printf("FAIL: %s\n", what);
        fails++;
    }
}

static uint32_t run(Gpu *g, uint32_t value, uint64_t timeout, O2nFenceWaitStat *st)
{
    O2nFenceWaitOps ops = {now_ns, pause_, sleep_ns, stuck, g};
    st->looks = 0;
    st->slept_ns = 0;
    return o2n_fence_wait(&g->sem, value, timeout, 20000, 100000, &ops, st);
}

int main(void)
{
    O2nFenceWaitStat st;

    check(o2n_fw_passed(5, 5), "a semaphore at the value has passed");
    check(!o2n_fw_passed(4, 5), "a semaphore below the value has not passed");
    check(o2n_fw_passed(0x10u, 0xFFFFFFF0u), "a semaphore that wrapped past the value has passed");
    check(!o2n_fw_passed(0xFFFFFFF0u, 0x10u), "a value that wrapped is still ahead");

    Gpu a = {.sem = 7, .pass_at = UINT64_MAX};
    check(run(&a, 7, 1000000, &st) == O2N_FW_PASSED, "passed at once");
    check(a.pauses == 0 && a.sleeps == 0 && st.looks == 0, "no spin and no sleep when passed");

    Gpu b = {.sem = 1, .pass_at = UINT64_MAX};
    check(run(&b, 2, 0, &st) == O2N_FW_TIMEOUT, "a wait of no time that has not passed");
    check(b.pauses == 0 && b.sleeps == 0, "a wait of no time neither spins nor sleeps");

    Gpu c = {.sem = 1, .pass_at = 5000, .pass_value = 2};
    check(run(&c, 2, 1000000000ull, &st) == O2N_FW_PASSED, "passes while spinning");
    check(c.sleeps == 0 && st.looks == 0, "no sleep before the spin ends");
    check(c.pauses == 5, "one pause a microsecond until it passed");

    Gpu d = {.sem = 1, .pass_at = 1000000, .pass_value = 2};
    check(run(&d, 2, 1000000000ull, &st) == O2N_FW_PASSED, "passes while sleeping");
    check(d.pauses == 20, "spins for the spin time first");
    check(d.sleeps == 10 && st.looks == 10, "looks every 100 us after the spin");
    check(d.longest_sleep == 100000, "a sleep is one look long");
    check(d.t - 1000000 < 100000, "seen within one look of passing");

    Gpu e = {.sem = 1, .pass_at = UINT64_MAX};
    check(run(&e, 2, 2050000, &st) == O2N_FW_TIMEOUT, "times out when it never passes");
    check(e.t == 2050000, "returns at the timeout, not later");
    check(st.looks == 21 && st.slept_ns == 2030000, "the last sleep is what was left");
    check(e.longest_sleep == 100000, "never sleeps longer than a look");

    Gpu f = {.sem = 1, .pass_at = UINT64_MAX, .stuck = true};
    check(run(&f, 2, 1000000000ull, &st) == O2N_FW_FAILED, "a stuck service fails the wait");
    check(f.pauses == 0 && f.sleeps == 0, "fails without waiting");

    Gpu g = {.sem = 1, .pass_at = 0, .pass_value = 9, .stuck = true};
    g.sem = 9;
    check(run(&g, 9, 1000000000ull, &st) == O2N_FW_PASSED, "a fence that passed counts first");

    Gpu h = {.sem = 0xFFFFFFFEu, .pass_at = 300000, .pass_value = 3};
    check(run(&h, 1, 1000000000ull, &st) == O2N_FW_PASSED, "passes across the wrap");
    check(h.t >= 300000 && h.t < 400000, "waited for the wrap");

    if (fails) {
        return 1;
    }
    printf("ok\n");
    return 0;
}
