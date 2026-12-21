# Part dimensions for the enclosure

The model was built before the parts were ordered, so the sizes come from datasheets and shop listings. When the parts arrive, check them with a ruler, update the constants at the top of `enclosure.py`, and only then print.

The source column says where each size comes from: a drawing in the manufacturer datasheet, a seller listing, or an estimate that still has to be measured.

| Part | Size, mm | Source |
|---|---|---|
| PMS5003, body | 50 × 38 × 20.9 | drawing, page 14 |
| PMS5003, 4 small holes | first at 6 from the left edge, last at 18, about ∅2, centre 2.45 below the top face | drawing, diameter read from the figure |
| PMS5003, fan | centre at 35.8 from the left edge and at mid height, R9 and R6 | drawing |
| PMS5003, connector | slot 17 × 4.9, 5.5 from the edge, on the rear face | drawing |
| PMS5003 cable plug | sticks out up to 6 from the rear face | estimate |
| G5 adapter | 20 × 16 × 6, plug up to 4 | estimate |
| XIAO ESP32-C6, board | 21 × 17.8 | Seeed wiki |
| XIAO ESP32-C6, height with components | 5 | estimate |
| XIAO ESP32-C6, USB overhang past the board | 1.3 | estimate |
| USB-C plug with its overmold | 16 × 9 | assumption for the cable that will be used; measure it |
| Flat cable of the PMS5003 | 200 long, 10 × 1, bends no tighter than 3 mm inner radius, neither twisted nor creased, leaves each plug straight for 3 mm | assumption from "about 20 cm"; the real cable is not measured |
| Plugs of the cable | the sensor plug is 17 wide and the adapter plug 10 wide along X, and the cable leaves the end of each along its axis | assumption: the model's plug sizes are estimates, and the cable could leave at the side |
| Silicone wire | bends no tighter than 3.6 mm radius | assumption: three wire diameters |
| Tolerance of the foam stack | ±0.2 per side | assumption: PMS5003 height, print height and tape thickness together |
| XIAO ESP32-C6, BOOT, RESET and LED positions | at the USB end, exact place unknown | estimate |
| SCD41, module | 13.4 × 21.6 × 8.2 | listing |
| SCD41, sensor package | 10.1 × 10.1 × 6.5 | Sensirion datasheet |
| SCD41, board thickness | 1.6, so 6.6 on the front of the board | assumption: same as the XIAO board; it matches the listing thickness |
| SCD41, package place on the module | in the middle | assumption: the listing does not say |
| SCD41, back of the module with pads and soldered wires | 4.2 | estimate |
| ENS160+AHT21, blue module | 24 × 19 | listing |
| ENS160, thickness with wires | 6.5 | estimate |

## Layout decisions

### PMS5003 ports

Both ports are on one face of the sensor. The datasheet asks to keep that face close to the enclosure wall, or to put a shield between inlet and outlet so the air does not loop back. Here the face sits at the front wall, with a ribbed frame around and between the ports that stops 0.65 mm short of the sensor.

The frame must get 1 mm foam tape, including the 3 mm wide rib between the ports. Without it the two ports are joined by a through gap of about 14 mm², more than the area of the four small holes.

The drawing does not say which port is the inlet. The enclosure works either way, because the ports are separated and each opening is at least as large as its port, as the datasheet requires. The slots run the full height of the ports, so a sensor that differs a little from the drawing still gets air.

The PMS5003 has no screws. The datasheet gives no depth for its M2 holes, and the metal case must not be opened. The sensor rests on two strips of 1 mm foam tape on the floor, with no plastic rib under it, and lid pads hold it down through two more strips, so the fan has no rigid plastic path to shake; how much vibration still passes is not measured. Every tape is squeezed to 0.65 mm, which is 35%. With the assumed ±0.2 mm tolerance that is between 15% and 55%, and the loose end of the range (0.85 mm) still touches both faces. The front gasket uses the same gap.

The ports stay open when the sensor sits off its place by the 0.5 mm of side clearance and by the height tolerance; the tests move the ports and count the open area again.

### Sensor chambers

The SCD41 faces the side wall and the ENS160 the front wall. Partitions up to the lid separate them from the board and from the PMS5003, and a 1.1 mm baffle separates them from each other, so that warm air from the ENS160 does not reach the SCD41 directly and the two chambers breathe through their own slots. How much heat still passes is not measured. The only openings are the wire passage below the board and a slot in the baffle for the four ENS160 wires. Close both with foam tape once the wires are in. The SCD41 faces the wall farthest from the PMS5003 ports, and in the model the fan flow does not point at it: the PMS5003 ports are in the front wall and the SCD41 slots in the right wall. The baffle stops 0.3 mm short of the lid, like the other partitions, so that the lid can close.

The SCD41 package is 6.5 mm tall, so the board stands 7.1 mm from the wall instead of the 3.1 mm of the first model, and 0.6 mm of air is left in front of the package. The slots in the wall are as tall as the module, so wherever the package is on the module there is an opening in front of it. The rails are another matter: they grip the edges of the module and clear the package only if it is within 0.5 mm of the middle, which is assumed and has to be checked on the part.

The CAD result is only the geometry. How much the ENS160 and the board still warm the SCD41 is not measured; see the checks in the README.

### Board

The board lies on shelves near the top of its bay, with the USB port in the rear wall. Windows above it let the LED light out, give access to the buttons and let warm air escape; the air comes in low on the side wall.

The windows are large because the button and LED positions are unknown. They open the whole strip of the board next to the USB port and can be made smaller once the board is measured. The light shows from above and at an angle, but not straight from the side, because the LED sits about 9 mm below the top of the lid. A device that will stand above eye level needs a light pipe to the side wall.

The board is moved towards the side wall, 5.2 mm away from the PMS5003 case, to keep the antenna clear. The exact place of the antenna on the board is not in the data used here, so a keep-out volume covers the middle of the board end that is away from the USB connector, 8 mm deep and 3 mm above and below the board. No module, adapter or wire enters it, and the PMS5003 wires that rise to the pads D6 and D7 stay outside, at the board edges and under the board. Whether the enclosure costs signal is measured with the RSSI check in the README, not by the model. If Wi-Fi is weak inside the enclosure, connect an external antenna to the U.FL connector; the model has no opening for its cable yet.

### USB plug

The board sits so that the receptacle face is 0.3 mm behind the outer face of the rear wall, and the end of the board sits in a pocket in the wall. The overmold of the plug then stops against the wall and does not have to enter it. The opening is still 17 × 10 mm, which is the assumed 16 × 9 mm overmold with 0.5 mm of play on each side, so a plug that goes 1.5 mm deeper, as it would with a different overhang of the USB shell, still reaches the receptacle. The test moves a box of the overmold from the receptacle face out through the opening and checks that nothing touches it. The board can move 0.3 mm towards the rear wall and 0.5 mm towards the partition, and the lid finger holds it down.

### Wires and connectors

Short wires are soldered to the boards and joined by 4-way wire-to-wire connectors, so a part can be replaced without soldering. A mated connector is about 10 × 4.5 mm and 12 mm long (estimate, JST-PH 2.0 style). The connectors sit in the sensor chamber, at places set in `WIRE_CONNECTORS` and checked for collisions: 0.4 mm of air to the plastic and the parts on every side, which is 0.2 mm for the print and 0.2 mm for assembly play, where the first model had 0.1 mm. That gap does not hold against soft or flexible things: the ENS160 connector presses 0.4 mm into the foam on the wire slot, and in the compact enclosure it touches the SCD41 SDA wire where that wire comes down. The ENS160 connector lies flat on the level of the passage right behind the baffle, with the ENS160 wires running through it from end to end, and the SCD41 connector stands higher up in the loop of the SCD41 wires; how its leads enter and leave it is not modelled. The board is replaced together with its wires, whose connector passes through the 12 × 6.5 mm passage with 1 mm of room on every side; the test pushes a connector-sized box through it. Dupont housings are about 14 mm tall and do not fit on the module pins, so the wires are soldered straight to the module contacts.

The wire paths are set in `WIRES` in `enclosure.py` and checked against plastic, parts and wires of other nets. The model uses a wire diameter of 1.2 mm, an estimate for 26 to 28 AWG silicone wire. The XIAO pin order follows the standard pinout of this board family, and a test compares the pins the wires end on with the wiring table in the README and the GPIO numbers with `board_config.h`. The order on the modules and on the G5 adapter is a placeholder to check on the real parts.

Each net has its own column and level. The SCD41 wires leave the back of the module high and come down to the level of the passage behind the end of the ENS160 connector, so no wire of one sensor runs through the connector of the other. The test gives every 90° corner of a sensor wire the assumed radius of straight wire on both sides, and takes a shorter sideways step as an S-bend inside a neighbouring run only if that run is long enough for the step and its corners. The SCD41 wires for SDA and SCL come down straight above their pads, because the runs there are too short for a step. The PMS5003 leads are short placeholders and are not checked for bend radius.

Wires from the two sensors meet at 3V3, GND, D4 and D5, so two wires go to each of these pins and three to GND. A short splice with heat shrink under the board handles this and fits in the wire bay.

The ENS160 contact row runs along the long side of the module, so the seat holds it only by its short edges. Mount it with the contact row towards the passage, on the left when seen from the front.

The cable between the sensor and the adapter has no proven route in the compact enclosure, and this is stated here as a result of the model and not as a missing check: the flat cable is shown as a round 3 mm wire only to keep the space free. The pocket behind the sensor is 3129 mm³ as a box, but about 2560 mm³ once the plug, the other obstacles and the wires are cut out, below one and a half times the volume of a 200 mm cable. See the section on the flat cable route below. The length of the cable is not confirmed either.

### Assembly order

1. Solder the wires and fit the connectors.
2. Put foam tape on the frame in front of the PMS5003 and two strips on the floor under it, plug the cable into the sensor and lower it in.
3. Lay the adapter on the floor and plug the cable into it. In the deep variant the adapter is behind the sensor and the cable goes between the plugs on its serpentine.
4. Feed the board wires through the passage, connector first, and close the passage with a piece of tape.
5. Tilt the USB port into its opening and lower the board onto the shelves, with its rear edge in the pocket of the wall.
6. Slide the SCD41 and ENS160 in from above, pass the ENS160 wires through the slot in the baffle and close it with tape, and join the connectors.
7. Put tape on the lid pads, tilt the lid, hook the front catches into their grooves and press the rear down until it clicks.

### Lid

The lid has two rigid hooks at the front and two flexible snaps at the back. It closes by turning about the hooks: tilt it about 14°, hook it in and lower the rear. The underside of the front edge is tapered by 0.65 mm so the lid can turn, which shows as a thin shadow line. A thin tool through the windows in the rear wall releases the snaps. No screws are needed.

Printed lid down, the snap tabs bend across the print layers, so their strain is limited to 2%. The calculation gives about 2% while the lid closes, so the first print has to show whether they hold.

### Cooling, estimate

The enclosure surface is 0.0158 m². With a heat transfer coefficient of about 10 W/m²·K for free convection and radiation, a closed enclosure warms by 3 °C at 0.5 W and by 6 °C at 1 W, and the slots reduce this. That is harmless for the parts. It only shifts the temperature and humidity readings, which the temperature offset setting corrects on the assembled device. The estimate is rough, so the assembled device still needs a 2-hour comparison against an ordinary thermometer.

### Placement

Put the device at least 20 cm above the floor and out of the flow of an air purifier, as the PMS5003 datasheet requires.

## Which variant can be assembled

Under the assumptions about the cable in the table above, only the deep variant has a route for the cable from plug to plug in the model. The compact one is a fit study. Its parts, sensor wires and openings fit, but the plug of the sensor ends 0.35 mm from the rear wall and the flat cable cannot leave it. It is usable only if the real cable leaves the plug differently, at the side or through a right-angle plug, which has to be checked on the part before anything is printed. Neither variant has been printed or assembled.

## Flat cable route

The cable is 10 mm wide and 1 mm thick, and it bends only about its width, which lies along X. Its centre line is then a curve in one plane of Y and Z, the same along the whole cable. Both plugs are wider than 10 mm along X, so the cable leaves the end of the sensor plug along +Y and arrives at the adapter along +Y, into a plug that faces the sensor. `ribbon.py` builds such a route from straight runs and circular arcs; the tests turn it into a solid and check it against the plastic, the parts and the wires.

Compact enclosure. The plug of the sensor spans 30 to 47 mm along X and the cable leaves it in the band from 33.5 to 43.5 mm, while the plug of the adapter is at 61.6 to 71.6 mm, so the two are not in one band, and a cable that is not twisted or creased cannot join them. The rear wall is 0.35 mm behind the end of the sensor plug, and the first bend needs 3 mm of straight run and the bend radius. No route is proven for a cable of any length here, and the model does not say that any length fits. A twist of 90° needs a long run of cable, and the depth there is 4 mm. A cable that is creased at 45° is outside the limit on bend radius that this model uses.

Deep variant. The adapter lies behind the sensor, 16 across and 20 deep so that it covers the heights of the pads on the board, with its plug in line with the plug of the sensor. The cable goes up from the sensor plug, back and forth on eight vertical legs, and down to the adapter plug: 200.0 mm of centre line with a bend radius of 3.5 mm on the inside, 0.5 mm more than the limit, and 7 mm of air between the legs. The enclosure is 80 × 144.15 × 30 mm, which fits the 180 × 180 mm bed. Everything that is tied to the rear wall moves back with it: the board, the USB opening, the partitions behind the sensor chambers and the SCD41, which stands against that partition. The PMS5003, the ENS160 and the baffle stay at the front, so the SCD41 chamber becomes longer. The tests that check the compact enclosure run on the deep variant too, with the checks of the cable added, and the compact suite starts that run.

The deep variant is optional and the compact one stays the default. What it costs:

- The enclosure is 144.15 mm deep instead of 50 mm, nearly three times as long, with that much more material and print time, on a longer footprint.
- The adapter leaves its place under the board. Its four wires to the board are longer and are placeholders in the model.
- The board, the USB connector and the SCD41 move back with the rear wall, so the sensor wires are about 95 mm longer and the connectors have to be planned on that length.
- The lid is one piece of the full depth, held by the two front hooks and the two rear snaps only. Whether it lies flat and stays closed on that length is not checked by the model and may need catches along the sides.
- The cable route needs the cable to take the shape of the route and stay in it; the model has no clips that hold it there.

## What the model proves and what it does not

The tests prove geometry on the CAD solids: the parts and wires do not touch the plastic or each other, the openings are as large as the ports, the lid closes, and the printed parts are single valid solids inside 80 × 50 × 30 mm for the compact enclosure. They do not prove anything about a part that has not been measured: every row of the table above that is an estimate or an assumption, the heat of the board and the ENS160 on the SCD41, the Wi-Fi signal, the real length of the PMS5003 cable and the size of the USB overmold. Those are checked on the assembled device; the procedures are in the README.
