#include "o2n/replay_pace.h"

uint32_t o2n_split_check(uint64_t since, uint32_t lists, bool idle_start, bool cs_open)
{
    if (!lists && idle_start) {
        return since >= O2N_SPLIT_IDLE_TICKS ? O2N_SPLIT_DUE : O2N_SPLIT_NONE;
    }
    uint64_t due = lists ? O2N_SPLIT_NEXT_TICKS : O2N_SPLIT_FIRST_TICKS;
    if (since >= due) {
        return cs_open && since < 2 * due ? O2N_SPLIT_CS_WAIT : O2N_SPLIT_DUE;
    }
    return since >= O2N_SPLIT_DRY_TICKS ? O2N_SPLIT_IF_DRY : O2N_SPLIT_NONE;
}

bool o2n_park_wants(const O2nParkAsk *a)
{
    return a->on && !a->serialize && a->timeout_ns && a->fenced && !a->ahead && !a->passed &&
           a->age_ns < a->timeout_ns;
}

uint32_t o2n_park_answer(bool passed, uint64_t age_ns, uint64_t timeout_ns)
{
    if (passed) {
        return O2N_PARK_SIGNALED;
    }
    return age_ns >= timeout_ns ? O2N_PARK_TIMEOUT : O2N_PARK_WAIT;
}

uint64_t o2n_park_slice_ns(uint64_t age_ns, uint64_t timeout_ns, uint64_t slice_ns)
{
    if (age_ns >= timeout_ns) {
        return 0;
    }
    uint64_t left = timeout_ns - age_ns;
    return left < slice_ns ? left : slice_ns;
}

bool o2n_bc_control_frame(uint64_t frame)
{
    return frame % O2N_BC_CONTROL_EVERY == O2N_BC_CONTROL_EVERY / 2 + 1;
}
