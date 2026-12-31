#ifndef O2N_REPORT_RING_H
#define O2N_REPORT_RING_H

#include <stdbool.h>
#include <stdint.h>

#define O2N_REPORT_RING 256u
#define O2N_REPORT_KEEP 128u

enum {
    O2N_REPORT_TAKE,
    O2N_REPORT_SKIP,
    O2N_REPORT_EVICT,
};

uint32_t o2n_report_admit(uint32_t used, uint32_t keep, bool ns);

#endif
