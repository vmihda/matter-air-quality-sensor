// Decodes ENS160 registers and encodes its compensation input. Registers are little endian.
#pragma once

#include <stdbool.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

#define ENS160_REG_PART_ID 0x00
#define ENS160_REG_OPMODE 0x10
#define ENS160_REG_TEMP_IN 0x13
#define ENS160_REG_DEVICE_STATUS 0x20
#define ENS160_REG_DATA_TVOC 0x22

#define ENS160_OPMODE_IDLE 0x01
#define ENS160_OPMODE_STANDARD 0x02

typedef enum {
    ENS160_VALID_NORMAL = 0,
    ENS160_VALID_WARM_UP = 1,
    ENS160_VALID_INITIAL_START_UP = 2,
    ENS160_VALID_INVALID_OUTPUT = 3,
} ens160_validity_t;

typedef struct {
    ens160_validity_t validity;
    bool new_data;
    bool error;
    bool running;
} ens160_status_t;

bool ens160_is_part_id(const uint8_t raw[2]);
ens160_status_t ens160_decode_status(uint8_t raw);

// Warm-up and first start-up values are not trusted, so they are never shown as a reading.
bool ens160_is_reportable(ens160_validity_t validity);
bool ens160_is_warming_up(ens160_validity_t validity);

// What the owner is told about the ENS160. VOC is an extra reading, so none of these states changes
// the air quality level.
typedef enum {
    ENS160_STATE_ABSENT,  // never answered since boot: not fitted, or not connected
    ENS160_STATE_WARMING, // answering, still in warm-up or first start-up
    ENS160_STATE_OK,      // answering with a valid reading
    ENS160_STATE_LOST,    // answered before, then stopped answering or stopped sensing
    ENS160_STATE_INVALID, // answering, but its own validity flag says the output is invalid
} ens160_state_t;

typedef struct {
    ens160_state_t state;
    bool ever_answered;
} ens160_tracker_t;

void ens160_tracker_init(ens160_tracker_t *t);
// The sensor was found and started.
void ens160_tracker_on_started(ens160_tracker_t *t);
// The sensor answered with its validity flag.
void ens160_tracker_on_reading(ens160_tracker_t *t, ens160_validity_t validity);
// The sensor did not answer, or reported that sensing has stopped.
void ens160_tracker_on_silent(ens160_tracker_t *t);
// Lost and invalid are faults the owner should see; absent and warming are not.
bool ens160_state_is_fault(ens160_state_t state);
// "absent", "warming", "ok", "lost" or "invalid".
const char *ens160_state_name(ens160_state_t state);

// Kelvin times 64, the TEMP_IN format.
uint16_t ens160_encode_temperature(float celsius);

// Percent times 512, the RH_IN format.
uint16_t ens160_encode_humidity(float percent);

// Register address followed by TEMP_IN and RH_IN, ready for one I2C write.
void ens160_build_ambient_write(uint8_t out[5], float celsius, float percent);

uint16_t ens160_decode_tvoc_ppb(const uint8_t raw[2]);

// TVOC is calibrated on ethanol, so the result is an ethanol equivalent and not the mass of the real mixture.
float ens160_ppb_to_ugm3(uint16_t ppb);

#ifdef __cplusplus
}
#endif
