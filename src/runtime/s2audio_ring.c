#include "o2n/s2audio.h"

void o2n_s2audio_ring_init(O2nS2Ring *r, int frames)
{
    uint32_t n = frames > 0 ? (uint32_t)frames / O2N_S2AUDIO_SLOT_FRAMES : 0;
    if (n < O2N_S2AUDIO_SLOTS_MIN) {
        n = O2N_S2AUDIO_SLOTS_MIN;
    }
    if (n > O2N_S2AUDIO_SLOTS_MAX) {
        n = O2N_S2AUDIO_SLOTS_MAX;
    }
    r->slots = n;
    r->head = 0;
    r->queued = 0;
    r->fill = 0;
}

uint32_t o2n_s2audio_ring_free(const O2nS2Ring *r)
{
    if (r->queued >= r->slots) {
        return 0;
    }
    return (r->slots - r->queued) * O2N_S2AUDIO_SLOT_FRAMES - r->fill;
}

uint32_t o2n_s2audio_ring_room(const O2nS2Ring *r, uint32_t want)
{
    if (r->queued >= r->slots) {
        return 0;
    }
    uint32_t n = O2N_S2AUDIO_SLOT_FRAMES - r->fill;
    return want < n ? want : n;
}

bool o2n_s2audio_ring_commit(O2nS2Ring *r, uint32_t n, uint32_t *slot)
{
    r->fill += n;
    if (r->fill < O2N_S2AUDIO_SLOT_FRAMES) {
        return false;
    }
    *slot = r->head;
    r->head = (r->head + 1) % r->slots;
    r->queued++;
    r->fill = 0;
    return true;
}

void o2n_s2audio_ring_release(O2nS2Ring *r)
{
    if (r->queued) {
        r->queued--;
    }
}

void o2n_s2audio_clock_init(O2nS2Clock *c)
{
    c->end = 0;
    c->busy = 0;
    c->empty = 0;
    c->owed = 0;
    c->silent = 0;
    c->dropped = 0;
    c->moved = 0;
    c->waited = 0;
    c->sent = 0;
    c->drops = 0;
    c->pauses = 0;
    c->running = false;
    c->idle = false;
    c->catching = false;
}

void o2n_s2audio_clock_look(O2nS2Clock *c, uint64_t wall, uint32_t queued)
{
    if (!c->running) {
        return;
    }
    if (queued) {
        c->busy = wall;
        c->idle = false;
    } else if (!c->idle) {
        c->idle = true;
        c->empty = wall;
    }
}

static uint64_t clamp(uint64_t v, uint64_t lo, uint64_t hi)
{
    return v < lo ? lo : v > hi ? hi : v;
}

void o2n_s2audio_clock_sent(O2nS2Clock *c, uint64_t wall, uint32_t queued, uint32_t frames)
{
    c->sent++;
    if (c->running && queued) {
        c->end = clamp(c->end, wall + (uint64_t)(queued - 1) * O2N_S2AUDIO_SLOT_FRAMES,
                       wall + (uint64_t)queued * O2N_S2AUDIO_SLOT_FRAMES);
        c->waited += c->end - wall;
        c->end += frames;
        c->busy = wall;
        c->idle = false;
        return;
    }
    if (c->running) {
        uint64_t hi = c->idle ? c->empty : wall;
        uint64_t out = clamp(c->end, c->busy < hi ? c->busy : hi, hi);
        uint64_t gap = wall > out ? wall - out : 0;
        if (gap > O2N_S2AUDIO_PAUSE_FRAMES) {
            c->moved += gap;
            c->pauses++;
        } else {
            c->owed += gap;
            c->silent += gap;
        }
    }
    c->running = true;
    c->idle = false;
    c->busy = wall;
    c->waited += (uint64_t)queued * O2N_S2AUDIO_SLOT_FRAMES;
    c->end = wall + (uint64_t)queued * O2N_S2AUDIO_SLOT_FRAMES + frames;
}

uint32_t o2n_s2audio_clock_drop(O2nS2Clock *c, uint32_t queued, uint32_t want)
{
    if (c->owed > O2N_S2AUDIO_CATCH_UP_MAX) {
        c->moved += c->owed;
        c->owed = 0;
        c->catching = false;
        return 0;
    }
    if (c->owed < (c->catching ? 1u : O2N_S2AUDIO_LATE_FRAMES)) {
        c->catching = false;
        return 0;
    }
    if (queued < O2N_S2AUDIO_LATE_QUEUED || !want) {
        return 0;
    }
    c->catching = true;
    uint32_t d = c->owed < want ? (uint32_t)c->owed : want;
    c->owed -= d;
    c->dropped += d;
    c->drops++;
    return d;
}

static bool loud(int16_t s)
{
    return s >= O2N_S2AUDIO_LOUD || s <= -O2N_S2AUDIO_LOUD;
}

uint32_t o2n_s2audio_onset(O2nS2Onset *o, const int16_t *lr, uint32_t frames)
{
    uint32_t hit = 0;
    for (uint32_t i = 0; i < frames; i++) {
        if (!loud(lr[2 * i]) && !loud(lr[2 * i + 1])) {
            o->quiet++;
            continue;
        }
        if (!hit && o->quiet >= O2N_S2AUDIO_QUIET_FRAMES) {
            hit = i + 1;
            o->gap = o->quiet;
        }
        o->quiet = 0;
    }
    return hit;
}
