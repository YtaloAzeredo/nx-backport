#include <stdio.h>
#include <string.h>

#include "o2n/core3.h"

#define MS 1000000ull

static int expect(const char *what, long long got, long long want)
{
    if (got != want) {
        printf("%s: %lld, not %lld\n", what, got, want);
        return 1;
    }
    return 0;
}

static int names(void)
{
    int bad = 0;
    O2nCore3Names l;
    memset(&l, 0, sizeof(l));
    bad |= expect("two names", o2n_core3_add(&l, "AK, Foreground Worker"), 1);
    bad |= expect("count", l.n, 2);
    bad |= expect("first", strcmp(l.name[0], "AK"), 0);
    bad |= expect("second keeps its inner space", strcmp(l.name[1], "Foreground Worker"), 0);
    bad |= expect("a later line adds", o2n_core3_add(&l, "  RHIThread  "), 1);
    bad |= expect("count after it", l.n, 3);
    bad |= expect("trimmed", strcmp(l.name[2], "RHIThread"), 0);
    bad |= expect("an empty value", o2n_core3_add(&l, ""), 0);
    bad |= expect("an empty name", o2n_core3_add(&l, "AK,,GameThread"), 0);
    bad |= expect("a trailing comma", o2n_core3_add(&l, "AK,"), 0);
    bad |= expect("blanks only", o2n_core3_add(&l, " , "), 0);
    bad |= expect("a refused line adds nothing", l.n, 3);
    char longest[O2N_CORE3_NAME_LEN + 1];
    memset(longest, 'x', sizeof(longest));
    longest[O2N_CORE3_NAME_LEN - 1] = 0;
    bad |= expect("31 characters", o2n_core3_add(&l, longest), 1);
    longest[O2N_CORE3_NAME_LEN - 1] = 'x';
    longest[O2N_CORE3_NAME_LEN] = 0;
    bad |= expect("32 characters", o2n_core3_add(&l, longest), 0);
    bad |= expect("a control character", o2n_core3_add(&l, "AK\x01"), 0);
    bad |= expect("count before the limit", l.n, 4);
    bad |= expect("four more", o2n_core3_add(&l, "a,b,c,d"), 1);
    bad |= expect("at the limit", l.n, O2N_CORE3_NAMES_MAX);
    bad |= expect("one past it", o2n_core3_add(&l, "e"), 0);
    bad |= expect("still at the limit", l.n, O2N_CORE3_NAMES_MAX);
    return bad;
}

static int matches(void)
{
    int bad = 0;
    O2nCore3Names l;
    memset(&l, 0, sizeof(l));
    o2n_core3_add(&l, "AK, Foreground Worker");
    bad |= expect("AK::AudioMgr", o2n_core3_match(&l, "AK::AudioMgr"), 1);
    bad |= expect("the sink's thread", o2n_core3_match(&l, "AK Audio Sink Wakeup Thread"), 1);
    bad |= expect("a foreground worker", o2n_core3_match(&l, "Foreground Worker #1"), 1);
    bad |= expect("a standby one", o2n_core3_match(&l, "Foreground Worker (Standby #0)"), 1);
    bad |= expect("a background worker", o2n_core3_match(&l, "Background Worker #0"), 0);
    bad |= expect("the game thread", o2n_core3_match(&l, "GameThread"), 0);
    bad |= expect("case counts", o2n_core3_match(&l, "ak::AudioMgr"), 0);
    bad |= expect("shorter than the name", o2n_core3_match(&l, "Foreground"), 0);
    bad |= expect("no name", o2n_core3_match(&l, ""), 0);
    O2nCore3Names none;
    memset(&none, 0, sizeof(none));
    bad |= expect("an empty list", o2n_core3_match(&none, "AK::AudioMgr"), 0);
    return bad;
}

static int masks(void)
{
    int bad = 0;
    bad |= expect("cores 0-2", (long long)o2n_core3_mask(0x7), 0xf);
    bad |= expect("cores 0-1", (long long)o2n_core3_mask(0x3), 0xb);
    bad |= expect("cores 1-2", (long long)o2n_core3_mask(0x6), 0xe);
    bad |= expect("pinned to core 0", (long long)o2n_core3_mask(0x1), 0x1);
    bad |= expect("pinned to core 2", (long long)o2n_core3_mask(0x4), 0x4);
    bad |= expect("core 3 already", (long long)o2n_core3_mask(0xf), 0xf);
    bad |= expect("core 3 only", (long long)o2n_core3_mask(0x8), 0x8);
    bad |= expect("none", (long long)o2n_core3_mask(0), 0);
    return bad;
}

static int name_offset(void)
{
    int bad = 0;
    const uint32_t plain[] = {0xF940D000u, 0xD65F03C0u};
    const uint32_t bti[] = {0xD503245Fu, 0xF940D000u, 0xD65F03C0u};
    const uint32_t first[] = {0xF9400000u, 0xD65F03C0u};
    const uint32_t other_reg[] = {0xF940D001u, 0xD65F03C0u};
    const uint32_t other_base[] = {0xF940D020u, 0xD65F03C0u};
    const uint32_t word[] = {0xB941A000u, 0xD65F03C0u};
    const uint32_t no_ret[] = {0xF940D000u, 0xD503201Fu};
    bad |= expect("ldr x0, [x0, #416]; ret", o2n_core3_name_offset(plain, 2), 416);
    bad |= expect("after bti c", o2n_core3_name_offset(bti, 3), 416);
    bad |= expect("at offset 0", o2n_core3_name_offset(first, 2), -1);
    bad |= expect("into x1", o2n_core3_name_offset(other_reg, 2), -1);
    bad |= expect("from x1", o2n_core3_name_offset(other_base, 2), -1);
    bad |= expect("a 32-bit load", o2n_core3_name_offset(word, 2), -1);
    bad |= expect("no ret", o2n_core3_name_offset(no_ret, 2), -1);
    bad |= expect("cut short", o2n_core3_name_offset(plain, 1), -1);
    bad |= expect("nothing", o2n_core3_name_offset(plain, 0), -1);
    return bad;
}

typedef struct {
    int take, give;
    uint64_t on_ns, off_ns;
} Run;

static Run run(O2nCore3Guard *g, uint64_t *idle, uint64_t *now, uint64_t ms, uint64_t idle_pct)
{
    Run r = {0, 0, 0, 0};
    for (uint64_t t = 0; t < ms; t += 20) {
        bool was_off = g->off;
        *now += 20 * MS;
        *idle += 20 * MS * idle_pct / 100;
        int a = o2n_core3_guard_step(g, *idle, *now);
        if (was_off) {
            r.off_ns += 20 * MS;
        } else {
            r.on_ns += 20 * MS;
        }
        r.take += a == O2N_CORE3_TAKE;
        r.give += a == O2N_CORE3_GIVE;
    }
    return r;
}

static int guard(void)
{
    int bad = 0;
    O2nCore3Guard g;
    memset(&g, 0, sizeof(g));
    uint64_t idle = 5000 * MS, now = 90000 * MS;
    bad |= expect("the first look", o2n_core3_guard_step(&g, idle, now), O2N_CORE3_KEEP);
    Run r = run(&g, &idle, &now, 5000, 41);
    bad |= expect("41% idle: never taken", r.take, 0);
    bad |= expect("41% idle: windows", (long long)g.windows, 50);
    bad |= expect("41% idle: in the sums", (long long)(g.idle_ns * 100 / g.span_ns), 41);
    r = run(&g, &idle, &now, 5000, 5);
    bad |= expect("5% idle: never taken", r.take, 0);
    r = run(&g, &idle, &now, 100, 0);
    bad |= expect("no idle for a window: taken", r.take, 1);
    bad |= expect("taken counted", (long long)g.taken, 1);
    bad |= expect("off", g.off, 1);
    r = run(&g, &idle, &now, 20, 0);
    bad |= expect("given back a look later", r.give, 1);
    bad |= expect("on again", g.off, 0);
    r = run(&g, &idle, &now, 1200, 0);
    bad |= expect("no idle for 1.2 s: taken", r.take, 10);
    bad |= expect("and given back", r.give, 10);
    bad |= expect("on 5 looks of 6", (long long)(r.on_ns * 6 / (r.on_ns + r.off_ns)), 5);
    bad |= expect("ends given back", g.off, 0);
    r = run(&g, &idle, &now, 2000, 30);
    bad |= expect("idle again: not taken", r.take, 0);
    bad |= expect("idle again: nothing to give back", r.give, 0);
    r = run(&g, &idle, &now, 100, 0);
    bad |= expect("busy again: taken", r.take, 1);
    r = run(&g, &idle, &now, 2000, 30);
    bad |= expect("then idle: not taken", r.take, 0);
    bad |= expect("then idle: given back once", r.give, 1);
    memset(&g, 0, sizeof(g));
    bad |= expect("a new guard", o2n_core3_guard_step(&g, 100 * MS, 200 * MS), O2N_CORE3_KEEP);
    bad |= expect("a clock that went back", o2n_core3_guard_step(&g, 50 * MS, 100 * MS),
                  O2N_CORE3_KEEP);
    bad |= expect("more idle than time", o2n_core3_guard_step(&g, 900 * MS, 400 * MS),
                  O2N_CORE3_KEEP);
    bad |= expect("idle counted up to the time", (long long)g.idle_ns, (long long)g.span_ns);
    return bad;
}

int main(void)
{
    int bad = names() | matches() | masks() | name_offset() | guard();
    if (!bad) {
        printf("ok\n");
    }
    return bad;
}
