// Settings that can change at runtime. Their defaults come from aq_config.h.
#pragma once

#include <stdbool.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

typedef struct {
    float co2_moderate_ppm;
    float co2_poor_ppm;
    float pm25_moderate;
    float pm25_poor;
    uint32_t co2_hold_s;
    uint32_t pm25_hold_s;
    uint32_t pms_cycle_s;
    float temp_offset_c;
} aq_settings_t;

void aq_settings_defaults(aq_settings_t *s);

// False for anything outside the allowed ranges, including NaN. Thresholds must be whole numbers,
// because the device page and Matter show them rounded; each Moderate threshold must be strictly
// below its Poor threshold, and the PM2.5 Moderate threshold must be at least 1.
bool aq_settings_validate(const aq_settings_t *s);

// Makes settings saved by an earlier firmware usable: rounds the thresholds, and puts the default in
// place of a threshold pair or any other field that is not valid. Valid fields are kept. Returns
// true when anything changed.
bool aq_settings_repair(aq_settings_t *s);

// Parses an application/x-www-form-urlencoded body. Every field is required. Thresholds are rounded
// to whole numbers first, then the result is validated.
bool aq_settings_from_form(const char *body, aq_settings_t *out);

// How long a failed PM2.5 sensor waits before it is woken again: the cycle, but at most five minutes.
uint32_t aq_pms_retry_cycle_s(uint32_t cycle_s);

// How long after the start of a pollution the dust alert can appear, in seconds. The alert needs a
// first reading at the Poor threshold and then enough further readings to cover the hold, and the
// readings come one cycle apart. The shortest time is when the pollution starts just before a
// reading, the longest when it starts just after one.
void aq_pm25_detection_window_s(uint32_t cycle_s, uint32_t hold_s, uint32_t *min_s, uint32_t *max_s);

// Whether the PMS5003 should wake now. Uses the current interval, so a change applies at once.
bool aq_pms_wake_due(bool woke_before, uint64_t last_wake_ms, uint32_t cycle_s, uint64_t now_ms);

#ifdef __cplusplus
}
#endif
