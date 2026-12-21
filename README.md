# Matter air quality sensor

A DIY air quality sensor for Apple Home. It measures CO2, PM2.5 and VOC, joins Home over Matter on 2.4 GHz Wi-Fi, and fits in an 80 × 50 × 30 mm 3D printed enclosure. It runs on USB power and has no screen.

Apple Home shows CO2, PM2.5, PM10 and TVOC in the air quality tile, plus temperature and humidity from the SCD41. The overall level is the worse of CO2 and PM2.5; VOC is shown but does not change the level. If one of the two sensors has failed, a valid Poor level of the other one is still shown, together with the fault; any lower level is Unknown, never Good.

| Level | CO2 | PM2.5 |
|---|---|---|
| Good | below 800 ppm | below 15 µg/m³ |
| Moderate | from 800 ppm | from 15 µg/m³ |
| Poor | from 1000 ppm for 2 minutes | from 35 µg/m³ in readings that span 5 minutes |

The level leaves Poor only once the value drops below the Moderate threshold, so it does not flicker around the limit. The thresholds and both hold times can be changed on the device web page.

The PMS5003 is read once per interval, 5 minutes by default, and the dust level is never assumed to be constant between two readings. Poor needs a first reading at the threshold and then as many further readings as it takes to cover the hold, so with the defaults it appears 5 to 10 minutes after the dust starts. With a hold shorter than the interval it still needs a second reading. The device page and the `settings` console command show the window for the saved interval and hold. A PMS5003 reading counts as current for one interval plus 30 seconds, counted from the moment it was measured; changing the interval does not renew an old reading. After the interval is shortened, a reading that would expire before the sensor can take a new one stays current for up to 90 seconds more, once, and never longer than the old interval allowed. A read that fails three times in a row, or a wake command that cannot be sent, marks the sensor as failed at once, and it is tried again after the interval, but after at most 5 minutes.

Thresholds are whole numbers. Each Moderate threshold has to be below its Poor threshold, and the PM2.5 Moderate threshold has to be at least 1. Settings saved by an earlier firmware that break this are repaired at start: the pair that is not valid goes back to its defaults, the rest is kept.

## Status

The firmware builds for the XIAO ESP32-C6 and fits the 4 MB flash with two update slots. It has been tested on a XIAO ESP32-S3 without sensors: pairing with Apple Home, the demo values, the device page and a firmware update through the page all work. The parts have arrived and are being checked on the bench; the real sensors, the C6 board itself and the printed enclosure have not been tested yet. The enclosure sizes come from datasheets and shop listings and will be corrected once the parts are measured.

## Parts

| Part | Notes |
|---|---|
| [Seeed XIAO ESP32-C6](https://www.aliexpress.com/item/1005010295660092.html) | 4 MB flash, ceramic antenna, U.FL for an external one |
| [SCD41 module](https://www.aliexpress.com/item/1005008696769890.html) | CO2, temperature and humidity over I2C; pick the SCD41 variant |
| [ENS160+AHT21 module, blue](https://www.aliexpress.com/item/1005004761725413.html) | TVOC over I2C; the AHT21 on the same board is not used |
| [PMS5003 with G5 adapter and cable](https://www.aliexpress.com/item/1005008530758518.html) | PM1, PM2.5 and PM10 over UART, 5 V supply |
| [28 AWG silicone wire](https://www.aliexpress.com/item/1005008467990750.html) | for the wiring inside the enclosure |
| [JST-PH 2.0 4-pin pigtails](https://www.aliexpress.com/item/1005006227685119.html) | two pairs, so the sensors unplug without soldering |
| [1 mm double-sided foam tape](https://www.aliexpress.com/item/1005006341630347.html) | seals the PMS5003 ports, carries the sensor on the floor and holds it down |
| [Heat shrink kit](https://www.aliexpress.com/item/1005009874296174.html) | for the four wire splices under the board |
| [Female-to-female Dupont wires](https://www.aliexpress.com/item/1005004937144019.html) | for the first test on the bench |

The parts cost about 65 USD for one unit as of November 2026. A USB-C data cable and a 5 V charger rated at 1 A or more are also needed.

## Wiring

| From | To the XIAO | Notes |
|---|---|---|
| SCD41 VCC | 3V3 | not 5 V |
| SCD41 GND | GND | |
| SCD41 SDA | D4 (GPIO22) | |
| SCD41 SCL | D5 (GPIO23) | |
| ENS160+AHT21 VIN | 3V3 | never 5 V; check the module on its own first and leave its 3V3 pin unconnected |
| ENS160 GND | GND | |
| ENS160 SDA | D4 (GPIO22) | shares the bus with the SCD41 |
| ENS160 SCL | D5 (GPIO23) | shares the bus with the SCD41 |
| ENS160 ADD, CS | not connected until their voltage is measured | limit is VDDIO + 0.3 V |
| PMS5003 VCC | 5V | through the adapter |
| PMS5003 GND | GND | |
| PMS5003 TX | D7 (GPIO17, UART1 RX) | |
| PMS5003 RX | D6 (GPIO16, UART1 TX) | |

GPIO3 and GPIO14 drive the antenna switch and stay free of sensors. The pins of every board are in [firmware/main/board_config.h](firmware/main/board_config.h).

## Firmware

The firmware is written in C and C++ for ESP-IDF v6.0.2 and esp-matter v1.6.1. With both installed in `~/esp`:

```bash
source ~/esp/esp-idf/export.sh
source ~/esp/esp-matter/export.sh
cd firmware
idf.py -D SDKCONFIG_DEFAULTS="sdkconfig.defaults;sdkconfig.local" build flash monitor
```

`sdkconfig.local` holds the settings of one unit and is not committed. The device page stays off until it sets a password:

```
CONFIG_AQ_WEB_PASSWORD="choose-a-password"
```

More configuration fragments can be added to the list:

| Fragment | What it does |
|---|---|
| `sdkconfig.debug` | full logs and error names |
| `sdkconfig.demo` | Matter with demo values that change every 40 seconds, for checking Apple Home without sensors |
| `sdkconfig.bringup` | without Matter: first switches the LED pin low and high to show which level lights it, then prints the readings of every sensor it finds; reset the board after connecting a sensor |
| `sdkconfig.board-s3` | builds for a XIAO ESP32-S3 test board |

The XIAO ESP32-C6 uses its ceramic antenna. To use an antenna on its U.FL connector instead, add `CONFIG_AQ_EXTERNAL_ANTENNA=y` to `sdkconfig.local`. The XIAO ESP32-S3 test board needs its 2.4 GHz antenna on the U.FL connector, otherwise it finds no Wi-Fi networks.

The device uses the Matter test vendor ID 0xFFF1, so Apple Home warns that the accessory is not certified; adding it anyway works. During pairing the iPhone has to be on the 2.4 GHz network.

### Device page and console

The device page is at the IP address of the device, with the login `admin` and the password from `sdkconfig.local`. It shows the readings, changes the thresholds, hold times, PM2.5 sampling interval and temperature offset, and installs a new firmware file. The page is in Ukrainian. The verdict of each reading comes from the device, so it matches the level sent to Matter: it shows the hold that is still running and the Poor level that is kept between the two thresholds. The page also shows how long ago the PMS5003 measured, and says in words whether the ENS160 is not found, warming up, lost or reporting invalid output.

The USB console has the commands `status`, `settings` and `log`. `status` also prints the Wi-Fi signal in dBm, the age of the PM2.5 reading, the level of each reading and the state of the ENS160.

Holding BOOT for 5 seconds erases the pairing and restarts the device. A short press lights the LED for 3 seconds to show the current state.

| LED | State |
|---|---|
| steady | starting, waiting for the first readings |
| blinks once a second | waiting to be added to Home |
| two short flashes every 2 seconds | added to Home, no Wi-Fi |
| blinks twice a second | the SCD41 or the PMS5003 does not respond |
| blinks very fast, then restart | erasing after a long BOOT press |
| three short flashes every 3 seconds | the ENS160 was found and then stopped answering, or reports invalid output; the air quality level is not affected |
| short flash every 30 seconds | everything works |

The three flashes appear only once the device is added to Home, has Wi-Fi and the first readings; before that the other patterns win. An ENS160 that was never found is not shown on the LED, because it may be left out on purpose: the page says `датчик не знайдено` and `status` prints `absent`.

### Checks on the first assembled unit

None of these has been done yet. They need the parts, a multimeter and, for the last two, a reference thermometer and hygrometer. Write the results next to the numbers they refer to.

Wiring and pin order. With the power off, check continuity from every module contact to the XIAO pin in the wiring table above. The order of the contacts on the modules and on the G5 adapter is not confirmed, so read the markings on the real parts. PMS5003 TX goes to D7 (the UART RX of the board) and RX to D6.

I2C pull-ups. The listings do not say whether the SCD41 and ENS160+AHT21 modules carry pull-up resistors, and the firmware also enables the internal ones on a bus of 100 kHz. With the power off, measure the resistance from SDA to 3V3 and from SCL to 3V3 with one module connected, then with both. They are in parallel on the bus. The I2C specification's lowest value for a 3 mA driver at 3.3 V is about 1 kΩ, so a combined value below that is too strong.

ENS160 voltages. Power the module alone from 3V3 and measure VIN, ADD and CS to GND before it goes near the board. The limit on ADD and CS is VDDIO + 0.3 V.

Fan power. Measure the 5V pin at the PMS5003 connector with the fan running while the device sends over Wi-Fi, and compare the lowest value with the supply range in the datasheet.

Enclosure fit. Print the base and the lid and dry-fit before assembling. Check that the PMS5003 rests on the foam strips and its ports line up with the slots, that the USB plug seats fully (measure its overmold; the opening is 17 × 10 mm and the model assumes 16 × 9 mm), that the BOOT, RESET and LED positions match the windows, that the connectors mate and unmate with the lid off, and that the lid closes. Measure the PMS5003 cable, its width and thickness too: the compact enclosure has no proven route for any flat cable between the sensor and the adapter, and the deep variant described below has one for 200 mm.

Temperature offset. Run the closed device powered for at least 2 hours in steady air, 20 cm or more above the floor and out of any air flow, with a reference thermometer beside it. Read the SCD41 temperature on the device page or in `status` for the last 30 minutes together with the reference. The new offset is the saved offset plus the average of (device − reference); change it on the page. The humidity is computed from the corrected temperature, so compare it with a reference hygrometer after the change.

Heat from the board and the ENS160. Compare the SCD41 reading with the reference in each of these states, after the reading stops drifting in each: lid closed and open; ENS160 connector plugged and unplugged; PMS5003 asleep (just before it wakes) and running (about 40 seconds after the fan starts); Wi-Fi idle and loaded by a continuous ping from a computer. The differences between states show what the baffle and the offset do not remove. The temperature offset is a single number, so a difference between states cannot be corrected with it.

Wi-Fi signal. Put the device in its final place and read the signal from `status`, with the lid closed and open, with the ceramic antenna and with `CONFIG_AQ_EXTERNAL_ANTENNA=y`. The model keeps metal 5.2 mm away from the board on the PMS5003 side and keeps the antenna end free, but how much signal the enclosure costs is only known from this reading.

### Tests

The sensor protocols, the level logic, the settings, the ENS160 states and the LED states are tested on the computer, without ESP-IDF, and so is the logic of the device page:

```bash
cmake -S firmware/test_host -B build-host
cmake --build build-host
ctest --test-dir build-host
node --test firmware/test_ui/page_logic.test.mjs
```

## Enclosure

**Read this before printing.** The 80 × 50 × 30 mm enclosure is a fit study: the plug of the PMS5003 cable ends 0.35 mm from the rear wall (the 6 mm the plug sticks out is an estimate), so the flat cable cannot leave it as the model assumes it does. The deeper variant, 80 × 144 × 30 mm, is the one with a route for the cable under those assumptions. Neither has been printed. Check on the real PMS5003 how its cable leaves the plug before choosing.

The enclosure is a parametric [CadQuery](https://cadquery.readthedocs.io/) model. Its tests check, on the CAD solids, that the parts and wires fit without touching the plastic, that the air openings are large enough, that the USB plug and the connectors pass their openings, and that the lid can close. The tests say nothing about parts that have not been measured; [enclosure/dimensions.md](enclosure/dimensions.md) lists which sizes are assumptions.

```bash
python3 -m venv .venv
.venv/bin/pip install -r enclosure/requirements.txt
.venv/bin/pytest enclosure
.venv/bin/python enclosure/enclosure.py
```

The last command writes `base.stl`, `lid.stl`, the STEP files and `assembly.step` to `enclosure/out/`. With `ENCLOSURE_VARIANT=deep` in front of it, and in front of `pytest`, it builds the deep variant instead, 80 × 144 × 30 mm, and writes to `enclosure/out/deep/`. In the deep variant the PMS5003 adapter sits behind the sensor, and a 200 mm flat cable runs between the two plugs on a serpentine route; the compact enclosure, 80 × 50 × 30 mm, has no proven route for the cable at any length. See [enclosure/dimensions.md](enclosure/dimensions.md). Print in PETG, base and lid each with the outside face down. At full density the model's volume is about 40 g of PETG for the compact enclosure and 95 g for the deep one; the real weight depends on the infill and has not been measured. The part sizes, their sources, the layout decisions and the assembly order are in [enclosure/dimensions.md](enclosure/dimensions.md).

[virtual/3d-layout.html](virtual/3d-layout.html) shows the model in the browser. Serve the `virtual` folder over HTTP, for example with `python3 -m http.server`, so the page can load `enclosure-mesh.js`.

## Simulation

[virtual/README.md](virtual/README.md) explains how to run the Wokwi simulation of the sensors and the level logic.
