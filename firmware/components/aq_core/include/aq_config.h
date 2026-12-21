// The single place for the default air quality thresholds and timing.
// Owners change most of these from the device page; see aq_settings.h.
#pragma once

// CO2, ppm.
#define AQ_CO2_MODERATE_PPM 800.0f
#define AQ_CO2_POOR_PPM 1000.0f

// PM2.5, ug/m3.
#define AQ_PM25_MODERATE_UGM3 15.0f
#define AQ_PM25_POOR_UGM3 35.0f

// How long a value must stay at the Poor threshold before the level becomes Poor.
// The level leaves Poor only below the Moderate threshold, so it does not flicker.
#define AQ_CO2_HOLD_S 120u
#define AQ_PM25_HOLD_S 300u

// A PM2.5 reading can arrive a moment before a full interval has passed. Without this,
// a hold equal to the interval would need a third reading instead of a second.
#define AQ_PM25_HOLD_SLACK_MS 5000u

// A sensor with no valid reading for this long is reported as failed.
#define AQ_CO2_STALE_MS 60000u

// A PM2.5 reading stays valid for one cycle after it was measured, plus this time for the
// schedule to run (wake, settle, a retried read). Only a real measurement restarts the count.
#define AQ_PM25_AGE_GRACE_MS 30000u

// Without any reading yet, the PM2.5 sensor is reported as failed after this long:
// the first wake, the settling time and the read attempts fit well inside it.
#define AQ_PM25_FIRST_READING_MS 90000u

// When a shorter cycle would expire the last reading before the sensor can answer, the schedule gets
// this long, once per reading, to take a new one, but never past what the old cycle allowed.
#define AQ_PM25_RESCHEDULE_GRACE_MS 90000u

// PMS5003 duty cycle. The sensor needs 30 s after waking before its data is stable.
#define AQ_PMS_CYCLE_MS 300000u
#define AQ_PMS_SETTLE_MS 30000u
// A read that fails is tried again this many times in all, one pass of the loop apart, with the
// fan still running. Then the sensor is reported as failed and woken again after the retry period.
#define AQ_PMS_READ_ATTEMPTS 3u
#define AQ_PMS_RETRY_PERIOD_S 300u
#define AQ_PMS_USE_SLEEP 1

// How often the slowly changing values are sent to Matter. The air quality level is sent at once.
#define AQ_PUBLISH_PERIOD_MS 30000u

// Heat from the board raises the temperature the SCD41 reads. Tune in the real enclosure.
#define AQ_TEMP_OFFSET_C 4.0f
