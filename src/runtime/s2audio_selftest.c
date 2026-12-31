#include <stdio.h>
#include "o2n/log.h"
#include "o2n/s2audio.h"

static int fail(char *err, size_t errsz, const char *what)
{
    snprintf(err, errsz, "output streams: %s", what);
    O2N_ERR("selftest: %s", err);
    return -1;
}

static bool same(const int16_t *got, const int16_t *want, uint32_t n)
{
    for (uint32_t i = 0; i < n; i++) {
        if (got[i] != want[i]) {
            return false;
        }
    }
    return true;
}

int o2n_s2audio_selftest(char *err, size_t errsz)
{
    O2nS2Ring r;
    uint32_t slot = 99;
    o2n_s2audio_ring_init(&r, 4096);
    if (r.slots != 4 || o2n_s2audio_ring_free(&r) != 4096 ||
        o2n_s2audio_ring_room(&r, 5000) != O2N_S2AUDIO_SLOT_FRAMES) {
        return fail(err, errsz, "a 4096-frame stream is not 4 empty slots");
    }
    if (o2n_s2audio_ring_commit(&r, 500, &slot) || slot != 99 ||
        o2n_s2audio_ring_free(&r) != 3596 || o2n_s2audio_ring_room(&r, 1000) != 524 ||
        !o2n_s2audio_ring_commit(&r, 524, &slot) || slot != 0 || r.head != 1 ||
        o2n_s2audio_ring_free(&r) != 3072) {
        return fail(err, errsz, "a slot filled in two writes is not sent once full");
    }
    for (uint32_t k = 1; k < 4; k++) {
        if (!o2n_s2audio_ring_commit(&r, O2N_S2AUDIO_SLOT_FRAMES, &slot) || slot != k) {
            return fail(err, errsz, "full slots are not sent in order");
        }
    }
    if (o2n_s2audio_ring_free(&r) != 0 || o2n_s2audio_ring_room(&r, 1) != 0) {
        return fail(err, errsz, "a ring with every slot queued has room");
    }
    o2n_s2audio_ring_release(&r);
    if (o2n_s2audio_ring_free(&r) != O2N_S2AUDIO_SLOT_FRAMES || r.head != 0 ||
        !o2n_s2audio_ring_commit(&r, O2N_S2AUDIO_SLOT_FRAMES, &slot) || slot != 0) {
        return fail(err, errsz, "a slot given back is not filled again");
    }
    for (int k = 0; k < 6; k++) {
        o2n_s2audio_ring_release(&r);
    }
    if (r.queued != 0 || o2n_s2audio_ring_free(&r) != 4096) {
        return fail(err, errsz, "more give-backs than slots sent leave the ring off");
    }
    o2n_s2audio_ring_init(&r, 100);
    O2nS2Ring big;
    o2n_s2audio_ring_init(&big, 1 << 20);
    O2nS2Ring none;
    o2n_s2audio_ring_init(&none, -5);
    if (r.slots != O2N_S2AUDIO_SLOTS_MIN || big.slots != O2N_S2AUDIO_SLOTS_MAX ||
        none.slots != O2N_S2AUDIO_SLOTS_MIN || none.queued || none.fill || none.head) {
        return fail(err, errsz, "the slot count is not kept between its limits");
    }
    o2n_s2audio_ring_init(&r, 2048);
    if (r.slots < 4) {
        return fail(err, errsz, "a 2048-frame stream gets fewer than 4 slots");
    }
    O2nS2Clock c;
    o2n_s2audio_clock_init(&c);
    for (uint32_t q = 0; q < 4; q++) {
        o2n_s2audio_clock_sent(&c, 1000, q, 1024);
    }
    o2n_s2audio_clock_look(&c, 5000, 1);
    o2n_s2audio_clock_look(&c, 5200, 0);
    o2n_s2audio_clock_sent(&c, 8200, 0, 1024);
    if (c.owed != 3104 || o2n_s2audio_clock_drop(&c, 1, 1024) ||
        o2n_s2audio_clock_drop(&c, 3, 1024) != 1024 ||
        o2n_s2audio_clock_drop(&c, 3, 4096) != 2080 || c.owed || c.dropped != 3104) {
        return fail(err, errsz, "a stream that ran dry is not caught up to the clock");
    }
    o2n_s2audio_clock_sent(&c, 8200 + 1024 + 30000, 0, 1024);
    if (c.owed || c.pauses != 1 || c.moved != 30000) {
        return fail(err, errsz, "a pause is caught up instead of let go");
    }
    static const int16_t hush[2 * 1024];
    O2nS2Onset on = {0};
    for (int k = 0; k < 24; k++) {
        o2n_s2audio_onset(&on, hush, 1024);
    }
    const int16_t pip[4] = {0, 0, 0, -300};
    if (o2n_s2audio_onset(&on, pip, 2) != 2 || on.gap != 24577 || o2n_s2audio_onset(&on, pip, 2)) {
        return fail(err, errsz, "a sound after half a second of quiet is not found once");
    }
    if (!o2n_s2audio_format_ok(5, 2, 48000) || !o2n_s2audio_format_ok(2, 6, 48000) ||
        !o2n_s2audio_format_ok(5, 1, 48000) || !o2n_s2audio_format_ok(5, 8, 48000) ||
        o2n_s2audio_format_ok(5, 2, 44100) || o2n_s2audio_format_ok(3, 2, 48000) ||
        o2n_s2audio_format_ok(5, 0, 48000) || o2n_s2audio_format_ok(5, 9, 48000)) {
        return fail(err, errsz, "a stream format is taken or refused wrongly");
    }
    union {
        uint32_t u;
        float f;
    } nan = {0x7fc00000u};
    const float fs[4] = {0.5f, -1.0f, 1.5f, nan.f};
    int16_t out[16];
    o2n_s2audio_to_s16(out, fs, 2, 2, O2N_S2AUDIO_FMT_FLOAT, 1.0f);
    const int16_t want_f[4] = {16384, -32768, 32767, 0};
    if (!same(out, want_f, 4)) {
        return fail(err, errsz, "float samples are not scaled, clamped and NaN-free");
    }
    const float half[2] = {1.0f, -0.25f};
    o2n_s2audio_to_s16(out, half, 1, 2, O2N_S2AUDIO_FMT_FLOAT, 0.5f);
    const int16_t want_g[2] = {16384, -4096};
    if (!same(out, want_g, 2)) {
        return fail(err, errsz, "the stream gain is not applied");
    }
    const int16_t s16[2] = {123, -32768};
    o2n_s2audio_to_s16(out, s16, 1, 2, O2N_S2AUDIO_FMT_S16, 1.0f);
    if (!same(out, s16, 2)) {
        return fail(err, errsz, "16-bit samples do not pass unchanged");
    }
    const float mono[2] = {0.25f, -0.5f};
    o2n_s2audio_to_s16(out, mono, 2, 1, O2N_S2AUDIO_FMT_FLOAT, 1.0f);
    const int16_t want_m[4] = {8192, 8192, -16384, -16384};
    if (!same(out, want_m, 4)) {
        return fail(err, errsz, "one channel is not sent to both sides");
    }
    const float six[6] = {0.2f, 0.0f, 0.4f, 1.0f, 0.0f, 0.2f};
    o2n_s2audio_to_s16(out, six, 1, 6, O2N_S2AUDIO_FMT_FLOAT, 1.0f);
    const int16_t want_6[2] = {15822, 13902};
    if (!same(out, want_6, 2)) {
        return fail(err, errsz, "5.1 is not folded to stereo with the centre and surrounds at "
                                "-3 dB and no LFE");
    }
    const float eight[8] = {0.0f, 0.1f, 0.0f, 0.0f, 0.0f, 0.0f, 0.4f, 0.0f};
    o2n_s2audio_to_s16(out, eight, 1, 8, O2N_S2AUDIO_FMT_FLOAT, 1.0f);
    const int16_t want_8[2] = {9268, 3277};
    if (!same(out, want_8, 2)) {
        return fail(err, errsz, "7.1 does not fold its side channels in");
    }
    const float four[4] = {0.1f, 0.2f, 0.9f, 0.9f};
    o2n_s2audio_to_s16(out, four, 1, 4, O2N_S2AUDIO_FMT_FLOAT, 1.0f);
    const int16_t want_4[2] = {3277, 6554};
    if (!same(out, want_4, 2)) {
        return fail(err, errsz, "another layout does not keep its first two channels");
    }
    O2N_INFO("selftest: output streams: ring slots sent in order and given back, formats "
             "checked, samples to stereo 16-bit with gain, clamping and fold-down, silence "
             "caught up to the clock, a sound after quiet found");
    return 0;
}
