#ifndef O2N_WAITWORD_H
#define O2N_WAITWORD_H

#include <stdbool.h>
#include <stdint.h>

static inline bool o2n_ww_bump(uint32_t *word, const uint32_t *sleeping)
{
    __atomic_add_fetch(word, 1, __ATOMIC_SEQ_CST);
    return __atomic_load_n(sleeping, __ATOMIC_SEQ_CST) != 0;
}

static inline bool o2n_ww_publish(uint32_t *word, uint32_t value, const uint32_t *sleeping)
{
    __atomic_store_n(word, value, __ATOMIC_SEQ_CST);
    return __atomic_load_n(sleeping, __ATOMIC_SEQ_CST) != 0;
}

static inline bool o2n_ww_sleep_begin(uint32_t *sleeping, const uint32_t *word, uint32_t seen)
{
    __atomic_store_n(sleeping, 1, __ATOMIC_SEQ_CST);
    return __atomic_load_n(word, __ATOMIC_SEQ_CST) == seen;
}

static inline void o2n_ww_sleep_end(uint32_t *sleeping)
{
    __atomic_store_n(sleeping, 0, __ATOMIC_RELAXED);
}

static inline bool o2n_ww_lock_try(uint32_t *l)
{
    uint32_t free_ = 0;
    return __atomic_compare_exchange_n(l, &free_, 1, false, __ATOMIC_ACQUIRE, __ATOMIC_RELAXED);
}

static inline bool o2n_ww_lock_contend(uint32_t *l)
{
    return __atomic_exchange_n(l, 2, __ATOMIC_ACQUIRE) == 0;
}

static inline bool o2n_ww_unlock(uint32_t *l)
{
    return __atomic_exchange_n(l, 0, __ATOMIC_RELEASE) == 2;
}

typedef struct {
    bool (*give_up)(void *ctx);
    void (*waiting)(void *ctx);
    void (*wait_while)(uint32_t *addr, uint32_t value, void *ctx);
    void *ctx;
} O2nWwLockOps;

static inline bool o2n_ww_lock(uint32_t *l, const O2nWwLockOps *ops)
{
    if (ops->give_up(ops->ctx)) {
        return false;
    }
    if (o2n_ww_lock_try(l)) {
        return true;
    }
    ops->waiting(ops->ctx);
    for (;;) {
        if (o2n_ww_lock_contend(l)) {
            return true;
        }
        ops->wait_while(l, 2, ops->ctx);
        if (ops->give_up(ops->ctx)) {
            return false;
        }
    }
}

#endif
