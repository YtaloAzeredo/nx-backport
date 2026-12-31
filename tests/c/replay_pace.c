#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>

#include "o2n/replay_pace.h"

static int failures;

static void expect(bool ok, const char *what)
{
    if (!ok) {
        printf("FAIL %s\n", what);
        failures++;
    }
}

static O2nParkAsk ask(void)
{
    O2nParkAsk a = {0};
    a.on = true;
    a.fenced = true;
    a.timeout_ns = 2000000u;
    a.age_ns = 0;
    return a;
}

static void test_park_wants(void)
{
    O2nParkAsk a = ask();
    expect(o2n_park_wants(&a), "a timed wait for a fence the GPU has not passed parks");
    a = ask();
    a.on = false;
    expect(!o2n_park_wants(&a), "off never parks");
    a = ask();
    a.serialize = true;
    expect(!o2n_park_wants(&a), "gpu_serialize never parks");
    a = ask();
    a.timeout_ns = 0;
    expect(!o2n_park_wants(&a), "a wait of no time is answered at once");
    a = ask();
    a.fenced = false;
    expect(!o2n_park_wants(&a), "a sync not fenced on a queue is answered at once");
    a = ask();
    a.passed = true;
    expect(!o2n_park_wants(&a), "a fence already passed is answered at once");
    a = ask();
    a.ahead = true;
    expect(!o2n_park_wants(&a), "a sync answered ahead is answered at once");
    a = ask();
    a.age_ns = a.timeout_ns;
    expect(!o2n_park_wants(&a), "a wait whose time is up is answered at once");
    a = ask();
    a.age_ns = a.timeout_ns - 1;
    expect(o2n_park_wants(&a), "a wait with time left parks");
}

static void test_park_answer(void)
{
    expect(o2n_park_answer(false, 0, 2000000u) == O2N_PARK_WAIT, "no answer before the fence");
    expect(o2n_park_answer(true, 0, 2000000u) == O2N_PARK_SIGNALED, "signalled once passed");
    expect(o2n_park_answer(true, 3000000u, 2000000u) == O2N_PARK_SIGNALED,
           "a fence passed by the time is up is still signalled");
    expect(o2n_park_answer(false, 2000000u, 2000000u) == O2N_PARK_TIMEOUT,
           "timed out once the time is up");
    expect(o2n_park_answer(false, 1999999u, 2000000u) == O2N_PARK_WAIT,
           "still waiting just before the time is up");
}

static void test_park_slice(void)
{
    expect(o2n_park_slice_ns(0, 2000000u, O2N_PARK_SLICE_NS) == O2N_PARK_SLICE_NS,
           "a full slice while much time is left");
    expect(o2n_park_slice_ns(1950000u, 2000000u, O2N_PARK_SLICE_NS) == 50000u,
           "the rest of the time when it is shorter than a slice");
    expect(o2n_park_slice_ns(2000000u, 2000000u, O2N_PARK_SLICE_NS) == 0, "none once it is up");
    expect(o2n_park_slice_ns(2500000u, 2000000u, O2N_PARK_SLICE_NS) == 0, "none past it");
}

static void test_split_check(void)
{
    expect(o2n_split_check(0, 0, false, false) == O2N_SPLIT_NONE, "nothing at the start");
    expect(o2n_split_check(O2N_SPLIT_DRY_TICKS - 1, 0, false, false) == O2N_SPLIT_NONE,
           "nothing before the dry time");
    expect(o2n_split_check(O2N_SPLIT_DRY_TICKS, 0, false, false) == O2N_SPLIT_IF_DRY,
           "the dry time asks whether the GPU is done");
    expect(o2n_split_check(O2N_SPLIT_FIRST_TICKS, 0, false, false) == O2N_SPLIT_DUE,
           "the first list after its time");
    expect(o2n_split_check(O2N_SPLIT_FIRST_TICKS, 1, false, false) == O2N_SPLIT_IF_DRY,
           "a later list waits for the longer time unless the GPU is done");
    expect(o2n_split_check(O2N_SPLIT_NEXT_TICKS, 1, false, false) == O2N_SPLIT_DUE,
           "a later list after its time");
    expect(o2n_split_check(O2N_SPLIT_IDLE_TICKS - 1, 0, true, false) == O2N_SPLIT_NONE,
           "a submit begun on an idle GPU waits a little first");
    expect(o2n_split_check(O2N_SPLIT_IDLE_TICKS, 0, true, false) == O2N_SPLIT_DUE,
           "a submit begun on an idle GPU sends its first list sooner");
    expect(o2n_split_check(O2N_SPLIT_IDLE_TICKS, 1, true, false) == O2N_SPLIT_NONE,
           "only the first list of such a submit is sooner");
    expect(O2N_SPLIT_IDLE_TICKS < O2N_SPLIT_DRY_TICKS, "the idle start is the soonest");
}

static void test_split_compute(void)
{
    expect(o2n_split_check(O2N_SPLIT_FIRST_TICKS, 0, false, true) == O2N_SPLIT_CS_WAIT,
           "a list due after compute work waits for a draw or a barrier unless the GPU is done");
    expect(o2n_split_check(2 * O2N_SPLIT_FIRST_TICKS - 1, 0, false, true) == O2N_SPLIT_CS_WAIT,
           "it waits up to twice its time");
    expect(o2n_split_check(2 * O2N_SPLIT_FIRST_TICKS, 0, false, true) == O2N_SPLIT_DUE,
           "then it goes with the compute wait");
    expect(o2n_split_check(O2N_SPLIT_DRY_TICKS, 0, false, true) == O2N_SPLIT_IF_DRY,
           "before its time compute work changes nothing");
    expect(o2n_split_check(O2N_SPLIT_IDLE_TICKS, 0, true, true) == O2N_SPLIT_DUE,
           "an idle GPU gets the first list even after compute work");
}

static void test_bc_control(void)
{
    uint32_t off = 0;
    for (uint64_t f = 0; f < 8u * O2N_BC_CONTROL_EVERY; f++) {
        off += o2n_bc_control_frame(f);
    }
    expect(off == 8, "one frame in O2N_BC_CONTROL_EVERY is a control frame");
    expect(!o2n_bc_control_frame(0), "not the first frame");
    expect(o2n_bc_control_frame(O2N_BC_CONTROL_EVERY / 2 + 1) !=
               o2n_bc_control_frame(O2N_BC_CONTROL_EVERY / 2 + 2),
           "control frames are single frames");
}

int main(void)
{
    test_park_wants();
    test_park_answer();
    test_park_slice();
    test_split_check();
    test_split_compute();
    test_bc_control();
    if (failures) {
        return 1;
    }
    printf("ok\n");
    return 0;
}
