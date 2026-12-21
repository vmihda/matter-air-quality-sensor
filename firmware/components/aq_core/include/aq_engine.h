// Turns sensor readings into an air quality level and alert states.
#pragma once

#include <stdbool.h>
#include <stdint.h>

#include "aq_settings.h"

#ifdef __cplusplus
extern "C" {
#endif

// The enum values match the Matter AirQualityEnum.
typedef enum {
    AQ_UNKNOWN = 0,
    AQ_GOOD = 1,
    AQ_MODERATE = 3,
    AQ_POOR = 4,
} aq_level_t;

typedef struct {
    // The level sent to Matter: the worst level of the two channels. With one channel missing it is
    // Poor when the other channel is validly Poor, because the missing one cannot make that better,
    // and Unknown otherwise.
    aq_level_t level;
    // The level of each channel on its own, with the hold and the hysteresis applied. Unknown
    // when the channel has no valid reading.
    aq_level_t co2_level;
    aq_level_t pm25_level;
    // The value is at or above the Poor threshold, but the hold has not passed yet.
    bool co2_pending;
    bool pm25_pending;
    bool ventilate_alert;
    bool dust_alert;
    // A CO2 or PM2.5 sensor has failed. A fault does not stop a valid Poor level from being reported.
    bool fault_alert;
    bool co2_valid;
    bool pm25_valid;
    // Seconds since the PM2.5 sensor last measured, from the real measurement and not from the
    // schedule. Known once a first reading has arrived, and still reported when the reading has expired.
    bool pm25_age_known;
    uint32_t pm25_age_s;
} aq_output_t;

typedef struct {
    bool active;
    bool timing;
    uint64_t since_ms;
} aq_alert_t;

typedef struct {
    float value;
    bool has_value;
    uint64_t last_ms;
    bool faulted;
    aq_alert_t alert;
} aq_channel_t;

typedef struct aq_engine {
    aq_channel_t co2;
    aq_channel_t pm25;
    aq_settings_t settings;
    uint64_t started_ms;
    // After a shorter cycle that would expire the last PM2.5 reading before the sensor can answer, the schedule
    // gets one grace window to take a new reading. Only a new reading ends the window and allows another.
    bool pm25_regrace_pending;
    uint64_t pm25_regrace_until_ms;
} aq_engine_t;

// Starts with the default settings.
void aq_engine_init(aq_engine_t *e, uint64_t now_ms);

// A changed Poor threshold restarts the pending hold of its channel. A changed Moderate threshold does not,
// because the hold only counts time at or above the Poor threshold. A changed PM2.5 interval does not touch the
// age of the last reading: the reading is judged by when it was really measured against the new
// interval. If a shorter interval would expire it before the sensor can take a new one, it stays
// current for up to AQ_PM25_RESCHEDULE_GRACE_MS, once until the next reading, and never longer than
// the old interval allowed. A fault that has already happened stays until the sensor reports again.
void aq_engine_set_settings(aq_engine_t *e, const aq_settings_t *s, uint64_t now_ms);
void aq_engine_on_co2(aq_engine_t *e, float ppm, uint64_t now_ms);
void aq_engine_on_pm25(aq_engine_t *e, float ugm3, uint64_t now_ms);
// The PM2.5 sensor was asked for a reading and did not give one. This is a fault at once, without
// waiting for the old reading to expire; the next reading clears it.
void aq_engine_on_pm25_failed(aq_engine_t *e);
aq_output_t aq_engine_evaluate(aq_engine_t *e, uint64_t now_ms);

#ifdef __cplusplus
}
#endif
