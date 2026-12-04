#include "bringup.h"

#include <driver/gpio.h>
#include <esp_log.h>
#include <freertos/FreeRTOS.h>
#include <freertos/task.h>

#include "board_config.h"
#include "ens160.h"
#include "pms5003.h"
#include "scd41.h"

static const char *TAG = "bringup";

static constexpr uint32_t PMS_READ_TIMEOUT_MS = 3000;
static constexpr uint32_t CHECK_PERIOD_MS = 5000;
static constexpr int PMS_SLEEP_TEST_AFTER_CHECKS = 12;
static constexpr int PMS_SLEEP_TEST_LENGTH_CHECKS = 2;
static constexpr int LED_TEST_ROUNDS = 2;
static constexpr unsigned long LED_TEST_STEP_MS = 3000;

static void check_scd41()
{
    float co2{};
    float temperature{};
    float humidity{};
    const esp_err_t err = scd41_read(&co2, &temperature, &humidity);
    if (err == ESP_OK) {
        ESP_LOGI(TAG, "SCD41 CO2=%.0f ppm T=%.1f C RH=%.1f %%", co2, temperature, humidity);
    } else if (err != ESP_ERR_NOT_FOUND) {
        ESP_LOGE(TAG, "SCD41 read failed: %s", esp_err_to_name(err));
    }
}

static void check_pms5003()
{
    pms_reading_t reading{};
    const esp_err_t err = pms5003_read(&reading, PMS_READ_TIMEOUT_MS);
    if (err == ESP_OK) {
        ESP_LOGI(TAG, "PMS5003 PM1=%u PM2.5=%u PM10=%u ug/m3", reading.pm1, reading.pm25, reading.pm10);
    } else {
        ESP_LOGE(TAG, "PMS5003 read failed: %s", esp_err_to_name(err));
    }
}

static void check_ens160()
{
    ens160_reading_t reading{};
    const esp_err_t err = ens160_read(&reading);
    if (err == ESP_OK) {
        ESP_LOGI(TAG, "ENS160 TVOC=%u ppb validity=%d", reading.tvoc_ppb, reading.validity);
    } else if (err != ESP_ERR_NOT_FOUND) {
        ESP_LOGE(TAG, "ENS160 read failed: %s", esp_err_to_name(err));
    }
}

// Shows which pin level lights the board LED: watch the LED while the log names the level.
static void check_led_polarity()
{
    const gpio_config_t config = {
        .pin_bit_mask = 1ULL << BOARD_PIN_LED,
        .mode = GPIO_MODE_OUTPUT,
        .pull_up_en = GPIO_PULLUP_DISABLE,
        .pull_down_en = GPIO_PULLDOWN_DISABLE,
        .intr_type = GPIO_INTR_DISABLE,
    };
    if (gpio_config(&config) != ESP_OK) {
        ESP_LOGE(TAG, "LED pin setup failed");
        return;
    }
    const auto led_pin = static_cast<gpio_num_t>(BOARD_PIN_LED);
    for (int round = 0; round < LED_TEST_ROUNDS; round++) {
        ESP_LOGI(TAG, "LED test: GPIO%d LOW for %lu s", BOARD_PIN_LED, LED_TEST_STEP_MS / 1000);
        gpio_set_level(led_pin, 0);
        vTaskDelay(pdMS_TO_TICKS(LED_TEST_STEP_MS));
        ESP_LOGI(TAG, "LED test: GPIO%d HIGH for %lu s", BOARD_PIN_LED, LED_TEST_STEP_MS / 1000);
        gpio_set_level(led_pin, 1);
        vTaskDelay(pdMS_TO_TICKS(LED_TEST_STEP_MS));
    }
    ESP_LOGI(TAG, "LED test done");
}

static bool start_scd41()
{
    if (scd41_init(BOARD_PIN_I2C_SDA, BOARD_PIN_I2C_SCL) != ESP_OK) {
        return false;
    }
    uint64_t serial{};
    if (scd41_get_serial(&serial) != ESP_OK) {
        return false;
    }
    ESP_LOGI(TAG, "SCD41 serial=%012llX", static_cast<unsigned long long>(serial));
    return scd41_start() == ESP_OK;
}

static void set_pms5003_awake(bool awake)
{
    const esp_err_t err = pms5003_set_awake(awake);
    if (err != ESP_OK) {
        ESP_LOGE(TAG, "PMS5003 %s command failed: %s", awake ? "wake" : "sleep", esp_err_to_name(err));
    }
}

// Every sensor is optional, so the bench can add them one at a time; reset the board after connecting one.
void bringup_run()
{
    check_led_polarity();

    const bool has_scd41 = start_scd41();
    ESP_LOGI(TAG, "SCD41 %s", has_scd41 ? "found" : "not found");

    // The UART cannot tell whether a PMS5003 is attached, so it is always polled; a missing one logs read errors.
    const esp_err_t pms_err = pms5003_init(BOARD_PMS_UART_NUM, BOARD_PIN_PMS_TX, BOARD_PIN_PMS_RX);
    if (pms_err != ESP_OK) {
        ESP_LOGE(TAG, "PMS5003 UART setup failed: %s", esp_err_to_name(pms_err));
    } else {
        set_pms5003_awake(true);
    }

    const bool has_ens160 = ens160_init(BOARD_PIN_I2C_SDA, BOARD_PIN_I2C_SCL) == ESP_OK;
    ESP_LOGI(TAG, "ENS160 %s", has_ens160 ? "found" : "not found");

    // Periodically sleeps the PMS5003 so the fan stop can be checked by ear.
    for (int check = 0;; check++) {
        const int phase = check % (PMS_SLEEP_TEST_AFTER_CHECKS + PMS_SLEEP_TEST_LENGTH_CHECKS);
        if (pms_err == ESP_OK && phase == PMS_SLEEP_TEST_AFTER_CHECKS) {
            ESP_LOGI(TAG, "PMS5003 sleep requested, the fan should stop");
            set_pms5003_awake(false);
        } else if (pms_err == ESP_OK && phase == 0 && check != 0) {
            ESP_LOGI(TAG, "PMS5003 wake requested, the fan should start");
            set_pms5003_awake(true);
        }
        if (has_scd41) {
            check_scd41();
        }
        if (has_ens160) {
            check_ens160();
        }
        if (pms_err == ESP_OK && phase < PMS_SLEEP_TEST_AFTER_CHECKS) {
            check_pms5003();
        }
        vTaskDelay(pdMS_TO_TICKS(CHECK_PERIOD_MS));
    }
}
