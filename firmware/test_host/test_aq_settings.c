#include <math.h>
#include <stdio.h>
#include <string.h>

#include "aq_engine.h"
#include "aq_settings.h"
#include "minitest.h"

static aq_settings_t valid_settings(void)
{
    aq_settings_t s;
    aq_settings_defaults(&s);
    return s;
}

static void defaults_match_the_spec(void)
{
    const aq_settings_t s = valid_settings();
    CHECK_NEAR(s.co2_moderate_ppm, 800, 0.001);
    CHECK_NEAR(s.co2_poor_ppm, 1000, 0.001);
    CHECK_NEAR(s.pm25_moderate, 15, 0.001);
    CHECK_NEAR(s.pm25_poor, 35, 0.001);
    CHECK(s.co2_hold_s == 120);
    CHECK(s.pm25_hold_s == 300);
    CHECK(s.pms_cycle_s == 300);
    CHECK_NEAR(s.temp_offset_c, 4, 0.001);
    CHECK(aq_settings_validate(&s));
}

static void rejects_cycle_out_of_range(void)
{
    aq_settings_t s = valid_settings();
    s.pms_cycle_s = 119;
    CHECK(!aq_settings_validate(&s));
    s.pms_cycle_s = 120;
    CHECK(aq_settings_validate(&s));
    s.pms_cycle_s = 3600;
    CHECK(aq_settings_validate(&s));
    s.pms_cycle_s = 3601;
    CHECK(!aq_settings_validate(&s));
}

static void rejects_hold_out_of_range(void)
{
    aq_settings_t s = valid_settings();
    s.co2_hold_s = 9;
    CHECK(!aq_settings_validate(&s));
    s.co2_hold_s = 3601;
    CHECK(!aq_settings_validate(&s));
    s = valid_settings();
    s.pm25_hold_s = 9;
    CHECK(!aq_settings_validate(&s));
    s.pm25_hold_s = 3601;
    CHECK(!aq_settings_validate(&s));
    s.pm25_hold_s = 10;
    CHECK(aq_settings_validate(&s));
    s.pm25_hold_s = 3600;
    CHECK(aq_settings_validate(&s));
}

static void rejects_thresholds_out_of_order(void)
{
    aq_settings_t s = valid_settings();
    s.co2_moderate_ppm = 1100;
    CHECK(!aq_settings_validate(&s));
    s = valid_settings();
    s.pm25_moderate = 40;
    CHECK(!aq_settings_validate(&s));
}

static void rejects_values_out_of_range(void)
{
    aq_settings_t s = valid_settings();
    s.co2_moderate_ppm = 399;
    CHECK(!aq_settings_validate(&s));
    s = valid_settings();
    s.co2_poor_ppm = 5001;
    CHECK(!aq_settings_validate(&s));
    s = valid_settings();
    s.pm25_moderate = -1;
    CHECK(!aq_settings_validate(&s));
    s = valid_settings();
    s.pm25_poor = 1001;
    CHECK(!aq_settings_validate(&s));
    s = valid_settings();
    s.temp_offset_c = -0.1f;
    CHECK(!aq_settings_validate(&s));
    s = valid_settings();
    s.temp_offset_c = 20.1f;
    CHECK(!aq_settings_validate(&s));
}

static void rejects_not_a_number(void)
{
    aq_settings_t s = valid_settings();
    s.co2_poor_ppm = NAN;
    CHECK(!aq_settings_validate(&s));
}

static const char *const VALID_FORM =
    "co2_moderate=850&co2_poor=1100&pm25_moderate=12&pm25_poor=30"
    "&co2_hold_s=90&pm25_hold_s=240&cycle_s=600&temp_offset=2.5";

static void parses_a_complete_form(void)
{
    aq_settings_t s;
    CHECK(aq_settings_from_form(VALID_FORM, &s));
    CHECK_NEAR(s.co2_moderate_ppm, 850, 0.001);
    CHECK_NEAR(s.co2_poor_ppm, 1100, 0.001);
    CHECK_NEAR(s.pm25_moderate, 12, 0.001);
    CHECK_NEAR(s.pm25_poor, 30, 0.001);
    CHECK(s.co2_hold_s == 90);
    CHECK(s.pm25_hold_s == 240);
    CHECK(s.pms_cycle_s == 600);
    CHECK_NEAR(s.temp_offset_c, 2.5, 0.001);
}

static void form_rejects_missing_field(void)
{
    aq_settings_t s;
    CHECK(!aq_settings_from_form("co2_moderate=850&co2_poor=1100", &s));
}

static void form_rejects_garbage_number(void)
{
    aq_settings_t s;
    CHECK(!aq_settings_from_form(
        "co2_moderate=abc&co2_poor=1100&pm25_moderate=12&pm25_poor=30"
        "&co2_hold_s=90&pm25_hold_s=240&cycle_s=600&temp_offset=2.5",
        &s));
}

static void form_rejects_trailing_garbage(void)
{
    aq_settings_t s;
    CHECK(!aq_settings_from_form(
        "co2_moderate=850x&co2_poor=1100&pm25_moderate=12&pm25_poor=30"
        "&co2_hold_s=90&pm25_hold_s=240&cycle_s=600&temp_offset=2.5",
        &s));
}

static void form_rejects_negative_integer(void)
{
    aq_settings_t s;
    CHECK(!aq_settings_from_form(
        "co2_moderate=850&co2_poor=1100&pm25_moderate=12&pm25_poor=30"
        "&co2_hold_s=90&pm25_hold_s=240&cycle_s=-600&temp_offset=2.5",
        &s));
}

static void form_rejects_invalid_ranges(void)
{
    aq_settings_t s;
    CHECK(!aq_settings_from_form(
        "co2_moderate=850&co2_poor=1100&pm25_moderate=12&pm25_poor=30"
        "&co2_hold_s=90&pm25_hold_s=240&cycle_s=60&temp_offset=2.5",
        &s));
}

static void custom_threshold_applies(void)
{
    aq_engine_t e;
    aq_settings_t s = valid_settings();
    s.co2_poor_ppm = 1200;
    aq_engine_init(&e, 0);
    aq_engine_set_settings(&e, &s, 0);
    aq_engine_on_pm25(&e, 0, 0);
    aq_engine_on_co2(&e, 1000, 0);
    CHECK(aq_engine_evaluate(&e, 0).level == AQ_MODERATE);
    aq_engine_on_co2(&e, 1200, 0);
    aq_engine_on_pm25(&e, 0, 120000);
    aq_engine_on_co2(&e, 1200, 120000);
    CHECK(aq_engine_evaluate(&e, 120000).level == AQ_POOR);
}

static void alert_clears_below_the_custom_moderate_level(void)
{
    aq_engine_t e;
    aq_settings_t s = valid_settings();
    s.co2_moderate_ppm = 700;
    aq_engine_init(&e, 0);
    aq_engine_set_settings(&e, &s, 0);
    aq_engine_on_pm25(&e, 0, 0);
    aq_engine_on_co2(&e, 1000, 0);
    aq_engine_on_pm25(&e, 0, 120000);
    aq_engine_on_co2(&e, 1000, 120000);
    CHECK(aq_engine_evaluate(&e, 120000).ventilate_alert);
    aq_engine_on_co2(&e, 700, 120001);
    CHECK(aq_engine_evaluate(&e, 120001).ventilate_alert);
    aq_engine_on_co2(&e, 699, 120002);
    CHECK(!aq_engine_evaluate(&e, 120002).ventilate_alert);
}

static void stale_limit_follows_cycle(void)
{
    aq_engine_t e;
    aq_settings_t s = valid_settings();
    s.pms_cycle_s = 120;
    aq_engine_init(&e, 0);
    aq_engine_set_settings(&e, &s, 0);
    aq_engine_on_pm25(&e, 0, 0);
    aq_engine_on_co2(&e, 400, 149999);
    CHECK(!aq_engine_evaluate(&e, 149999).fault_alert);
    aq_engine_on_co2(&e, 400, 150000);
    CHECK(aq_engine_evaluate(&e, 150000).fault_alert);
}

static void threshold_change_restarts_pending_timer(void)
{
    aq_engine_t e;
    aq_settings_t s = valid_settings();
    aq_engine_init(&e, 0);
    aq_engine_on_pm25(&e, 0, 0);
    aq_engine_on_co2(&e, 1100, 0);
    s.co2_poor_ppm = 1200;
    aq_engine_set_settings(&e, &s, 115000);
    aq_engine_on_pm25(&e, 0, 120000);
    aq_engine_on_co2(&e, 1300, 120000);
    CHECK(!aq_engine_evaluate(&e, 120000).ventilate_alert);
    aq_engine_on_pm25(&e, 0, 240000);
    aq_engine_on_co2(&e, 1300, 240000);
    CHECK(aq_engine_evaluate(&e, 240000).ventilate_alert);
}

static void unrelated_change_keeps_pending_timer(void)
{
    aq_engine_t e;
    aq_settings_t s = valid_settings();
    aq_engine_init(&e, 0);
    aq_engine_on_pm25(&e, 0, 0);
    aq_engine_on_co2(&e, 1100, 0);
    s.pm25_poor = 40;
    aq_engine_set_settings(&e, &s, 115000);
    aq_engine_on_pm25(&e, 0, 120000);
    aq_engine_on_co2(&e, 1100, 120000);
    CHECK(aq_engine_evaluate(&e, 120000).ventilate_alert);
}

static void moderate_threshold_change_keeps_pending_timer(void)
{
    aq_engine_t e;
    aq_settings_t s = valid_settings();
    aq_engine_init(&e, 0);
    aq_engine_on_pm25(&e, 0, 0);
    aq_engine_on_co2(&e, 1100, 0);
    s.co2_moderate_ppm = 700;
    aq_engine_set_settings(&e, &s, 60000);
    aq_engine_on_pm25(&e, 0, 120000);
    aq_engine_on_co2(&e, 1100, 120000);
    CHECK(aq_engine_evaluate(&e, 120000).ventilate_alert);
}

static void threshold_change_keeps_active_alert(void)
{
    aq_engine_t e;
    aq_settings_t s = valid_settings();
    aq_engine_init(&e, 0);
    aq_engine_on_pm25(&e, 0, 0);
    aq_engine_on_co2(&e, 1100, 0);
    aq_engine_on_pm25(&e, 0, 120000);
    aq_engine_on_co2(&e, 1100, 120000);
    s.co2_poor_ppm = 1200;
    aq_engine_set_settings(&e, &s, 120000);
    CHECK(aq_engine_evaluate(&e, 120000).ventilate_alert);
}

static void shorter_cycle_gives_the_schedule_one_grace_window(void)
{
    aq_engine_t e;
    aq_settings_t s = valid_settings();
    s.pms_cycle_s = 3600;
    aq_engine_init(&e, 0);
    aq_engine_set_settings(&e, &s, 0);
    aq_engine_on_pm25(&e, 0, 0);
    s.pms_cycle_s = 120;
    aq_engine_set_settings(&e, &s, 3000000);
    aq_engine_on_co2(&e, 400, 3000000);
    CHECK(!aq_engine_evaluate(&e, 3000000).fault_alert);
    aq_engine_on_co2(&e, 400, 3089999);
    CHECK(!aq_engine_evaluate(&e, 3089999).fault_alert);
    aq_engine_on_co2(&e, 400, 3090000);
    CHECK(aq_engine_evaluate(&e, 3090000).fault_alert);
}

static void wake_is_due_before_the_first_reading(void)
{
    CHECK(aq_pms_wake_due(false, 0, 300, 0));
}

static void wake_follows_the_current_cycle(void)
{
    CHECK(!aq_pms_wake_due(true, 30000, 3600, 31000));
    CHECK(!aq_pms_wake_due(true, 30000, 120, 149999));
    CHECK(aq_pms_wake_due(true, 30000, 120, 150000));
}

// --- Thresholds: positive PM2.5, moderate strictly below poor, whole numbers ---

static void rejects_equal_co2_thresholds(void)
{
    aq_settings_t s = valid_settings();
    s.co2_moderate_ppm = 1000;
    s.co2_poor_ppm = 1000;
    CHECK(!aq_settings_validate(&s));
}

static void rejects_equal_pm25_thresholds(void)
{
    aq_settings_t s = valid_settings();
    s.pm25_moderate = 35;
    s.pm25_poor = 35;
    CHECK(!aq_settings_validate(&s));
}

static void rejects_a_zero_pm25_moderate_threshold(void)
{
    aq_settings_t s = valid_settings();
    s.pm25_moderate = 0;
    CHECK(!aq_settings_validate(&s));
    s.pm25_moderate = 1;
    CHECK(aq_settings_validate(&s));
}

static void rejects_thresholds_that_are_not_whole_numbers(void)
{
    aq_settings_t s = valid_settings();
    s.pm25_moderate = 14.6f;
    CHECK(!aq_settings_validate(&s));
    s = valid_settings();
    s.co2_poor_ppm = 1000.5f;
    CHECK(!aq_settings_validate(&s));
}

static void accepts_the_highest_threshold_pairs(void)
{
    aq_settings_t s = valid_settings();
    s.co2_moderate_ppm = 4999;
    s.co2_poor_ppm = 5000;
    s.pm25_moderate = 999;
    s.pm25_poor = 1000;
    CHECK(aq_settings_validate(&s));
}

static const char *form_with(const char *thresholds)
{
    static char body[256];
    snprintf(body, sizeof(body), "%s&co2_hold_s=90&pm25_hold_s=240&cycle_s=600&temp_offset=2.5", thresholds);
    return body;
}

static void form_rounds_thresholds_to_whole_numbers(void)
{
    aq_settings_t s;
    CHECK(aq_settings_from_form(form_with("co2_moderate=850.4&co2_poor=1100.5&pm25_moderate=11.6&pm25_poor=30.2"), &s));
    CHECK_NEAR(s.co2_moderate_ppm, 850, 0.001);
    CHECK_NEAR(s.co2_poor_ppm, 1101, 0.001);
    CHECK_NEAR(s.pm25_moderate, 12, 0.001);
    CHECK_NEAR(s.pm25_poor, 30, 0.001);
}

static void form_rejects_thresholds_that_round_to_the_same_value(void)
{
    aq_settings_t s;
    CHECK(!aq_settings_from_form(form_with("co2_moderate=850&co2_poor=850.4&pm25_moderate=12&pm25_poor=30"), &s));
    CHECK(!aq_settings_from_form(form_with("co2_moderate=850&co2_poor=1100&pm25_moderate=14.6&pm25_poor=15.4"), &s));
}

static void form_rejects_a_pm25_moderate_that_rounds_to_zero(void)
{
    aq_settings_t s;
    CHECK(!aq_settings_from_form(form_with("co2_moderate=850&co2_poor=1100&pm25_moderate=0.4&pm25_poor=30"), &s));
    CHECK(aq_settings_from_form(form_with("co2_moderate=850&co2_poor=1100&pm25_moderate=0.5&pm25_poor=30"), &s));
    CHECK_NEAR(s.pm25_moderate, 1, 0.001);
}

static void form_rejects_equal_thresholds(void)
{
    aq_settings_t s;
    CHECK(!aq_settings_from_form(form_with("co2_moderate=900&co2_poor=900&pm25_moderate=12&pm25_poor=30"), &s));
    CHECK(!aq_settings_from_form(form_with("co2_moderate=850&co2_poor=1100&pm25_moderate=30&pm25_poor=30"), &s));
}

// --- Settings saved by an earlier firmware ---

static void repair_leaves_valid_settings_alone(void)
{
    aq_settings_t s = valid_settings();
    const aq_settings_t before = s;
    CHECK(!aq_settings_repair(&s));
    CHECK(memcmp(&s, &before, sizeof(s)) == 0);
}

static void repair_replaces_an_equal_pm25_pair_and_keeps_the_rest(void)
{
    aq_settings_t s = valid_settings();
    s.pm25_moderate = 0;
    s.pm25_poor = 0;
    s.co2_poor_ppm = 1200;
    s.temp_offset_c = 3.5f;
    CHECK(aq_settings_repair(&s));
    CHECK_NEAR(s.pm25_moderate, 15, 0.001);
    CHECK_NEAR(s.pm25_poor, 35, 0.001);
    CHECK_NEAR(s.co2_poor_ppm, 1200, 0.001);
    CHECK_NEAR(s.temp_offset_c, 3.5, 0.001);
    CHECK(aq_settings_validate(&s));
}

static void repair_replaces_an_equal_co2_pair(void)
{
    aq_settings_t s = valid_settings();
    s.co2_moderate_ppm = 900;
    s.co2_poor_ppm = 900;
    s.pm25_poor = 50;
    CHECK(aq_settings_repair(&s));
    CHECK_NEAR(s.co2_moderate_ppm, 800, 0.001);
    CHECK_NEAR(s.co2_poor_ppm, 1000, 0.001);
    CHECK_NEAR(s.pm25_poor, 50, 0.001);
    CHECK(aq_settings_validate(&s));
}

static void repair_rounds_fractional_thresholds(void)
{
    aq_settings_t s = valid_settings();
    s.pm25_moderate = 14.6f;
    s.pm25_poor = 34.4f;
    CHECK(aq_settings_repair(&s));
    CHECK_NEAR(s.pm25_moderate, 15, 0.001);
    CHECK_NEAR(s.pm25_poor, 34, 0.001);
    CHECK(aq_settings_validate(&s));
}

static void repair_resets_thresholds_that_round_to_one_value(void)
{
    aq_settings_t s = valid_settings();
    s.pm25_moderate = 14.6f;
    s.pm25_poor = 15.4f;
    CHECK(aq_settings_repair(&s));
    CHECK_NEAR(s.pm25_moderate, 15, 0.001);
    CHECK_NEAR(s.pm25_poor, 35, 0.001);
}

static void repair_resets_only_the_fields_that_are_out_of_range(void)
{
    aq_settings_t s = valid_settings();
    s.co2_hold_s = 5;
    s.pms_cycle_s = 90000;
    s.temp_offset_c = NAN;
    s.pm25_hold_s = 600;
    CHECK(aq_settings_repair(&s));
    CHECK(s.co2_hold_s == 120);
    CHECK(s.pms_cycle_s == 300);
    CHECK_NEAR(s.temp_offset_c, 4, 0.001);
    CHECK(s.pm25_hold_s == 600);
    CHECK(aq_settings_validate(&s));
}

static void repair_handles_not_a_number_thresholds(void)
{
    aq_settings_t s = valid_settings();
    s.co2_moderate_ppm = NAN;
    s.pm25_poor = INFINITY;
    CHECK(aq_settings_repair(&s));
    CHECK(aq_settings_validate(&s));
}

// --- What the owner can expect from the dust hold ---

static void detection_window_for_the_defaults(void)
{
    uint32_t min_s = 0;
    uint32_t max_s = 0;
    aq_pm25_detection_window_s(300, 300, &min_s, &max_s);
    CHECK(min_s == 300);
    CHECK(max_s == 600);
}

static void a_hold_shorter_than_the_cycle_still_needs_one_cycle(void)
{
    uint32_t min_s = 0;
    uint32_t max_s = 0;
    aq_pm25_detection_window_s(120, 10, &min_s, &max_s);
    CHECK(min_s == 120);
    CHECK(max_s == 240);
}

static void a_long_hold_needs_whole_cycles(void)
{
    uint32_t min_s = 0;
    uint32_t max_s = 0;
    aq_pm25_detection_window_s(120, 3600, &min_s, &max_s);
    CHECK(min_s == 3600);
    CHECK(max_s == 3720);
    aq_pm25_detection_window_s(300, 600, &min_s, &max_s);
    CHECK(min_s == 600);
    CHECK(max_s == 900);
}

static void the_longest_cycle_and_hold_need_one_cycle(void)
{
    uint32_t min_s = 0;
    uint32_t max_s = 0;
    aq_pm25_detection_window_s(3600, 3600, &min_s, &max_s);
    CHECK(min_s == 3600);
    CHECK(max_s == 7200);
}

static void the_window_matches_the_engine(void)
{
    // Whatever the window says, the engine must agree with it for every combination in a sample.
    const uint32_t cycles[] = {120, 300, 400, 3600};
    const uint32_t holds[] = {10, 125, 300, 305, 725, 3600};
    for (size_t c = 0; c < sizeof(cycles) / sizeof(cycles[0]); c++) {
        for (size_t h = 0; h < sizeof(holds) / sizeof(holds[0]); h++) {
            aq_engine_t e;
            aq_engine_init(&e, 0);
            aq_settings_t s = e.settings;
            s.pms_cycle_s = cycles[c];
            s.pm25_hold_s = holds[h];
            aq_engine_set_settings(&e, &s, 0);
            uint32_t min_s = 0;
            uint32_t max_s = 0;
            aq_pm25_detection_window_s(cycles[c], holds[h], &min_s, &max_s);
            uint64_t t = 0;
            unsigned readings = 0;
            for (;;) {
                aq_engine_on_co2(&e, 400, t);
                aq_engine_on_pm25(&e, 40, t);
                if (aq_engine_evaluate(&e, t).dust_alert) {
                    break;
                }
                readings++;
                t += (uint64_t)cycles[c] * 1000u;
            }
            CHECK((uint64_t)min_s * 1000u == t);
            CHECK(max_s == min_s + cycles[c]);
            CHECK(readings >= 1);
        }
    }
}

static void a_failed_sensor_is_retried_sooner_than_a_long_cycle(void)
{
    CHECK(aq_pms_retry_cycle_s(3600) == 300);
    CHECK(aq_pms_retry_cycle_s(300) == 300);
    CHECK(aq_pms_retry_cycle_s(120) == 120);
}

int main(void)
{
    RUN_TEST(threshold_change_restarts_pending_timer);
    RUN_TEST(unrelated_change_keeps_pending_timer);
    RUN_TEST(moderate_threshold_change_keeps_pending_timer);
    RUN_TEST(threshold_change_keeps_active_alert);
    RUN_TEST(shorter_cycle_gives_the_schedule_one_grace_window);
    RUN_TEST(wake_is_due_before_the_first_reading);
    RUN_TEST(wake_follows_the_current_cycle);
    RUN_TEST(defaults_match_the_spec);
    RUN_TEST(rejects_cycle_out_of_range);
    RUN_TEST(rejects_hold_out_of_range);
    RUN_TEST(rejects_thresholds_out_of_order);
    RUN_TEST(rejects_values_out_of_range);
    RUN_TEST(rejects_not_a_number);
    RUN_TEST(parses_a_complete_form);
    RUN_TEST(form_rejects_missing_field);
    RUN_TEST(form_rejects_garbage_number);
    RUN_TEST(form_rejects_trailing_garbage);
    RUN_TEST(form_rejects_negative_integer);
    RUN_TEST(form_rejects_invalid_ranges);
    RUN_TEST(custom_threshold_applies);
    RUN_TEST(alert_clears_below_the_custom_moderate_level);
    RUN_TEST(stale_limit_follows_cycle);
    RUN_TEST(rejects_equal_co2_thresholds);
    RUN_TEST(rejects_equal_pm25_thresholds);
    RUN_TEST(rejects_a_zero_pm25_moderate_threshold);
    RUN_TEST(rejects_thresholds_that_are_not_whole_numbers);
    RUN_TEST(accepts_the_highest_threshold_pairs);
    RUN_TEST(form_rounds_thresholds_to_whole_numbers);
    RUN_TEST(form_rejects_thresholds_that_round_to_the_same_value);
    RUN_TEST(form_rejects_a_pm25_moderate_that_rounds_to_zero);
    RUN_TEST(form_rejects_equal_thresholds);
    RUN_TEST(repair_leaves_valid_settings_alone);
    RUN_TEST(repair_replaces_an_equal_pm25_pair_and_keeps_the_rest);
    RUN_TEST(repair_replaces_an_equal_co2_pair);
    RUN_TEST(repair_rounds_fractional_thresholds);
    RUN_TEST(repair_resets_thresholds_that_round_to_one_value);
    RUN_TEST(repair_resets_only_the_fields_that_are_out_of_range);
    RUN_TEST(repair_handles_not_a_number_thresholds);
    RUN_TEST(detection_window_for_the_defaults);
    RUN_TEST(a_hold_shorter_than_the_cycle_still_needs_one_cycle);
    RUN_TEST(a_long_hold_needs_whole_cycles);
    RUN_TEST(the_longest_cycle_and_hold_need_one_cycle);
    RUN_TEST(the_window_matches_the_engine);
    RUN_TEST(a_failed_sensor_is_retried_sooner_than_a_long_cycle);
    return MINITEST_RESULT();
}
