#ifndef O2N_REPLAY_PACE_H
#define O2N_REPLAY_PACE_H

#include <stdbool.h>
#include <stdint.h>

#define O2N_SPLIT_FIRST_TICKS 9600u
#define O2N_SPLIT_NEXT_TICKS 28800u
#define O2N_SPLIT_DRY_TICKS 5760u
#define O2N_SPLIT_IDLE_TICKS 1920u
#define O2N_PARK_SLICE_NS 100000u
#define O2N_BC_CONTROL_EVERY 8u

enum {
    O2N_SPLIT_NONE,
    O2N_SPLIT_IF_DRY,
    O2N_SPLIT_CS_WAIT,
    O2N_SPLIT_DUE,
};

enum {
    O2N_PARK_WAIT,
    O2N_PARK_SIGNALED,
    O2N_PARK_TIMEOUT,
};

typedef struct {
    bool on;
    bool serialize;
    bool fenced;
    bool ahead;
    bool passed;
    uint64_t timeout_ns;
    uint64_t age_ns;
} O2nParkAsk;

uint32_t o2n_split_check(uint64_t since, uint32_t lists, bool idle_start, bool cs_open);
bool o2n_park_wants(const O2nParkAsk *a);
uint32_t o2n_park_answer(bool passed, uint64_t age_ns, uint64_t timeout_ns);
uint64_t o2n_park_slice_ns(uint64_t age_ns, uint64_t timeout_ns, uint64_t slice_ns);
bool o2n_bc_control_frame(uint64_t frame);

#endif
