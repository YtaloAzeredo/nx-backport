#include "o2n/report_ring.h"

uint32_t o2n_report_admit(uint32_t used, uint32_t keep, bool ns)
{
    if (ns) {
        return used >= O2N_REPORT_RING ? O2N_REPORT_EVICT : O2N_REPORT_TAKE;
    }
    if (keep >= O2N_REPORT_RING || used >= O2N_REPORT_RING - keep) {
        return O2N_REPORT_SKIP;
    }
    return O2N_REPORT_TAKE;
}
