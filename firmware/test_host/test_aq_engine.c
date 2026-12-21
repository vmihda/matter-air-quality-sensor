#include "aq_config.h"
#include "aq_engine.h"
#include "minitest.h"

// The defaults: CO2 must stay at the Poor threshold for 2 minutes, and PM2.5 for 5 minutes.
#define CO2_HOLD_MS 120000u
#define PM25_HOLD_MS 300000u
// A PM2.5 reading can arrive a moment before a full interval has passed.
#define PM25_SLACK_MS 5000u
// A PM2.5 reading is valid for one cycle (300 s by default) plus 30 s for the schedule to run.
#define PM25_MAX_AGE_MS 330000u
// After a cycle change the schedule gets this long to take a new reading.
#define PM25_RESCHEDULE_MS 90000u

// Feeds both sensors at the same instant and evaluates immediately. Staleness is
// only checked during evaluation, so long gaps between calls do not count as faults.
static aq_output_t feed(aq_engine_t *e, float co2, float pm25, uint64_t t)
{
    aq_engine_on_co2(e, co2, t);
    aq_engine_on_pm25(e, pm25, t);
    return aq_engine_evaluate(e, t);
}

static void activate_ventilate(aq_engine_t *e, uint64_t *t)
{
    aq_engine_init(e, 0);
    feed(e, 1000, 0, 0);
    feed(e, 1000, 0, CO2_HOLD_MS);
    *t = CO2_HOLD_MS;
}

static void level_unknown_until_both_sensors_report(void)
{
    aq_engine_t e;
    aq_engine_init(&e, 0);
    aq_engine_on_co2(&e, 400, 0);
    aq_output_t out = aq_engine_evaluate(&e, 0);
    CHECK(out.level == AQ_UNKNOWN);
    CHECK(!out.fault_alert);
}

static void co2_moderate_boundary_applies_at_once(void)
{
    aq_engine_t e;
    aq_engine_init(&e, 0);
    CHECK(feed(&e, 799.9f, 0, 0).level == AQ_GOOD);
    CHECK(feed(&e, 800, 0, 0).level == AQ_MODERATE);
    CHECK(feed(&e, 999.9f, 0, 0).level == AQ_MODERATE);
}

static void pm25_moderate_boundary_applies_at_once(void)
{
    aq_engine_t e;
    aq_engine_init(&e, 0);
    CHECK(feed(&e, 400, 14.9f, 0).level == AQ_GOOD);
    CHECK(feed(&e, 400, 15, 0).level == AQ_MODERATE);
    CHECK(feed(&e, 400, 34.9f, 0).level == AQ_MODERATE);
}

static void co2_level_becomes_poor_only_after_hold(void)
{
    aq_engine_t e;
    aq_engine_init(&e, 0);
    CHECK(feed(&e, 1000, 0, 0).level == AQ_MODERATE);
    CHECK(feed(&e, 5000, 0, CO2_HOLD_MS - 1).level == AQ_MODERATE);
    CHECK(feed(&e, 1000, 0, CO2_HOLD_MS).level == AQ_POOR);
}

static void pm25_level_becomes_poor_only_after_hold(void)
{
    aq_engine_t e;
    aq_engine_init(&e, 0);
    CHECK(feed(&e, 400, 35, 0).level == AQ_MODERATE);
    CHECK(feed(&e, 400, 35, PM25_HOLD_MS - PM25_SLACK_MS - 1).level == AQ_MODERATE);
    CHECK(feed(&e, 400, 35, PM25_HOLD_MS - PM25_SLACK_MS).level == AQ_POOR);
}

static void poor_level_does_not_flicker_around_the_threshold(void)
{
    aq_engine_t e;
    uint64_t t;
    activate_ventilate(&e, &t);
    CHECK(feed(&e, 999, 0, t + 1).level == AQ_POOR);
    CHECK(feed(&e, 1001, 0, t + 2).level == AQ_POOR);
    CHECK(feed(&e, 800, 0, t + 3).level == AQ_POOR);
}

static void poor_level_clears_below_moderate(void)
{
    aq_engine_t e;
    uint64_t t;
    activate_ventilate(&e, &t);
    CHECK(feed(&e, 799.9f, 0, t + 1).level == AQ_GOOD);
}

static void level_is_worst_of_both(void)
{
    aq_engine_t e;
    uint64_t t;
    activate_ventilate(&e, &t);
    CHECK(feed(&e, 1000, 15, t + 1).level == AQ_POOR);

    aq_engine_init(&e, 0);
    feed(&e, 800, 35, 0);
    CHECK(feed(&e, 800, 35, PM25_HOLD_MS).level == AQ_POOR);
}

static void ventilate_activates_after_hold(void)
{
    aq_engine_t e;
    aq_engine_init(&e, 0);
    CHECK(!feed(&e, 1000, 0, 0).ventilate_alert);
    CHECK(!feed(&e, 1000, 0, CO2_HOLD_MS - 1).ventilate_alert);
    CHECK(feed(&e, 1000, 0, CO2_HOLD_MS).ventilate_alert);
}

static void ventilate_timer_restarts_on_dip(void)
{
    aq_engine_t e;
    aq_engine_init(&e, 0);
    feed(&e, 1000, 0, 0);
    feed(&e, 999.9f, 0, 40000);
    feed(&e, 1000, 0, 80000);
    CHECK(!feed(&e, 1000, 0, 80000 + CO2_HOLD_MS - 1).ventilate_alert);
    CHECK(feed(&e, 1000, 0, 80000 + CO2_HOLD_MS).ventilate_alert);
}

static void ventilate_stays_active_between_thresholds(void)
{
    aq_engine_t e;
    uint64_t t;
    activate_ventilate(&e, &t);
    CHECK(feed(&e, 800, 0, t + 1).ventilate_alert);
}

static void ventilate_clears_below_moderate(void)
{
    aq_engine_t e;
    uint64_t t;
    activate_ventilate(&e, &t);
    CHECK(!feed(&e, 799.9f, 0, t + 1).ventilate_alert);
}

static void ventilate_reactivates_only_after_full_hold(void)
{
    aq_engine_t e;
    uint64_t t;
    activate_ventilate(&e, &t);
    feed(&e, 700, 0, t + 1);
    t += 2;
    CHECK(!feed(&e, 1000, 0, t).ventilate_alert);
    CHECK(!feed(&e, 1000, 0, t + CO2_HOLD_MS - 1).ventilate_alert);
    CHECK(feed(&e, 1000, 0, t + CO2_HOLD_MS).ventilate_alert);
}

static void dust_uses_own_thresholds(void)
{
    aq_engine_t e;
    aq_engine_init(&e, 0);
    feed(&e, 400, 35, 0);
    CHECK(feed(&e, 400, 35, PM25_HOLD_MS).dust_alert);
    CHECK(feed(&e, 400, 15, PM25_HOLD_MS + 1).dust_alert);
    CHECK(!feed(&e, 400, 14.9f, PM25_HOLD_MS + 2).dust_alert);
}

static void dust_does_not_activate_ventilate(void)
{
    aq_engine_t e;
    aq_engine_init(&e, 0);
    feed(&e, 400, 35, 0);
    aq_output_t out = feed(&e, 400, 35, PM25_HOLD_MS);
    CHECK(out.dust_alert);
    CHECK(!out.ventilate_alert);
}

static void hold_times_come_from_the_settings(void)
{
    aq_engine_t e;
    aq_engine_init(&e, 0);
    aq_settings_t settings = e.settings;
    settings.co2_hold_s = 60;
    settings.pm25_hold_s = 600;
    aq_engine_set_settings(&e, &settings, 0);

    feed(&e, 1000, 35, 0);
    aq_output_t out = feed(&e, 1000, 35, 59999);
    CHECK(!out.ventilate_alert);
    out = feed(&e, 1000, 35, 60000);
    CHECK(out.ventilate_alert);
    CHECK(!out.dust_alert);
    CHECK(feed(&e, 1000, 35, 600000).dust_alert);
}

static void no_fault_during_startup_grace(void)
{
    aq_engine_t e;
    aq_engine_init(&e, 0);
    CHECK(!aq_engine_evaluate(&e, 59999).fault_alert);
}

static void fault_after_co2_stale(void)
{
    aq_engine_t e;
    aq_engine_init(&e, 0);
    feed(&e, 1000, 0, 0);
    aq_engine_on_pm25(&e, 0, 60000);
    aq_output_t out = aq_engine_evaluate(&e, 60000);
    CHECK(out.fault_alert);
    CHECK(out.level == AQ_UNKNOWN);
    CHECK(!out.ventilate_alert);
}

static void fault_after_pm25_stale(void)
{
    aq_engine_t e;
    aq_engine_init(&e, 0);
    feed(&e, 400, 35, 0);
    aq_engine_on_co2(&e, 400, PM25_MAX_AGE_MS - 1);
    CHECK(!aq_engine_evaluate(&e, PM25_MAX_AGE_MS - 1).fault_alert);
    aq_engine_on_co2(&e, 400, PM25_MAX_AGE_MS);
    aq_output_t out = aq_engine_evaluate(&e, PM25_MAX_AGE_MS);
    CHECK(out.fault_alert);
    CHECK(!out.dust_alert);
}

static void other_alert_survives_single_sensor_fault(void)
{
    aq_engine_t e;
    aq_engine_init(&e, 0);
    feed(&e, 1000, 0, 0);
    feed(&e, 1000, 0, CO2_HOLD_MS);
    aq_engine_on_co2(&e, 1000, CO2_HOLD_MS + 900000);
    aq_output_t out = aq_engine_evaluate(&e, CO2_HOLD_MS + 900000);
    CHECK(out.ventilate_alert);
    CHECK(out.fault_alert);
    CHECK(out.level == AQ_POOR);
}

static void recovery_clears_fault_and_restarts_hold(void)
{
    aq_engine_t e;
    uint64_t t;
    activate_ventilate(&e, &t);
    aq_engine_on_pm25(&e, 0, t + 60000);
    CHECK(aq_engine_evaluate(&e, t + 60000).fault_alert);
    aq_output_t out = feed(&e, 1000, 0, t + 60001);
    CHECK(!out.fault_alert);
    CHECK(!out.ventilate_alert);
    CHECK(!feed(&e, 1000, 0, t + 60001 + CO2_HOLD_MS - 1).ventilate_alert);
    CHECK(feed(&e, 1000, 0, t + 60001 + CO2_HOLD_MS).ventilate_alert);
}

static void no_sensor_is_valid_before_its_first_reading(void)
{
    aq_engine_t e;
    aq_engine_init(&e, 0);
    const aq_output_t out = aq_engine_evaluate(&e, 0);
    CHECK(!out.co2_valid);
    CHECK(!out.pm25_valid);
}

static void output_names_the_valid_sensors(void)
{
    aq_engine_t e;
    aq_engine_init(&e, 0);
    feed(&e, 400, 0, 0);
    aq_engine_on_pm25(&e, 0, 60000);
    aq_output_t out = aq_engine_evaluate(&e, 60000);
    CHECK(!out.co2_valid);
    CHECK(out.pm25_valid);
    aq_engine_on_co2(&e, 400, 60001);
    out = aq_engine_evaluate(&e, 60001);
    CHECK(out.co2_valid);
    CHECK(!out.fault_alert);
}

static void pm25_interval_change_keeps_an_established_fault(void)
{
    aq_engine_t e;
    aq_engine_init(&e, 0);
    aq_settings_t settings = e.settings;
    feed(&e, 400, 5, 0);
    aq_engine_on_co2(&e, 400, 900000);
    CHECK(!aq_engine_evaluate(&e, 900000).pm25_valid);

    settings.pms_cycle_s = 600;
    aq_engine_set_settings(&e, &settings, 900001);
    aq_engine_on_co2(&e, 400, 900002);
    const aq_output_t out = aq_engine_evaluate(&e, 900002);
    CHECK(!out.pm25_valid);
    CHECK(out.fault_alert);
    CHECK(out.level == AQ_UNKNOWN);
}

static void pm25_sample_clears_a_fault_after_interval_change(void)
{
    aq_engine_t e;
    aq_engine_init(&e, 0);
    aq_settings_t settings = e.settings;
    feed(&e, 400, 5, 0);
    aq_engine_on_co2(&e, 400, 900000);
    aq_engine_evaluate(&e, 900000);
    settings.pms_cycle_s = 600;
    aq_engine_set_settings(&e, &settings, 900001);
    const aq_output_t out = feed(&e, 400, 5, 900002);
    CHECK(out.pm25_valid);
    CHECK(out.level == AQ_GOOD);
}

static void pm25_interval_change_gives_a_healthy_sensor_time(void)
{
    aq_engine_t e;
    aq_engine_init(&e, 0);
    aq_settings_t settings = e.settings;
    settings.pms_cycle_s = 3600;
    aq_engine_set_settings(&e, &settings, 0);
    feed(&e, 400, 5, 0);
    aq_engine_on_co2(&e, 400, 3000000);
    CHECK(!aq_engine_evaluate(&e, 3000000).fault_alert);

    settings.pms_cycle_s = 120;
    aq_engine_set_settings(&e, &settings, 3000000);
    aq_engine_on_co2(&e, 400, 3000001);
    CHECK(!aq_engine_evaluate(&e, 3000001).fault_alert);
}

// --- A surviving valid Poor level is not hidden by the other sensor's fault ---

static void poor_co2_survives_a_pm25_fault(void)
{
    aq_engine_t e;
    uint64_t t;
    activate_ventilate(&e, &t);
    aq_engine_on_co2(&e, 1100, t + 400000);
    const aq_output_t out = aq_engine_evaluate(&e, t + 400000);
    CHECK(!out.pm25_valid);
    CHECK(out.fault_alert);
    CHECK(out.ventilate_alert);
    CHECK(out.level == AQ_POOR);
}

static void poor_dust_survives_a_co2_fault(void)
{
    aq_engine_t e;
    aq_engine_init(&e, 0);
    feed(&e, 400, 35, 0);
    feed(&e, 400, 35, PM25_HOLD_MS);
    aq_engine_on_pm25(&e, 35, PM25_HOLD_MS + 60000);
    const aq_output_t out = aq_engine_evaluate(&e, PM25_HOLD_MS + 60000);
    CHECK(!out.co2_valid);
    CHECK(out.fault_alert);
    CHECK(out.dust_alert);
    CHECK(out.level == AQ_POOR);
}

static void moderate_or_good_is_not_reported_while_the_other_sensor_is_missing(void)
{
    aq_engine_t e;
    aq_engine_init(&e, 0);
    feed(&e, 400, 5, 0);
    aq_engine_on_pm25(&e, 5, 60000);
    CHECK(aq_engine_evaluate(&e, 60000).level == AQ_UNKNOWN);

    aq_engine_init(&e, 0);
    feed(&e, 900, 5, 0);
    aq_engine_on_pm25(&e, 5, 60000);
    CHECK(aq_engine_evaluate(&e, 60000).level == AQ_UNKNOWN);
}

static void poor_is_dropped_when_its_own_sensor_faults(void)
{
    aq_engine_t e;
    uint64_t t;
    activate_ventilate(&e, &t);
    aq_engine_on_pm25(&e, 0, t + 120000);
    const aq_output_t out = aq_engine_evaluate(&e, t + 120000);
    CHECK(!out.co2_valid);
    CHECK(!out.ventilate_alert);
    CHECK(out.level == AQ_UNKNOWN);
}

// --- Real PM2.5 measurement age and scheduling grace ---

static void pm25_age_counts_from_the_last_real_reading(void)
{
    aq_engine_t e;
    aq_engine_init(&e, 0);
    feed(&e, 400, 5, 10000);
    aq_engine_on_co2(&e, 400, 100000);
    const aq_output_t out = aq_engine_evaluate(&e, 100000);
    CHECK(out.pm25_age_known);
    CHECK(out.pm25_age_s == 90);
}

static void pm25_age_is_unknown_before_the_first_reading(void)
{
    aq_engine_t e;
    aq_engine_init(&e, 0);
    CHECK(!aq_engine_evaluate(&e, 1000).pm25_age_known);
}

static void pm25_reading_expires_one_cycle_plus_grace_after_the_measurement(void)
{
    aq_engine_t e;
    aq_engine_init(&e, 0);
    feed(&e, 400, 5, 0);
    aq_engine_on_co2(&e, 400, PM25_MAX_AGE_MS - 1);
    CHECK(aq_engine_evaluate(&e, PM25_MAX_AGE_MS - 1).pm25_valid);
    aq_engine_on_co2(&e, 400, PM25_MAX_AGE_MS);
    CHECK(!aq_engine_evaluate(&e, PM25_MAX_AGE_MS).pm25_valid);
}

static void a_slow_cycle_expires_after_its_own_cycle_not_three_cycles(void)
{
    aq_engine_t e;
    aq_engine_init(&e, 0);
    aq_settings_t s = e.settings;
    s.pms_cycle_s = 3600;
    aq_engine_set_settings(&e, &s, 0);
    feed(&e, 400, 5, 0);
    aq_engine_on_co2(&e, 400, 3630000 - 1);
    CHECK(aq_engine_evaluate(&e, 3630000 - 1).pm25_valid);
    aq_engine_on_co2(&e, 400, 3630000);
    CHECK(!aq_engine_evaluate(&e, 3630000).pm25_valid);
}

static void a_failed_scheduled_read_faults_at_once(void)
{
    aq_engine_t e;
    aq_engine_init(&e, 0);
    aq_settings_t s = e.settings;
    s.pms_cycle_s = 3600;
    aq_engine_set_settings(&e, &s, 0);
    feed(&e, 400, 40, 0);
    aq_engine_on_co2(&e, 400, 3630000);
    aq_engine_on_pm25_failed(&e);
    const aq_output_t out = aq_engine_evaluate(&e, 3630000);
    CHECK(!out.pm25_valid);
    CHECK(out.fault_alert);
    CHECK(!out.dust_alert);
}

static void a_reading_after_a_failed_read_clears_the_fault(void)
{
    aq_engine_t e;
    aq_engine_init(&e, 0);
    feed(&e, 400, 5, 0);
    aq_engine_on_pm25_failed(&e);
    aq_engine_on_co2(&e, 400, 100000);
    CHECK(aq_engine_evaluate(&e, 100000).fault_alert);
    const aq_output_t out = feed(&e, 400, 5, 100001);
    CHECK(!out.fault_alert);
    CHECK(out.pm25_valid);
    CHECK(out.pm25_age_s == 0);
}

static void a_failed_read_before_any_reading_faults_at_once(void)
{
    aq_engine_t e;
    aq_engine_init(&e, 0);
    aq_engine_on_co2(&e, 400, 40000);
    aq_engine_on_pm25_failed(&e);
    CHECK(aq_engine_evaluate(&e, 40000).fault_alert);
}

static void a_missing_first_reading_faults_after_the_first_reading_window(void)
{
    aq_engine_t e;
    aq_engine_init(&e, 0);
    aq_engine_on_co2(&e, 400, 89999);
    CHECK(!aq_engine_evaluate(&e, 89999).fault_alert);
    aq_engine_on_co2(&e, 400, 90000);
    CHECK(aq_engine_evaluate(&e, 90000).fault_alert);
}

static void a_cycle_change_does_not_hide_a_dead_sensor_for_long(void)
{
    aq_engine_t e;
    aq_engine_init(&e, 0);
    aq_settings_t s = e.settings;
    feed(&e, 400, 5, 0);
    // The sensor dies. The owner keeps changing the cycle, which must not keep the old reading alive.
    s.pms_cycle_s = 310;
    aq_engine_set_settings(&e, &s, 100000);
    s.pms_cycle_s = 320;
    aq_engine_set_settings(&e, &s, 300000);
    s.pms_cycle_s = 330;
    aq_engine_set_settings(&e, &s, 400000);
    aq_engine_on_co2(&e, 400, 100000 + PM25_RESCHEDULE_MS + 330000);
    CHECK(!aq_engine_evaluate(&e, 100000 + PM25_RESCHEDULE_MS + 330000).pm25_valid);
}

static void a_slower_cycle_validates_an_unexpired_reading_by_its_real_age(void)
{
    aq_engine_t e;
    aq_engine_init(&e, 0);
    aq_settings_t s = e.settings;
    feed(&e, 400, 5, 0);
    s.pms_cycle_s = 600;
    aq_engine_set_settings(&e, &s, 200000);
    aq_engine_on_co2(&e, 400, 629999);
    CHECK(aq_engine_evaluate(&e, 629999).pm25_valid);
    aq_engine_on_co2(&e, 400, 630000);
    CHECK(!aq_engine_evaluate(&e, 630000).pm25_valid);
}

static void a_shorter_cycle_gives_the_schedule_one_grace_window(void)
{
    aq_engine_t e;
    aq_engine_init(&e, 0);
    aq_settings_t s = e.settings;
    s.pms_cycle_s = 3600;
    aq_engine_set_settings(&e, &s, 0);
    feed(&e, 400, 5, 0);
    s.pms_cycle_s = 120;
    aq_engine_set_settings(&e, &s, 3000000);
    aq_engine_on_co2(&e, 400, 3000000 + PM25_RESCHEDULE_MS - 1);
    CHECK(aq_engine_evaluate(&e, 3000000 + PM25_RESCHEDULE_MS - 1).pm25_valid);
    aq_engine_on_co2(&e, 400, 3000000 + PM25_RESCHEDULE_MS);
    CHECK(!aq_engine_evaluate(&e, 3000000 + PM25_RESCHEDULE_MS).pm25_valid);
}

static void a_later_shrink_after_a_new_reading_gets_its_own_grace_window(void)
{
    aq_engine_t e;
    aq_engine_init(&e, 0);
    aq_settings_t s = e.settings;
    s.pms_cycle_s = 3600;
    aq_engine_set_settings(&e, &s, 0);
    feed(&e, 400, 5, 0);
    s.pms_cycle_s = 120;
    aq_engine_set_settings(&e, &s, 3000000);
    // A new reading ends the first grace window.
    feed(&e, 400, 5, 3050000);
    s.pms_cycle_s = 3600;
    aq_engine_set_settings(&e, &s, 3100000);
    s.pms_cycle_s = 120;
    aq_engine_set_settings(&e, &s, 3500000);
    aq_engine_on_co2(&e, 400, 3500000 + PM25_RESCHEDULE_MS - 1);
    CHECK(aq_engine_evaluate(&e, 3500000 + PM25_RESCHEDULE_MS - 1).pm25_valid);
    aq_engine_on_co2(&e, 400, 3500000 + PM25_RESCHEDULE_MS);
    CHECK(!aq_engine_evaluate(&e, 3500000 + PM25_RESCHEDULE_MS).pm25_valid);
}

static void a_change_that_keeps_the_reading_valid_adds_no_grace(void)
{
    aq_engine_t e;
    aq_engine_init(&e, 0);
    aq_settings_t s = e.settings;
    feed(&e, 400, 5, 0);
    // A 310 s cycle allows 340 s of age. The change came while the reading was young, so nothing is added.
    s.pms_cycle_s = 310;
    aq_engine_set_settings(&e, &s, 100000);
    aq_engine_on_co2(&e, 400, 339999);
    CHECK(aq_engine_evaluate(&e, 339999).pm25_valid);
    aq_engine_on_co2(&e, 400, 340000);
    CHECK(!aq_engine_evaluate(&e, 340000).pm25_valid);
}

static void a_shorter_cycle_just_before_expiry_still_gives_the_sensor_time_to_read(void)
{
    aq_engine_t e;
    aq_engine_init(&e, 0);
    aq_settings_t s = e.settings;
    s.pms_cycle_s = 3600;
    aq_engine_set_settings(&e, &s, 0);
    feed(&e, 400, 5, 0);
    // 140 s old is still inside the 150 s of the new cycle, but the sensor needs 30 s to settle before it answers.
    s.pms_cycle_s = 120;
    aq_engine_set_settings(&e, &s, 140000);
    aq_engine_on_co2(&e, 400, 175000);
    CHECK(!aq_engine_evaluate(&e, 175000).fault_alert);
    aq_engine_on_co2(&e, 400, 140000 + PM25_RESCHEDULE_MS);
    CHECK(!aq_engine_evaluate(&e, 140000 + PM25_RESCHEDULE_MS).pm25_valid);
}

// The sensor task after the change: it wakes on its next pass, waits for the sensor to settle, and then tries to
// read up to AQ_PMS_READ_ATTEMPTS times, each attempt taking its whole timeout and the next pass of the loop.
static void a_shortened_cycle_survives_the_wake_the_settling_and_the_retried_reads(void)
{
    const uint64_t changed_ms = 140000;
    const uint64_t loop_ms = 1000;
    const uint64_t read_timeout_ms = 3000; // PMS_READ_TIMEOUT_MS of the sensor task
    const uint64_t last_attempt_ms =
        changed_ms + loop_ms + AQ_PMS_SETTLE_MS + (AQ_PMS_READ_ATTEMPTS - 1) * (read_timeout_ms + loop_ms);
    const uint64_t answered_ms = last_attempt_ms + read_timeout_ms;

    aq_engine_t e;
    aq_engine_init(&e, 0);
    aq_settings_t s = e.settings;
    s.pms_cycle_s = 3600;
    aq_engine_set_settings(&e, &s, 0);
    feed(&e, 400, 5, 0);
    s.pms_cycle_s = 120;
    aq_engine_set_settings(&e, &s, changed_ms);
    // No pass of the loop until the last retry answers may report a fault.
    for (uint64_t t = changed_ms; t <= answered_ms; t += loop_ms) {
        aq_engine_on_co2(&e, 400, t);
        const aq_output_t out = aq_engine_evaluate(&e, t);
        CHECK(!out.fault_alert);
        CHECK(out.level == AQ_GOOD);
    }
    const aq_output_t out = feed(&e, 400, 5, answered_ms);
    CHECK(!out.fault_alert);
    CHECK(out.pm25_age_s == 0);
}

static void a_shortened_cycle_faults_at_once_when_every_retried_read_fails(void)
{
    aq_engine_t e;
    aq_engine_init(&e, 0);
    aq_settings_t s = e.settings;
    s.pms_cycle_s = 3600;
    aq_engine_set_settings(&e, &s, 0);
    feed(&e, 400, 5, 0);
    s.pms_cycle_s = 120;
    aq_engine_set_settings(&e, &s, 140000);
    aq_engine_on_co2(&e, 400, 183000);
    aq_engine_on_pm25_failed(&e);
    CHECK(aq_engine_evaluate(&e, 183000).fault_alert);
}

static void the_grace_never_outlasts_what_the_old_cycle_allowed(void)
{
    aq_engine_t e;
    aq_engine_init(&e, 0);
    aq_settings_t s = e.settings;
    feed(&e, 400, 5, 0);
    // Under the 300 s cycle the reading expires at 330 s. A shorter cycle set at 320 s must not extend that.
    s.pms_cycle_s = 120;
    aq_engine_set_settings(&e, &s, 320000);
    aq_engine_on_co2(&e, 400, 329999);
    CHECK(aq_engine_evaluate(&e, 329999).pm25_valid);
    aq_engine_on_co2(&e, 400, PM25_MAX_AGE_MS);
    CHECK(!aq_engine_evaluate(&e, PM25_MAX_AGE_MS).pm25_valid);
}

static void a_short_hold_still_needs_a_second_reading(void)
{
    aq_engine_t e;
    aq_engine_init(&e, 0);
    aq_settings_t s = e.settings;
    s.pms_cycle_s = 120;
    s.pm25_hold_s = 10;
    aq_engine_set_settings(&e, &s, 0);
    CHECK(!feed(&e, 400, 40, 0).dust_alert);
    CHECK(!feed(&e, 400, 40, 1000).dust_alert);
    CHECK(feed(&e, 400, 40, 120000).dust_alert);
}

// --- Per-channel verdicts, hysteresis and pending confirmation ---

static void channel_levels_follow_the_thresholds(void)
{
    aq_engine_t e;
    aq_engine_init(&e, 0);
    aq_output_t out = feed(&e, 900, 5, 0);
    CHECK(out.co2_level == AQ_MODERATE);
    CHECK(out.pm25_level == AQ_GOOD);
    CHECK(out.level == AQ_MODERATE);
    out = feed(&e, 400, 20, 1);
    CHECK(out.co2_level == AQ_GOOD);
    CHECK(out.pm25_level == AQ_MODERATE);
}

static void channel_level_is_unknown_without_a_valid_reading(void)
{
    aq_engine_t e;
    aq_engine_init(&e, 0);
    aq_engine_on_co2(&e, 400, 0);
    const aq_output_t out = aq_engine_evaluate(&e, 0);
    CHECK(out.co2_level == AQ_GOOD);
    CHECK(out.pm25_level == AQ_UNKNOWN);
}

static void a_value_at_poor_is_pending_until_the_hold_passes(void)
{
    aq_engine_t e;
    aq_engine_init(&e, 0);
    aq_output_t out = feed(&e, 1000, 5, 0);
    CHECK(out.co2_pending);
    CHECK(out.co2_level == AQ_MODERATE);
    CHECK(!out.pm25_pending);
    out = feed(&e, 1000, 5, CO2_HOLD_MS);
    CHECK(!out.co2_pending);
    CHECK(out.co2_level == AQ_POOR);
}

static void pending_dust_is_reported_before_the_second_reading(void)
{
    aq_engine_t e;
    aq_engine_init(&e, 0);
    aq_output_t out = feed(&e, 400, 40, 0);
    CHECK(out.pm25_pending);
    CHECK(out.pm25_level == AQ_MODERATE);
    out = feed(&e, 400, 40, PM25_HOLD_MS);
    CHECK(!out.pm25_pending);
    CHECK(out.pm25_level == AQ_POOR);
}

static void a_poor_channel_stays_poor_between_the_thresholds(void)
{
    aq_engine_t e;
    uint64_t t;
    activate_ventilate(&e, &t);
    aq_output_t out = feed(&e, 900, 5, t + 1);
    CHECK(out.co2_level == AQ_POOR);
    CHECK(!out.co2_pending);
    out = feed(&e, 799, 5, t + 2);
    CHECK(out.co2_level == AQ_GOOD);
}

static void a_dip_below_poor_ends_the_pending_state(void)
{
    aq_engine_t e;
    aq_engine_init(&e, 0);
    CHECK(feed(&e, 1000, 5, 0).co2_pending);
    CHECK(!feed(&e, 900, 5, 1000).co2_pending);
}

static void the_overall_level_is_the_worst_channel_level(void)
{
    aq_engine_t e;
    uint64_t t;
    activate_ventilate(&e, &t);
    const aq_output_t out = feed(&e, 900, 20, t + 1);
    CHECK(out.level == AQ_POOR);
    CHECK(out.co2_level == AQ_POOR);
    CHECK(out.pm25_level == AQ_MODERATE);
}

int main(void)
{
    RUN_TEST(level_unknown_until_both_sensors_report);
    RUN_TEST(co2_moderate_boundary_applies_at_once);
    RUN_TEST(pm25_moderate_boundary_applies_at_once);
    RUN_TEST(co2_level_becomes_poor_only_after_hold);
    RUN_TEST(pm25_level_becomes_poor_only_after_hold);
    RUN_TEST(poor_level_does_not_flicker_around_the_threshold);
    RUN_TEST(poor_level_clears_below_moderate);
    RUN_TEST(level_is_worst_of_both);
    RUN_TEST(ventilate_activates_after_hold);
    RUN_TEST(ventilate_timer_restarts_on_dip);
    RUN_TEST(ventilate_stays_active_between_thresholds);
    RUN_TEST(ventilate_clears_below_moderate);
    RUN_TEST(ventilate_reactivates_only_after_full_hold);
    RUN_TEST(dust_uses_own_thresholds);
    RUN_TEST(dust_does_not_activate_ventilate);
    RUN_TEST(hold_times_come_from_the_settings);
    RUN_TEST(no_fault_during_startup_grace);
    RUN_TEST(fault_after_co2_stale);
    RUN_TEST(fault_after_pm25_stale);
    RUN_TEST(other_alert_survives_single_sensor_fault);
    RUN_TEST(recovery_clears_fault_and_restarts_hold);
    RUN_TEST(no_sensor_is_valid_before_its_first_reading);
    RUN_TEST(output_names_the_valid_sensors);
    RUN_TEST(pm25_interval_change_keeps_an_established_fault);
    RUN_TEST(pm25_sample_clears_a_fault_after_interval_change);
    RUN_TEST(pm25_interval_change_gives_a_healthy_sensor_time);
    RUN_TEST(poor_co2_survives_a_pm25_fault);
    RUN_TEST(poor_dust_survives_a_co2_fault);
    RUN_TEST(moderate_or_good_is_not_reported_while_the_other_sensor_is_missing);
    RUN_TEST(poor_is_dropped_when_its_own_sensor_faults);
    RUN_TEST(pm25_age_counts_from_the_last_real_reading);
    RUN_TEST(pm25_age_is_unknown_before_the_first_reading);
    RUN_TEST(pm25_reading_expires_one_cycle_plus_grace_after_the_measurement);
    RUN_TEST(a_slow_cycle_expires_after_its_own_cycle_not_three_cycles);
    RUN_TEST(a_failed_scheduled_read_faults_at_once);
    RUN_TEST(a_reading_after_a_failed_read_clears_the_fault);
    RUN_TEST(a_failed_read_before_any_reading_faults_at_once);
    RUN_TEST(a_missing_first_reading_faults_after_the_first_reading_window);
    RUN_TEST(a_cycle_change_does_not_hide_a_dead_sensor_for_long);
    RUN_TEST(a_slower_cycle_validates_an_unexpired_reading_by_its_real_age);
    RUN_TEST(a_shorter_cycle_gives_the_schedule_one_grace_window);
    RUN_TEST(a_later_shrink_after_a_new_reading_gets_its_own_grace_window);
    RUN_TEST(a_change_that_keeps_the_reading_valid_adds_no_grace);
    RUN_TEST(a_shorter_cycle_just_before_expiry_still_gives_the_sensor_time_to_read);
    RUN_TEST(a_shortened_cycle_survives_the_wake_the_settling_and_the_retried_reads);
    RUN_TEST(a_shortened_cycle_faults_at_once_when_every_retried_read_fails);
    RUN_TEST(the_grace_never_outlasts_what_the_old_cycle_allowed);
    RUN_TEST(a_short_hold_still_needs_a_second_reading);
    RUN_TEST(channel_levels_follow_the_thresholds);
    RUN_TEST(channel_level_is_unknown_without_a_valid_reading);
    RUN_TEST(a_value_at_poor_is_pending_until_the_hold_passes);
    RUN_TEST(pending_dust_is_reported_before_the_second_reading);
    RUN_TEST(a_poor_channel_stays_poor_between_the_thresholds);
    RUN_TEST(a_dip_below_poor_ends_the_pending_state);
    RUN_TEST(the_overall_level_is_the_worst_channel_level);
    return MINITEST_RESULT();
}
