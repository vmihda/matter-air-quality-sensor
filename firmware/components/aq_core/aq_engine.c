#include "aq_engine.h"

#include <string.h>

#include "aq_config.h"

static void update_alert(aq_alert_t *alert, float value, float on, float off, uint64_t hold_ms, uint64_t now_ms)
{
    if (alert->active) {
        if (value < off) {
            memset(alert, 0, sizeof(*alert));
        }
        return;
    }
    if (value < on) {
        alert->timing = false;
        return;
    }
    if (!alert->timing) {
        alert->timing = true;
        alert->since_ms = now_ms;
    }
    if (now_ms - alert->since_ms >= hold_ms) {
        alert->active = true;
    }
}

static void record(aq_channel_t *channel, float value, uint64_t now_ms)
{
    channel->value = value;
    channel->has_value = true;
    channel->last_ms = now_ms;
    channel->faulted = false;
}

// A value at the Poor threshold counts as Moderate until its hold has passed.
static aq_level_t level_for(const aq_channel_t *channel, float moderate)
{
    if (channel->alert.active) {
        return AQ_POOR;
    }
    return channel->value >= moderate ? AQ_MODERATE : AQ_GOOD;
}

// Latched, so that later settings cannot make a dead sensor's old value look fresh again.
static bool update_stale(aq_channel_t *channel, bool stale)
{
    if (stale) {
        channel->faulted = true;
    }
    if (channel->faulted) {
        memset(&channel->alert, 0, sizeof(channel->alert));
    }
    return channel->faulted;
}

static uint64_t pm25_max_age_ms(const aq_settings_t *settings)
{
    return (uint64_t)settings->pms_cycle_s * 1000u + AQ_PM25_AGE_GRACE_MS;
}

static bool pm25_expired(const aq_engine_t *e, uint64_t now_ms)
{
    if (!e->pm25.has_value) {
        return now_ms - e->started_ms >= AQ_PM25_FIRST_READING_MS;
    }
    if (e->pm25_regrace_pending && now_ms < e->pm25_regrace_until_ms) {
        return false;
    }
    return now_ms - e->pm25.last_ms >= pm25_max_age_ms(&e->settings);
}

void aq_engine_init(aq_engine_t *e, uint64_t now_ms)
{
    memset(e, 0, sizeof(*e));
    e->started_ms = now_ms;
    e->co2.last_ms = now_ms;
    e->pm25.last_ms = now_ms;
    aq_settings_defaults(&e->settings);
}

void aq_engine_set_settings(aq_engine_t *e, const aq_settings_t *s, uint64_t now_ms)
{
    if (s->co2_poor_ppm != e->settings.co2_poor_ppm) {
        e->co2.alert.timing = false;
    }
    if (s->pm25_poor != e->settings.pm25_poor) {
        e->pm25.alert.timing = false;
    }
    const bool cycle_shortened = s->pms_cycle_s < e->settings.pms_cycle_s;
    const uint64_t old_max_age_ms = pm25_max_age_ms(&e->settings);
    e->settings = *s;
    if (!cycle_shortened || !e->pm25.has_value || e->pm25.faulted || e->pm25_regrace_pending) {
        return;
    }
    // A reading that the new cycle would expire before the sensor can be woken, settle and answer gets the grace
    // window. The window never outlasts what the old cycle allowed, so it does not renew the reading.
    const uint64_t age_ms = now_ms - e->pm25.last_ms;
    if (age_ms < old_max_age_ms && age_ms + AQ_PM25_RESCHEDULE_GRACE_MS >= pm25_max_age_ms(&e->settings)) {
        const uint64_t grace_end_ms = now_ms + AQ_PM25_RESCHEDULE_GRACE_MS;
        const uint64_t old_end_ms = e->pm25.last_ms + old_max_age_ms;
        e->pm25_regrace_pending = true;
        e->pm25_regrace_until_ms = grace_end_ms < old_end_ms ? grace_end_ms : old_end_ms;
    }
}

void aq_engine_on_co2(aq_engine_t *e, float ppm, uint64_t now_ms)
{
    record(&e->co2, ppm, now_ms);
    update_alert(&e->co2.alert, ppm, e->settings.co2_poor_ppm, e->settings.co2_moderate_ppm,
                 (uint64_t)e->settings.co2_hold_s * 1000u, now_ms);
}

void aq_engine_on_pm25(aq_engine_t *e, float ugm3, uint64_t now_ms)
{
    record(&e->pm25, ugm3, now_ms);
    e->pm25_regrace_pending = false;
    update_alert(&e->pm25.alert, ugm3, e->settings.pm25_poor, e->settings.pm25_moderate,
                 (uint64_t)e->settings.pm25_hold_s * 1000u - AQ_PM25_HOLD_SLACK_MS, now_ms);
}

void aq_engine_on_pm25_failed(aq_engine_t *e)
{
    e->pm25.faulted = true;
    memset(&e->pm25.alert, 0, sizeof(e->pm25.alert));
}

static bool pending(const aq_channel_t *channel, bool valid)
{
    return valid && !channel->alert.active && channel->alert.timing;
}

aq_output_t aq_engine_evaluate(aq_engine_t *e, uint64_t now_ms)
{
    const bool co2_stale = update_stale(&e->co2, now_ms - e->co2.last_ms >= AQ_CO2_STALE_MS);
    const bool pm25_stale = update_stale(&e->pm25, pm25_expired(e, now_ms));
    const bool co2_valid = e->co2.has_value && !co2_stale;
    const bool pm25_valid = e->pm25.has_value && !pm25_stale;

    aq_output_t out = {
        .level = AQ_UNKNOWN,
        .co2_level = co2_valid ? level_for(&e->co2, e->settings.co2_moderate_ppm) : AQ_UNKNOWN,
        .pm25_level = pm25_valid ? level_for(&e->pm25, e->settings.pm25_moderate) : AQ_UNKNOWN,
        .co2_pending = pending(&e->co2, co2_valid),
        .pm25_pending = pending(&e->pm25, pm25_valid),
        .ventilate_alert = e->co2.alert.active,
        .dust_alert = e->pm25.alert.active,
        .fault_alert = co2_stale || pm25_stale,
        .co2_valid = co2_valid,
        .pm25_valid = pm25_valid,
        .pm25_age_known = e->pm25.has_value,
        .pm25_age_s = e->pm25.has_value ? (uint32_t)((now_ms - e->pm25.last_ms) / 1000u) : 0,
    };

    if (co2_valid && pm25_valid) {
        out.level = out.co2_level > out.pm25_level ? out.co2_level : out.pm25_level;
    } else if (out.co2_level == AQ_POOR || out.pm25_level == AQ_POOR) {
        // The channel that is missing can only make the level worse, and Poor is the worst.
        out.level = AQ_POOR;
    }
    return out;
}
