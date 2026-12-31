#ifndef O2N_FENCEWAIT_H
#define O2N_FENCEWAIT_H

#include <stdbool.h>
#include <stdint.h>

enum {
    O2N_FW_PASSED,
    O2N_FW_TIMEOUT,
    O2N_FW_FAILED,
};

typedef struct {
    uint64_t (*now_ns)(void *ctx);
    void (*pause)(void *ctx);
    void (*sleep_ns)(void *ctx, uint64_t ns);
    bool (*stuck)(void *ctx);
    void *ctx;
} O2nFenceWaitOps;

typedef struct {
    uint32_t looks;
    uint64_t slept_ns;
} O2nFenceWaitStat;

static inline bool o2n_fw_passed(uint32_t now, uint32_t value)
{
    return (int32_t)(now - value) >= 0;
}

static inline uint32_t o2n_fence_wait(const volatile uint32_t *sem, uint32_t value,
                                      uint64_t timeout_ns, uint64_t spin_ns, uint64_t look_ns,
                                      const O2nFenceWaitOps *ops, O2nFenceWaitStat *st)
{
    uint64_t t0 = ops->now_ns(ops->ctx);
    for (;;) {
        if (o2n_fw_passed(*sem, value)) {
            __atomic_thread_fence(__ATOMIC_ACQUIRE);
            return O2N_FW_PASSED;
        }
        if (ops->stuck(ops->ctx)) {
            return O2N_FW_FAILED;
        }
        uint64_t spent = ops->now_ns(ops->ctx) - t0;
        if (spent >= timeout_ns) {
            return O2N_FW_TIMEOUT;
        }
        if (spent < spin_ns) {
            ops->pause(ops->ctx);
            continue;
        }
        uint64_t left = timeout_ns - spent;
        uint64_t ns = left < look_ns ? left : look_ns;
        st->looks++;
        st->slept_ns += ns;
        ops->sleep_ns(ops->ctx, ns);
    }
}

#endif
