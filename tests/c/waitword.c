#include <pthread.h>
#include <sched.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <unistd.h>

#include "o2n/waitword.h"

#define PRODUCERS 3
#define CALLERS 6
#define ITEMS 20000u
#define CALLS 20000u

static uint32_t g_bell, g_bell_sleep;
static uint32_t g_posted, g_served, g_stop;
static uint64_t g_rings;

enum { ST_IDLE, ST_REQUEST, ST_DONE };

static uint32_t g_lock, g_state, g_state_sleep, g_req_bell, g_req_sleep;
static uint32_t g_inside, g_calls_done, g_call_stop, g_finished;
static uint64_t g_lock_wakes, g_unlocks, g_done_wakes, g_answers;

static pthread_mutex_t g_m = PTHREAD_MUTEX_INITIALIZER;
static pthread_cond_t g_cv_bell = PTHREAD_COND_INITIALIZER;
static pthread_cond_t g_cv_lock = PTHREAD_COND_INITIALIZER;
static pthread_cond_t g_cv_state = PTHREAD_COND_INITIALIZER;
static pthread_cond_t g_cv_req = PTHREAD_COND_INITIALIZER;
static uint64_t g_wakes;

static pthread_cond_t *cv_of(uint32_t *addr)
{
    if (addr == &g_bell) {
        return &g_cv_bell;
    }
    if (addr == &g_lock) {
        return &g_cv_lock;
    }
    if (addr == &g_state) {
        return &g_cv_state;
    }
    return &g_cv_req;
}

static void wait_if_equal(uint32_t *addr, uint32_t v)
{
    pthread_mutex_lock(&g_m);
    if (__atomic_load_n(addr, __ATOMIC_SEQ_CST) == v) {
        pthread_cond_wait(cv_of(addr), &g_m);
    }
    pthread_mutex_unlock(&g_m);
}

static void wake(uint32_t *addr, int count)
{
    pthread_mutex_lock(&g_m);
    g_wakes++;
    if (count < 0) {
        pthread_cond_broadcast(cv_of(addr));
    } else {
        pthread_cond_signal(cv_of(addr));
    }
    pthread_mutex_unlock(&g_m);
}

static int fails;

static void check(bool ok, const char *what)
{
    if (!ok) {
        printf("FAIL: %s\n", what);
        fails++;
    }
}

static void *service(void *arg)
{
    (void)arg;
    for (;;) {
        uint32_t seen = __atomic_load_n(&g_bell, __ATOMIC_SEQ_CST);
        uint32_t served = __atomic_load_n(&g_served, __ATOMIC_RELAXED);
        if (served != __atomic_load_n(&g_posted, __ATOMIC_ACQUIRE)) {
            __atomic_store_n(&g_served, served + 1, __ATOMIC_RELEASE);
            continue;
        }
        if (__atomic_load_n(&g_stop, __ATOMIC_ACQUIRE)) {
            return NULL;
        }
        if (o2n_ww_sleep_begin(&g_bell_sleep, &g_bell, seen)) {
            wait_if_equal(&g_bell, seen);
        }
        o2n_ww_sleep_end(&g_bell_sleep);
    }
}

static void *producer(void *arg)
{
    (void)arg;
    for (uint32_t i = 0; i < ITEMS; i++) {
        uint32_t mine = __atomic_add_fetch(&g_posted, 1, __ATOMIC_ACQ_REL);
        __atomic_add_fetch(&g_rings, 1, __ATOMIC_RELAXED);
        if (o2n_ww_bump(&g_bell, &g_bell_sleep)) {
            wake(&g_bell, -1);
        }
        while ((int32_t)(__atomic_load_n(&g_served, __ATOMIC_ACQUIRE) - mine) < 0) {
            sched_yield();
        }
    }
    return NULL;
}

static bool lk_give_up(void *ctx)
{
    (void)ctx;
    return false;
}

static void lk_waiting(void *ctx)
{
    (void)ctx;
}

static void lk_wait(uint32_t *addr, uint32_t value, void *ctx)
{
    (void)ctx;
    wait_if_equal(addr, value);
}

static const O2nWwLockOps g_lk_ops = {lk_give_up, lk_waiting, lk_wait, NULL};

static void mb_lock(void)
{
    o2n_ww_lock(&g_lock, &g_lk_ops);
}

static void *watchdog(void *arg)
{
    (void)arg;
    uint64_t last = UINT64_MAX;
    int still = 0;
    while (!__atomic_load_n(&g_finished, __ATOMIC_ACQUIRE)) {
        usleep(100000);
        uint64_t now = __atomic_load_n(&g_answers, __ATOMIC_RELAXED) +
                       __atomic_load_n(&g_served, __ATOMIC_RELAXED);
        still = now == last ? still + 1 : 0;
        last = now;
        if (still >= 30) {
            printf("FAIL: no progress for 3 s (lock word %u, %lu calls answered)\n",
                   __atomic_load_n(&g_lock, __ATOMIC_RELAXED),
                   (unsigned long)__atomic_load_n(&g_answers, __ATOMIC_RELAXED));
            fflush(stdout);
            _exit(1);
        }
    }
    return NULL;
}

static void mb_unlock(void)
{
    __atomic_add_fetch(&g_unlocks, 1, __ATOMIC_RELAXED);
    if (o2n_ww_unlock(&g_lock)) {
        __atomic_add_fetch(&g_lock_wakes, 1, __ATOMIC_RELAXED);
        wake(&g_lock, 1);
    }
}

static void *server(void *arg)
{
    (void)arg;
    for (;;) {
        uint32_t seen = __atomic_load_n(&g_req_bell, __ATOMIC_SEQ_CST);
        if (__atomic_load_n(&g_state, __ATOMIC_ACQUIRE) == ST_REQUEST) {
            __atomic_add_fetch(&g_answers, 1, __ATOMIC_RELAXED);
            if (o2n_ww_publish(&g_state, ST_DONE, &g_state_sleep)) {
                __atomic_add_fetch(&g_done_wakes, 1, __ATOMIC_RELAXED);
                wake(&g_state, -1);
            }
            continue;
        }
        if (__atomic_load_n(&g_call_stop, __ATOMIC_ACQUIRE)) {
            return NULL;
        }
        if (o2n_ww_sleep_begin(&g_req_sleep, &g_req_bell, seen)) {
            wait_if_equal(&g_req_bell, seen);
        }
        o2n_ww_sleep_end(&g_req_sleep);
    }
}

static void *caller(void *arg)
{
    uint32_t spin = (uint32_t)(uintptr_t)arg;
    for (uint32_t i = 0; i < CALLS; i++) {
        mb_lock();
        if (__atomic_add_fetch(&g_inside, 1, __ATOMIC_ACQ_REL) != 1) {
            __atomic_add_fetch(&fails, 1, __ATOMIC_RELAXED);
        }
        __atomic_store_n(&g_state, ST_REQUEST, __ATOMIC_RELEASE);
        if (o2n_ww_bump(&g_req_bell, &g_req_sleep)) {
            wake(&g_req_bell, -1);
        }
        uint32_t s;
        uint32_t spins = 0;
        while ((s = __atomic_load_n(&g_state, __ATOMIC_ACQUIRE)) != ST_DONE) {
            if (spins++ < spin) {
                continue;
            }
            if (o2n_ww_sleep_begin(&g_state_sleep, &g_state, s)) {
                wait_if_equal(&g_state, s);
            }
        }
        o2n_ww_sleep_end(&g_state_sleep);
        __atomic_store_n(&g_state, ST_IDLE, __ATOMIC_RELAXED);
        __atomic_sub_fetch(&g_inside, 1, __ATOMIC_ACQ_REL);
        mb_unlock();
    }
    __atomic_add_fetch(&g_calls_done, 1, __ATOMIC_RELAXED);
    return NULL;
}

int main(void)
{
    uint32_t bell = 0, sleep = 0;
    check(!o2n_ww_bump(&bell, &sleep), "a ring with nobody asleep needs no wake");
    check(bell == 1, "a ring counts");
    check(!o2n_ww_sleep_begin(&sleep, &bell, 0), "a ring since the look keeps the sleeper up");
    o2n_ww_sleep_end(&sleep);
    check(o2n_ww_sleep_begin(&sleep, &bell, 1), "no ring since the look: it may sleep");
    check(o2n_ww_bump(&bell, &sleep), "a ring while it sleeps wakes it");
    o2n_ww_sleep_end(&sleep);
    check(!o2n_ww_bump(&bell, &sleep), "awake again: no wake");

    uint32_t l = 0;
    check(o2n_ww_lock_try(&l) && l == 1, "a free lock is taken");
    check(!o2n_ww_lock_try(&l), "a held lock is not");
    check(!o2n_ww_unlock(&l) && l == 0, "an unlock nobody waits for needs no wake");
    check(o2n_ww_lock_try(&l), "taken again");
    check(!o2n_ww_lock_contend(&l) && l == 2, "a waiter marks the lock");
    check(o2n_ww_unlock(&l) && l == 0, "an unlock with a waiter wakes");
    check(o2n_ww_lock_contend(&l) && l == 2, "a waiter takes a free lock");
    check(o2n_ww_unlock(&l), "and its unlock wakes, as others may wait");

    uint32_t st = ST_REQUEST, ss = 0;
    check(!o2n_ww_publish(&st, ST_DONE, &ss) && st == ST_DONE, "an answer to a spinning caller");
    st = ST_REQUEST;
    check(o2n_ww_sleep_begin(&ss, &st, ST_REQUEST), "a caller blocks on its request");
    check(o2n_ww_publish(&st, ST_DONE, &ss), "an answer to a blocked caller wakes it");
    o2n_ww_sleep_end(&ss);

    pthread_t wd, sv, pr[PRODUCERS];
    pthread_create(&wd, NULL, watchdog, NULL);
    pthread_create(&sv, NULL, service, NULL);
    for (int i = 0; i < PRODUCERS; i++) {
        pthread_create(&pr[i], NULL, producer, NULL);
    }
    for (int i = 0; i < PRODUCERS; i++) {
        pthread_join(pr[i], NULL);
    }
    __atomic_store_n(&g_stop, 1, __ATOMIC_RELEASE);
    if (o2n_ww_bump(&g_bell, &g_bell_sleep)) {
        wake(&g_bell, -1);
    }
    pthread_join(sv, NULL);
    check(g_served == PRODUCERS * ITEMS, "every posted item was served");
    check(g_wakes <= g_rings + 1, "never more wakes than rings");

    pthread_t srv, cl[CALLERS];
    pthread_create(&srv, NULL, server, NULL);
    for (int i = 0; i < CALLERS; i++) {
        pthread_create(&cl[i], NULL, caller, (void *)(uintptr_t)(i % 3 == 0 ? 0 : 200));
    }
    for (int i = 0; i < CALLERS; i++) {
        pthread_join(cl[i], NULL);
    }
    __atomic_store_n(&g_call_stop, 1, __ATOMIC_RELEASE);
    if (o2n_ww_bump(&g_req_bell, &g_req_sleep)) {
        wake(&g_req_bell, -1);
    }
    pthread_join(srv, NULL);
    __atomic_store_n(&g_finished, 1, __ATOMIC_RELEASE);
    pthread_join(wd, NULL);
    check(g_calls_done == CALLERS, "every caller finished");
    check(g_answers == (uint64_t)CALLERS * CALLS, "every call was answered once");
    check(g_lock_wakes <= g_unlocks, "lock wakes only from unlocks");
    check(g_done_wakes <= g_answers, "answer wakes only from answers");

    if (fails) {
        return 1;
    }
    printf("ok\n");
    return 0;
}
