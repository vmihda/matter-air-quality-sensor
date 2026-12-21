"""Parametric printed enclosure for the air quality sensor.

Origin is the outer front-left-bottom corner. X runs to the right, Y to the back, Z up.
The sources of the part sizes and the layout decisions are in dimensions.md.
When a part is measured, change its size here; everything that depends on it follows.
"""
import json
import math
import os
from dataclasses import dataclass
from pathlib import Path

import cadquery as cq

import ribbon


@dataclass(frozen=True)
class Box:
    x0: float
    x1: float
    y0: float
    y1: float
    z0: float
    z1: float

    @property
    def volume(self) -> float:
        return (self.x1 - self.x0) * (self.y1 - self.y0) * (self.z1 - self.z0)

    def solid(self) -> cq.Workplane:
        size = (self.x1 - self.x0, self.y1 - self.y0, self.z1 - self.z0)
        return cq.Workplane("XY").box(*size, centered=False).translate((self.x0, self.y0, self.z0))


# Two layouts. "compact" is the enclosure of 80 x 50 x 30 mm. "deep" is the same enclosure made deeper, with the
# PMS5003 adapter behind the sensor so that the flat cable between them has a route; see dimensions.md. The deep
# one is chosen with the environment variable ENCLOSURE_VARIANT=deep, for the model, the tests and the export.
VARIANT = os.environ.get("ENCLOSURE_VARIANT", "compact")
if VARIANT not in ("compact", "deep"):
    raise ValueError(f"ENCLOSURE_VARIANT must be compact or deep, not {VARIANT!r}")

# Sizes that the flat cable route needs before the shell is known.
WALL = 2.0
FLOOR = 2.0
PMS_SIZE = (50.0, 38.0, 20.9)
PMS_FRAME_DEPTH = 1.0
PMS_PLUG_DEPTH = 6.0
GASKET_GAP = 0.65
FOAM_GAP = 0.65
PMS_INSET_X = 0.5

# Flat cable between the PMS5003 plug and the adapter. The length and the section are ASSUMPTIONS taken from
# "about 20 cm" and "8-way flat cable, about 10 x 1 mm": the real cable has not been measured.
RIBBON_LENGTH = 200.0
RIBBON_WIDTH = 10.0
RIBBON_THICKNESS = 1.0
# ASSUMPTION: the tightest bend of the ribbon, as an inner radius, and the radius the route is drawn with.
RIBBON_MIN_INNER_RADIUS = 3.0
RIBBON_INNER_RADIUS = 3.5
# ASSUMPTION: the ribbon leaves each plug straight for this long before it bends.
RIBBON_END_STRAIGHT = 3.0
# Air kept between the ribbon and the plastic, the parts and the wires.
RIBBON_CLEARANCE = 0.4
# ASSUMPTION about the plug: the ribbon leaves the end of the plug along its axis (+Y), is as wide as the plug
# allows along X and centred on it. The plug is 17 mm wide, the ribbon 10 mm.
_PMS_PLUG_X = (WALL + PMS_INSET_X + 27.5, WALL + PMS_INSET_X + 44.5)
RIBBON_BAND_X = (
    (_PMS_PLUG_X[0] + _PMS_PLUG_X[1]) / 2 - RIBBON_WIDTH / 2,
    (_PMS_PLUG_X[0] + _PMS_PLUG_X[1]) / 2 + RIBBON_WIDTH / 2,
)
PMS_PLUG_END_Y = WALL + PMS_FRAME_DEPTH + GASKET_GAP + PMS_SIZE[1] + PMS_PLUG_DEPTH
# The plug is 7 mm high and starts 6.5 mm above the underside of the sensor; the adapter plug is 5 mm high and
# starts 1 mm above the floor.
RIBBON_START_Z = FLOOR + FOAM_GAP + 6.5 + 3.5
RIBBON_END_Z = FLOOR + 1.0 + 2.5
ADAPTER_PLUG_DEPTH = 4.0
# The adapter board is 20 x 16 mm. Behind the sensor it lies the other way round, 16 across and 20 deep, so that
# it covers the heights of all the pads on the board.
ADAPTER_DEEP_SIZE = (16.0, 20.0, 6.0)
# The centres of the bottom turns of the serpentine of the deep variant sit this high, so that the outside of the
# turns is RIBBON_CLEARANCE above the floor.
_RIBBON_RADIUS = RIBBON_INNER_RADIUS + RIBBON_THICKNESS / 2
RIBBON_LEGS = 8
RIBBON_BOTTOM_TURN_Z = FLOOR + RIBBON_CLEARANCE + _RIBBON_RADIUS + RIBBON_THICKNESS / 2
RIBBON_ROUTE: "ribbon.Path | None" = (
    ribbon.serpentine_route(
        (PMS_PLUG_END_Y, RIBBON_START_Z),
        RIBBON_END_Z,
        _RIBBON_RADIUS,
        RIBBON_END_STRAIGHT,
        RIBBON_LEGS,
        RIBBON_BOTTOM_TURN_Z,
        RIBBON_THICKNESS,
        RIBBON_LENGTH,
    )
    if VARIANT == "deep"
    else None
)

# Shell
OUTER_X, OUTER_Z = 80.0, 30.0
OUTER_Y = (
    50.0
    if RIBBON_ROUTE is None
    else RIBBON_ROUTE.y + ADAPTER_PLUG_DEPTH + ADAPTER_DEEP_SIZE[1] + 0.5 + WALL
)
LID_PLATE = 2.0
BASE_Z = OUTER_Z - LID_PLATE
CORNER_RADIUS = 3.0
INNER_X0, INNER_X1 = WALL, OUTER_X - WALL
INNER_Y0, INNER_Y1 = WALL, OUTER_Y - WALL

# Fit and print settings
CLEARANCE = 0.5
# 1 mm foam tape between the PMS5003 and the frame, the floor and the lid pads. Compressed to this
# thickness it is 35% squeezed; the tolerance below moves that to between 15% and 55%.
GASKET_TAPE = 1.0
# ASSUMPTION, not measured: how far the PMS5003 height, the printed heights and the tape thickness can
# move the stack, per side. Measure the parts and the first print, then update.
PMS_STACK_TOLERANCE = 0.2
# Air gap and print tolerance around a mated sensor connector, per side. It was 0.1 mm.
CONNECTOR_CLEARANCE = 0.4
# Room around a connector that is pushed through the wire passage, per side.
PASSAGE_CLEARANCE = 1.0
# ASSUMPTION: a silicone wire bends no tighter than three times its diameter.
WIRE_MIN_BEND_RADIUS = 3.6
LID_FIT = 0.25
# Larger at the front wall: parts of the lid below the hooks swing towards it while the lid closes.
LID_FRONT_GAP = 0.4
PARTITION_TOP_GAP = 0.3
PARTITION_THICKNESS = 1.2
RAIL = 1.0
SLOT_WIDTH = 1.6
SLOT_PITCH = 3.0
CUT_OVERSHOOT = 0.2

# PMS5003: label up, air face against the front wall
PMS_FRAME_RIB = 1.0
PMS_FACE_Y = INNER_Y0 + PMS_FRAME_DEPTH + GASKET_GAP
PMS_X0 = INNER_X0 + CLEARANCE
PMS_Z0 = FLOOR + FOAM_GAP
PMS_BOX = Box(
    PMS_X0, PMS_X0 + PMS_SIZE[0],
    PMS_FACE_Y, PMS_FACE_Y + PMS_SIZE[1],
    PMS_Z0, PMS_Z0 + PMS_SIZE[2],
)
PMS_FRAME_Z0 = PMS_BOX.z0 + 0.1
PMS_FRAME_Z1 = PMS_BOX.z1
PMS_SLOT_Z0 = PMS_FRAME_Z0 + PMS_FRAME_RIB + 0.4
PMS_SLOT_Z1 = PMS_FRAME_Z1 - PMS_FRAME_RIB
PMS_SMALL_SLOT_X = PMS_X0 + 5.5
PMS_SMALL_SLOT_COUNT = 5
PMS_FAN_SLOT_X = PMS_X0 + 27.5
PMS_FAN_SLOT_COUNT = 6

# The ports are the parts of the air face that must stay open, from the datasheet drawing.
PMS_SMALL_PORTS = Box(PMS_X0 + 5.0, PMS_X0 + 19.0, INNER_Y0, PMS_FACE_Y, PMS_BOX.z1 - 3.45, PMS_BOX.z1 - 1.45)
PMS_SMALL_PORTS_AREA = 4 * 3.14159 * 1.0**2
_PMS_FAN_CENTER_Z = PMS_BOX.z1 - PMS_SIZE[2] / 2
PMS_FAN_PORT = Box(PMS_X0 + 26.8, PMS_X0 + 44.8, INNER_Y0, PMS_FACE_Y, _PMS_FAN_CENTER_Z - 9.0, _PMS_FAN_CENTER_Z + 9.0)
PMS_FAN_PORT_AREA = 3.14159 * (9.0**2 - 6.0**2)
PMS_DIVIDER_WIDTH = 3.0
PMS_DIVIDER_X = (PMS_SMALL_PORTS.x1 + PMS_FAN_PORT.x0) / 2

# Bay walls
PMS_WALL_X0 = PMS_BOX.x1 + CLEARANCE
PARTITION_X = PMS_WALL_X0 + PARTITION_THICKNESS
# Frame around the air face as (x0, x1, z0, z1): left, right, between the ports, bottom, top.
PMS_FRAME_RIBS = {
    "left": (INNER_X0, PMS_BOX.x0 + PMS_FRAME_RIB, PMS_FRAME_Z0, PMS_FRAME_Z1),
    "right": (PMS_BOX.x1 - PMS_FRAME_RIB, PMS_WALL_X0, PMS_FRAME_Z0, PMS_FRAME_Z1),
    "divider": (PMS_DIVIDER_X - PMS_DIVIDER_WIDTH / 2, PMS_DIVIDER_X + PMS_DIVIDER_WIDTH / 2, PMS_FRAME_Z0, PMS_FRAME_Z1),
    "bottom": (INNER_X0, PMS_WALL_X0, PMS_FRAME_Z0, PMS_FRAME_Z0 + PMS_FRAME_RIB),
    "top": (INNER_X0, PMS_WALL_X0, PMS_FRAME_Z1 - PMS_FRAME_RIB, PMS_FRAME_Z1),
}
# Foam strips under the PMS5003, as x spans over its bottom face.
PMS_FLOOR_FOAM_SPANS = ((PMS_BOX.x0 + 3.5, PMS_BOX.x0 + 9.5), (PMS_BOX.x1 - 9.5, PMS_BOX.x1 - 3.5))
# Lid pads that hold the PMS5003 through foam tape, as x spans over its top face.
PMS_LID_PADS = ((PMS_BOX.x0 + 5.5, PMS_BOX.x0 + 8.5), (PMS_BOX.x1 - 8.5, PMS_BOX.x1 - 5.5))
PMS_LID_PAD_Y = (PMS_BOX.y0 + 2.5, PMS_BOX.y1 - 3.5)
# XIAO ESP32-C6: USB towards the back wall. The USB shell overhang is an estimate. The board is placed so
# that the receptacle face is USB_RECESS behind the outer wall face: the plug's overmold then stops against
# the wall, and the opening only has to pass it, not hold it. The board end sits in a pocket in the rear wall.
XIAO_SIZE = (17.8, 21.0, 5.0)
USB_SHELL = (9.0, 1.3, 3.2)
USB_RECESS = 0.3
# ASSUMPTION for the cable that will be used: the overmold of a USB-C plug. Measure it and update.
USB_OVERMOLD = (16.0, 9.0)
USB_REAR_PLAY = 0.3
XIAO_Y1 = OUTER_Y - USB_RECESS - USB_SHELL[1]
XIAO_Y0 = XIAO_Y1 - XIAO_SIZE[1]
BOARD_BAY_Y0 = XIAO_Y0 - CLEARANCE
PARTITION_Y1 = BOARD_BAY_Y0
PARTITION_Y0 = PARTITION_Y1 - PARTITION_THICKNESS
XIAO_PCB = 1.6
XIAO_SHELF_Z = 19.0
XIAO_SHELF_DEPTH = 2.0
XIAO_WALL_GAP = 2.5
XIAO_X0 = INNER_X1 - XIAO_WALL_GAP - XIAO_SIZE[0]
XIAO_BOX = Box(
    XIAO_X0, XIAO_X0 + XIAO_SIZE[0],
    XIAO_Y0, XIAO_Y0 + XIAO_SIZE[1],
    XIAO_SHELF_Z, XIAO_SHELF_Z + XIAO_SIZE[2],
)
USB_CENTER_X = (XIAO_BOX.x0 + XIAO_BOX.x1) / 2
USB_CENTER_Z = XIAO_SHELF_Z + XIAO_PCB + USB_SHELL[2] / 2
# 0.5 mm of play per side around the overmold, and room for the rounded corners of the opening.
USB_OPENING = (USB_OVERMOLD[0] + 1.0, USB_OVERMOLD[1] + 1.0)
USB_RECEPTACLE_FACE_Y = XIAO_BOX.y1 + USB_SHELL[1]
# The path of a plug with its overmold, from the receptacle face out into the room.
USB_INSERTION_PATH = Box(
    USB_CENTER_X - USB_OVERMOLD[0] / 2, USB_CENTER_X + USB_OVERMOLD[0] / 2,
    USB_RECEPTACLE_FACE_Y, OUTER_Y + 30.0,
    USB_CENTER_Z - USB_OVERMOLD[1] / 2, USB_CENTER_Z + USB_OVERMOLD[1] / 2,
)
# The rear wall is cut away behind the board end so the board does not stop short of the plug.
BOARD_END_POCKET = Box(
    XIAO_BOX.x0 - CLEARANCE, XIAO_BOX.x1 + CLEARANCE,
    INNER_Y1 - CUT_OVERSHOOT, XIAO_BOX.y1 + USB_REAR_PLAY,
    XIAO_SHELF_Z - 0.3, XIAO_BOX.z1 + 0.3,
)
BOOT_ZONE = Box(
    XIAO_BOX.x0 + 0.8, XIAO_BOX.x0 + 3.8,
    XIAO_BOX.y1 - 3.7, XIAO_BOX.y1 - 0.7,
    XIAO_BOX.z0 + XIAO_PCB, XIAO_BOX.z0 + 3.0,
)
RESET_ZONE = Box(XIAO_BOX.x1 - 3.8, XIAO_BOX.x1 - 0.8, BOOT_ZONE.y0, BOOT_ZONE.y1, BOOT_ZONE.z0, BOOT_ZONE.z1)
# The LED position is not published: it can be anywhere in these bands beside the USB connector.
LED_BAND_DEPTH = 9.0
LED_POSSIBLE_ZONES = (
    Box(
        XIAO_BOX.x0 + 0.8, USB_CENTER_X - USB_SHELL[0] / 2,
        XIAO_BOX.y1 - LED_BAND_DEPTH, XIAO_BOX.y1 - 0.7,
        XIAO_BOX.z0 + XIAO_PCB, XIAO_BOX.z0 + XIAO_PCB + 0.8,
    ),
    Box(
        USB_CENTER_X + USB_SHELL[0] / 2, XIAO_BOX.x1 - 0.8,
        XIAO_BOX.y1 - LED_BAND_DEPTH, XIAO_BOX.y1 - 0.7,
        XIAO_BOX.z0 + XIAO_PCB, XIAO_BOX.z0 + XIAO_PCB + 0.8,
    ),
)
# Drawing aid for the preview. Only the board outline is published; the rest is approximate.
XIAO_DETAILS: dict[str, Box] = {
    "pcb": Box(XIAO_BOX.x0, XIAO_BOX.x1, XIAO_BOX.y0, XIAO_BOX.y1, XIAO_BOX.z0, XIAO_BOX.z0 + XIAO_PCB),
    "shield": Box(
        XIAO_BOX.x0 + 2.0, XIAO_BOX.x1 - 2.0,
        XIAO_BOX.y0 + 3.0, XIAO_BOX.y1 - 10.0,
        XIAO_BOX.z0 + XIAO_PCB, XIAO_BOX.z0 + XIAO_PCB + 2.0,
    ),
    "usb": Box(
        USB_CENTER_X - USB_SHELL[0] / 2, USB_CENTER_X + USB_SHELL[0] / 2,
        XIAO_BOX.y1 - 7.3, XIAO_BOX.y1 + USB_SHELL[1],
        USB_CENTER_Z - USB_SHELL[2] / 2, USB_CENTER_Z + USB_SHELL[2] / 2,
    ),
    "led": Box(
        XIAO_BOX.x1 - 3.6, XIAO_BOX.x1 - 1.6,
        XIAO_BOX.y1 - 7.0, XIAO_BOX.y1 - 5.0,
        XIAO_BOX.z0 + XIAO_PCB, XIAO_BOX.z0 + XIAO_PCB + 0.8,
    ),
    "boot": BOOT_ZONE,
    "reset": RESET_ZONE,
}
BOARD_INLET_SLOT_COUNT = 6
BOARD_INLET_Z = (5.0, 15.0)

# PMS5003 adapter. Compact: under the board, its plug towards the back wall. Deep: behind the sensor, against the
# rear wall, its plug towards the sensor and in line with the plug of the sensor, so that the flat cable between
# them stays in one plane.
ADAPTER_PLUG = (10.0, ADAPTER_PLUG_DEPTH, 5.0)
if VARIANT == "compact":
    ADAPTER_SIZE = (20.0, 16.0, 6.0)
    ADAPTER_X0 = USB_CENTER_X - ADAPTER_SIZE[0] / 2
    ADAPTER_Y0 = INNER_Y1 - CLEARANCE - ADAPTER_PLUG[1] - ADAPTER_SIZE[1]
else:
    ADAPTER_SIZE = ADAPTER_DEEP_SIZE
    ADAPTER_X0 = (RIBBON_BAND_X[0] + RIBBON_BAND_X[1]) / 2 - ADAPTER_SIZE[0] / 2
    ADAPTER_Y0 = INNER_Y1 - CLEARANCE - ADAPTER_SIZE[1]
ADAPTER_BOX = Box(
    ADAPTER_X0, ADAPTER_X0 + ADAPTER_SIZE[0],
    ADAPTER_Y0, ADAPTER_Y0 + ADAPTER_SIZE[1],
    FLOOR, FLOOR + ADAPTER_SIZE[2],
)
ADAPTER_FENCE_Z = FLOOR + 1.5

# Wires. A 4-way wire-to-wire connector is about 10 x 4.5 mm and 12 mm long when mated.
WIRE_RADIUS = 0.6
WIRE_CONNECTOR_SIZE = (10.0, 4.5)
WIRE_CONNECTOR_MATED = 12.0
SPLICE_SLEEVE_WIDTH = 2.5
# Above the adapter so wires run straight on, and below the board, whose heat rises away from it.
WIRE_PASSAGE = Box(
    PARTITION_X + 0.8, PARTITION_X + 12.8,
    PARTITION_Y0, PARTITION_Y1,
    ADAPTER_BOX.z1 + 1.0, ADAPTER_BOX.z1 + 7.5,
)

# SCD41: stands on the floor, package towards the right wall.
# Module size and thickness are from the shop listing; the package is from the Sensirion datasheet.
SCD41_SIZE = (13.4, 21.6)
SCD41_PACKAGE = (10.1, 10.1, 6.5)
SCD41_MODULE_THICKNESS = 8.2
# ASSUMPTION: the board is as thick as the XIAO board. The listing's thickness then gives 6.6 mm on the front.
SCD41_PCB_THICKNESS = XIAO_PCB
SCD41_FRONT_DEPTH = max(SCD41_PACKAGE[2], SCD41_MODULE_THICKNESS - SCD41_PCB_THICKNESS)
# The pads and the soldered wires on the back of the module. An estimate.
SCD41_REAR_DEPTH = 4.2
SCD41_SLOT_COUNT = 4
SCD41_SLOT_Z = (6.0, 22.5)
SCD41_PCB_X1 = INNER_X1 - CLEARANCE - SCD41_FRONT_DEPTH
SCD41_PCB_Y1 = PARTITION_Y0 - CLEARANCE
SCD41_PCB = Box(
    SCD41_PCB_X1 - SCD41_PCB_THICKNESS, SCD41_PCB_X1,
    SCD41_PCB_Y1 - SCD41_SIZE[0], SCD41_PCB_Y1,
    FLOOR, FLOOR + SCD41_SIZE[1],
)
SCD41_CENTER_Y = (SCD41_PCB.y0 + SCD41_PCB.y1) / 2
SCD41_CENTER_Z = (SCD41_PCB.z0 + SCD41_PCB.z1) / 2
# ASSUMPTION: the package sits in the middle of the module. The listing does not say.
SCD41_PACKAGE_BOX = Box(
    SCD41_PCB_X1, SCD41_PCB_X1 + SCD41_PACKAGE[2],
    SCD41_CENTER_Y - SCD41_PACKAGE[0] / 2, SCD41_CENTER_Y + SCD41_PACKAGE[0] / 2,
    SCD41_CENTER_Z - SCD41_PACKAGE[1] / 2, SCD41_CENTER_Z + SCD41_PACKAGE[1] / 2,
)
# The sensing face of the package and the air between it and the wall.
SCD41_SENSOR = Box(
    SCD41_PACKAGE_BOX.x1, INNER_X1 - CLEARANCE,
    SCD41_PACKAGE_BOX.y0, SCD41_PACKAGE_BOX.y1,
    SCD41_PACKAGE_BOX.z0, SCD41_PACKAGE_BOX.z1,
)
SCD41_RAIL_Z1 = SCD41_PCB.z1 + 0.4

# ENS160: stands on the floor, sensor towards the front wall
ENS160_SIZE = (19.0, 24.0)
ENS160_FRONT_DEPTH = 2.0
ENS160_REAR_DEPTH = 2.9
ENS160_SLOT_COUNT = 5
ENS160_SLOT_Z = (6.0, 24.0)
ENS160_WALL = 1.2
ENS160_RIB_Z1 = FLOOR + 2.0
ENS160_PCB_Y0 = INNER_Y0 + CLEARANCE + ENS160_FRONT_DEPTH
ENS160_PCB_X0 = PARTITION_X + ENS160_WALL + CLEARANCE
ENS160_PCB = Box(
    ENS160_PCB_X0, ENS160_PCB_X0 + ENS160_SIZE[0],
    ENS160_PCB_Y0, ENS160_PCB_Y0 + XIAO_PCB,
    FLOOR, FLOOR + ENS160_SIZE[1],
)
ENS160_CENTER_X = (ENS160_PCB.x0 + ENS160_PCB.x1) / 2
ENS160_CENTER_Z = (ENS160_PCB.z0 + ENS160_PCB.z1) / 2
ENS160_SENSOR = Box(
    ENS160_CENTER_X - 4.5, ENS160_CENTER_X + 4.5,
    INNER_Y0 + CLEARANCE, ENS160_PCB_Y0,
    ENS160_CENTER_Z - 4.0, ENS160_CENTER_Z + 4.0,
)
ENS160_RETAINER_Z0 = ENS160_PCB.z1 - 1.5

# A wall between the two sensor chambers, so that the ENS160 does not warm the air at the SCD41. Its
# only opening is for the four ENS160 wires, and foam tape closes that too.
# A little thinner than the other partitions, which leaves room for the ENS160 connector in front of the SCD41 wires.
BAFFLE_THICKNESS = 1.1
ENS_SCD_BAFFLE = Box(
    PARTITION_X, INNER_X1,
    INNER_Y0 + CLEARANCE + ENS160_FRONT_DEPTH + XIAO_PCB + ENS160_REAR_DEPTH + 0.3,
    INNER_Y0 + CLEARANCE + ENS160_FRONT_DEPTH + XIAO_PCB + ENS160_REAR_DEPTH + 0.3 + BAFFLE_THICKNESS,
    FLOOR, BASE_Z - PARTITION_TOP_GAP,
)

# Lid and snaps
SNAP_WINDOW_Z = (17.8, 19.4)
SNAP_WINDOWS = (
    Box(8.0, 18.0, INNER_Y1, OUTER_Y, *SNAP_WINDOW_Z),
    Box(30.0, 40.0, INNER_Y1, OUTER_Y, *SNAP_WINDOW_Z),
)
HOOK_SPANS = ((10.0, 20.0), (34.0, 44.0))
LID_TONGUE_Z0 = 25.8
HOOK_Z = (26.0, 26.8)
# The lid closes by turning about its front hooks, rear edge coming down.
HOOK_PIVOT = ((INNER_Y0 - 0.4 + INNER_Y0 + LID_FRONT_GAP) / 2, sum(HOOK_Z) / 2)
# Tapered underside of the front edge, so it does not dig into the wall while the lid turns.
LID_FRONT_RELIEF = (2.6, 0.65)
SNAP_THICKNESS = 1.0
SNAP_BUMP = 0.75
SNAP_LEAD_IN = 0.85
SNAP_OUTER_Y = INNER_Y1 - LID_FIT
SNAP_BOTTOM_Z = SNAP_WINDOW_Z[0] - 0.8
SNAP_TIP = (SNAP_OUTER_Y - SNAP_LEAD_IN, SNAP_BOTTOM_Z)
SNAP_BUMP_TIP = (SNAP_OUTER_Y + SNAP_BUMP, SNAP_WINDOW_Z[0] + 1.0)
LEFT_TONGUE_Y = (15.0, 35.0)
RIGHT_TONGUE_Y = (30.0, 45.0)
LID_BAR = 3.0
LID_PANE_DEPTH = 9.7
LID_EXIT_SLOTS_Y = (XIAO_BOX.y0 + 7.3, XIAO_BOX.y0 + 9.8)

PMS_PLUG = Box(
    PMS_X0 + 27.5, PMS_X0 + 44.5,
    PMS_BOX.y1, PMS_BOX.y1 + PMS_PLUG_DEPTH,
    PMS_BOX.z0 + 6.5, PMS_BOX.z0 + 13.5,
)
if VARIANT == "compact":
    ADAPTER_PLUG_BOX = Box(
        USB_CENTER_X - ADAPTER_PLUG[0] / 2, USB_CENTER_X + ADAPTER_PLUG[0] / 2,
        ADAPTER_BOX.y1, ADAPTER_BOX.y1 + ADAPTER_PLUG[1],
        FLOOR + 1.0, FLOOR + 1.0 + ADAPTER_PLUG[2],
    )
    PMS_CABLE_ROUTE = Box(PMS_PLUG.x1, ADAPTER_PLUG_BOX.x0, PMS_BOX.y1 + 1.5, INNER_Y1 - 1.0, FLOOR + 1.0, PMS_PLUG.z1 - 0.5)
else:
    ADAPTER_PLUG_BOX = Box(
        RIBBON_BAND_X[0], RIBBON_BAND_X[1],
        ADAPTER_BOX.y0 - ADAPTER_PLUG[1], ADAPTER_BOX.y0,
        FLOOR + 1.0, FLOOR + 1.0 + ADAPTER_PLUG[2],
    )
    # The room of the ribbon: from the plug of the sensor to the plug of the adapter, floor to lid.
    PMS_CABLE_ROUTE = Box(
        RIBBON_BAND_X[0], RIBBON_BAND_X[1], PMS_PLUG.y1, ADAPTER_PLUG_BOX.y0,
        FLOOR, BASE_Z - PARTITION_TOP_GAP,
    )
PMS_STOP_DEPTH = 1.2
# Behind the PMS5003, under the rear snaps, kept free for the cable and its plug. In the compact enclosure
# this is all the room there is; it holds no proven route for a flat cable.
PMS_CABLE_SLACK = Box(
    INNER_X0 + 1.0, PMS_WALL_X0 + 2.0 if VARIANT == "compact" else PMS_BOX.x1,
    PMS_BOX.y1 + CLEARANCE + PMS_STOP_DEPTH, min(INNER_Y1, 50.0 - WALL) - 0.5,
    FLOOR, SNAP_WINDOW_Z[0] - 1.3,
)
SENSOR_WIRE_ROOM = Box(
    PARTITION_X, SCD41_PCB.x0 - SCD41_REAR_DEPTH,
    ENS_SCD_BAFFLE.y1, PARTITION_Y0,
    FLOOR, BASE_Z - PARTITION_TOP_GAP,
)
BOARD_WIRE_ROOM = Box(
    USB_CENTER_X - 10.0, USB_CENTER_X + 10.0,
    BOARD_BAY_Y0, INNER_Y1,
    FLOOR + 6.0, XIAO_SHELF_Z - XIAO_SHELF_DEPTH,
)

def ribbon_solid(extra: float = 0.0) -> cq.Workplane:
    """The flat cable of the deep variant as a solid, grown by `extra` on every side."""
    if RIBBON_ROUTE is None:
        raise ValueError("the compact enclosure has no flat cable route; use ENCLOSURE_VARIANT=deep")
    section = cq.Workplane("YZ").workplane(offset=RIBBON_BAND_X[0] - extra)
    for step in RIBBON_ROUTE.contour(extra):
        if step[0] == "move":
            section = section.moveTo(*step[1])
        elif step[0] == "line":
            section = section.lineTo(*step[1])
        else:
            section = section.threePointArc(step[1], step[2])
    return section.close().extrude(RIBBON_WIDTH + 2 * extra)


def tape_compression(gap: float) -> float:
    """Share of the foam tape thickness that is squeezed when it sits in a gap of this size."""
    return (GASKET_TAPE - gap) / GASKET_TAPE


# The antenna sits at the end of the XIAO away from the USB connector. Its exact place is not in the data
# used here, so the whole middle of that end is kept free of metal: no module, adapter or wire. The wires
# to the pads D6 and D7 run along the sides of the board and stay outside this volume.
ANTENNA_KEEPOUT = Box(
    XIAO_BOX.x0 + 2.5, XIAO_BOX.x1 - 2.5,
    XIAO_BOX.y0 - 1.5, XIAO_BOX.y0 + 8.0,
    XIAO_BOX.z0 - 3.0, XIAO_BOX.z1 + 3.0,
)

COMPONENT_BOXES: dict[str, Box] = {
    "pms5003": PMS_BOX,
    "pms5003_plug": PMS_PLUG,
    "xiao": XIAO_BOX,
    "xiao_usb": Box(
        USB_CENTER_X - USB_SHELL[0] / 2, USB_CENTER_X + USB_SHELL[0] / 2,
        XIAO_BOX.y1, XIAO_BOX.y1 + USB_SHELL[1],
        USB_CENTER_Z - USB_SHELL[2] / 2, USB_CENTER_Z + USB_SHELL[2] / 2,
    ),
    "adapter": ADAPTER_BOX,
    "adapter_plug": ADAPTER_PLUG_BOX,
    "scd41_pcb": SCD41_PCB,
    "scd41_front": Box(
        SCD41_PCB.x1, INNER_X1 - CLEARANCE,
        SCD41_PCB.y0 + 1.5, SCD41_PCB.y1 - 1.5,
        FLOOR + 0.5, SCD41_PCB.z1 - 0.5,
    ),
    "scd41_rear": Box(
        SCD41_PCB.x0 - SCD41_REAR_DEPTH, SCD41_PCB.x0,
        SCD41_PCB.y0 + 1.5, SCD41_PCB.y1 - 1.5,
        FLOOR, SCD41_PCB.z1,
    ),
    "ens160_pcb": ENS160_PCB,
    "ens160_front": Box(
        ENS160_PCB.x0 + 1.5, ENS160_PCB.x1 - 1.5,
        INNER_Y0 + CLEARANCE, ENS160_PCB.y0,
        ENS160_RIB_Z1, ENS160_RETAINER_Z0 - 0.1,
    ),
    "ens160_rear": Box(
        ENS160_PCB.x0 + 1.5, ENS160_PCB.x1 - 1.5,
        ENS160_PCB.y1, ENS160_PCB.y1 + ENS160_REAR_DEPTH,
        ENS160_RIB_Z1, ENS160_RETAINER_Z0 - 0.5,
    ),
}


def component_envelopes() -> dict[str, cq.Workplane]:
    return {name: box.solid() for name, box in COMPONENT_BOXES.items()}


Point = tuple[float, float, float]


@dataclass(frozen=True)
class Wire:
    name: str
    color: str
    net: str
    points: tuple[Point, ...]
    radius: float = WIRE_RADIUS


def wire_segments(wire: Wire) -> list[Box]:
    """Square boxes around an axis-aligned path. Only inner corners extend, so end points stay on their part."""
    boxes: list[Box] = []
    last = len(wire.points) - 2
    r = wire.radius
    for index, (start, end) in enumerate(zip(wire.points, wire.points[1:])):
        if sum(a != b for a, b in zip(start, end)) != 1:
            raise ValueError(f"{wire.name}: segment {index} is not along one axis")
        spans = []
        for a, b in zip(start, end):
            low, high = min(a, b), max(a, b)
            if a == b:
                spans += [low - r, high + r]
                continue
            starts_at_corner, ends_at_corner = index > 0, index < last
            low_is_corner = starts_at_corner if a < b else ends_at_corner
            high_is_corner = ends_at_corner if a < b else starts_at_corner
            spans += [low - (r if low_is_corner else 0), high + (r if high_is_corner else 0)]
        boxes.append(Box(*spans))
    return boxes


def _xiao_pad(side_x: float, index_from_usb: int) -> tuple[float, float]:
    """A pad on the board edge: seven per side, 2.54 mm apart, centered along the board."""
    return side_x, XIAO_BOX.y1 - 2.88 - 2.54 * index_from_usb


_LEFT_PADS_X = XIAO_BOX.x0 - WIRE_RADIUS
_RIGHT_PADS_X = XIAO_BOX.x1 + WIRE_RADIUS
_PAD_Z = XIAO_BOX.z0 + XIAO_PCB / 2
# Standard XIAO order from the USB end: left D0..D6, right 5V, GND, 3V3, D10, D9, D8, D7.
XIAO_PADS = {
    "D4": _xiao_pad(_LEFT_PADS_X, 4),
    "D5": _xiao_pad(_LEFT_PADS_X, 5),
    "D6": _xiao_pad(_LEFT_PADS_X, 6),
    "D7": _xiao_pad(_RIGHT_PADS_X, 6),
    "5V": _xiao_pad(_RIGHT_PADS_X, 0),
    "GND": _xiao_pad(_RIGHT_PADS_X, 1),
    "3V3": _xiao_pad(_RIGHT_PADS_X, 2),
}
# Heights of the four sensor wires inside the passage, one per net, shared by both sensors.
_PASSAGE_Z = tuple(WIRE_PASSAGE.z0 + 0.7 + 1.3 * i for i in range(4))
_UNDER_BOARD_Z = XIAO_SHELF_Z - XIAO_SHELF_DEPTH - 2.0
# One column per net, shared by both sensors. The SCD41 wires come down into their column from above,
# behind the ENS160 connector, so no wire of the other sensor runs through a connector.
# SCL ends at the first pad it meets, so it takes the outer column; the others have to pass the pads
# D5 and D4, and keep clear of the heat shrink on them.
_NET_COLUMN_X = {"SCL": 55.9, "SDA": 59.0, "GND": 60.3, "3V3": 61.5}
_NET_COLUMN_X_VALUES = tuple(_NET_COLUMN_X.values())
BAFFLE_WIRE_SLOT = Box(
    min(_NET_COLUMN_X_VALUES) - WIRE_RADIUS - 0.4, max(_NET_COLUMN_X_VALUES) + WIRE_RADIUS + 0.4,
    ENS_SCD_BAFFLE.y0, ENS_SCD_BAFFLE.y1,
    _PASSAGE_Z[0] - WIRE_RADIUS - 0.4, _PASSAGE_Z[-1] + WIRE_RADIUS + 0.4,
)
# The SCD41 wires leave its back at these heights, one wire above the other. The wire that ends on the highest
# level leaves highest, so that every wire comes down far enough for two bends.
_SCD41_TOP_Z = tuple(SCD41_PCB.z1 - 0.6 - 1.3 * i for i in range(4))
# Where each SCD41 wire comes down, and where it leaves the module, both as a distance before the partition. A wire
# runs sideways from the one to the other for at least two bend radii. The runs from the drop to the pads D4 and D5
# are too short for a sideways step, so SDA and SCL come down straight above their pads, one behind the other. The
# bend at the foot of a drop already leans towards the partition above the passage, so SCL, whose level is the
# highest, comes down at least 1.1 mm before it.
_SCD41_DROP_BEFORE = {"3V3": 1.2, "GND": 1.2, "SDA": 2.3, "SCL": 1.1}
_SCD41_START_BEFORE = {"3V3": 11.4, "GND": 9.0, "SDA": 10.2, "SCL": 8.4}


def _run_to_pad(x: float, z: float, pin: str) -> tuple[Point, ...]:
    pad_x, pad_y = XIAO_PADS[pin]
    points = ((x, pad_y, z), (pad_x, pad_y, z), (pad_x, pad_y, _PAD_Z))
    # A column right above the pad needs no leg along X.
    return points if x != pad_x else points[1:]


_NET_COLORS = {
    "3V3": "#d93025",
    "5V": "#f57c00",
    "GND": "#202124",
    "SDA": "#f0b400",
    "SCL": "#188038",
    "PMS_TX": "#1a73e8",
    "PMS_RX": "#8e24aa",
    "PMS_CABLE": "#6b7a75",
}


def _scd41_wire(name: str, net: str, level: int, pin: str) -> Wire:
    start_x = SCD41_PCB.x0 - SCD41_REAR_DEPTH
    y = PARTITION_Y0 - _SCD41_START_BEFORE[net]
    drop_y = PARTITION_Y0 - _SCD41_DROP_BEFORE[net]
    top = _SCD41_TOP_Z[len(_SCD41_TOP_Z) - 1 - level]
    x = XIAO_PADS[pin][0] if net in ("SDA", "SCL") else _NET_COLUMN_X[net]
    z = _PASSAGE_Z[level]
    return Wire(
        name, _NET_COLORS[net], net,
        ((start_x, y, top), (x, y, top), (x, drop_y, top), (x, drop_y, z), *_run_to_pad(x, z, pin)),
    )


def _ens160_wire(name: str, net: str, level: int, pin: str) -> Wire:
    x, z = _NET_COLUMN_X[net], _PASSAGE_Z[level]
    start = (x, ENS160_PCB.y1 + ENS160_REAR_DEPTH, z)
    return Wire(name, _NET_COLORS[net], net, (start, *_run_to_pad(x, z, pin)))


def _pms_wire(name: str, net: str, x: float, pin: str) -> Wire:
    """Rises from the adapter straight below the pad's row, so it needs no jog before it turns to the pad."""
    pad_x, pad_y = XIAO_PADS[pin]
    points = ((x, pad_y, ADAPTER_BOX.z1), (x, pad_y, _UNDER_BOARD_Z), (pad_x, pad_y, _UNDER_BOARD_Z), (pad_x, pad_y, _PAD_Z))
    return Wire(name, _NET_COLORS[net], net, points)


def _pms_wire_to_pad_from(name: str, net: str, x: float, y: float, pin: str, pad_run_y: float | None = None) -> Wire:
    """Deep variant: rises from the adapter at (x, y) and runs under the board to the pad at the height of the others.

    With `pad_run_y` the wire first runs along X at that y and then along Y to the pad, to pass the other wire that
    ends at the same y.
    """
    pad_x, pad_y = XIAO_PADS[pin]
    run_y = y if pad_run_y is None else pad_run_y
    points = [(x, y, ADAPTER_BOX.z1), (x, y, _UNDER_BOARD_Z)]
    if run_y != y:
        points.append((x, run_y, _UNDER_BOARD_Z))
    points.append((pad_x, run_y, _UNDER_BOARD_Z))
    if pad_y != run_y:
        points.append((pad_x, pad_y, _UNDER_BOARD_Z))
    points.append((pad_x, pad_y, _PAD_Z))
    return Wire(name, _NET_COLORS[net], net, tuple(points))


_SENSOR_WIRES: tuple[Wire, ...] = (
    _scd41_wire("scd41_vcc", "3V3", 0, "3V3"),
    _scd41_wire("scd41_gnd", "GND", 1, "GND"),
    _scd41_wire("scd41_sda", "SDA", 2, "D4"),
    _scd41_wire("scd41_scl", "SCL", 3, "D5"),
    _ens160_wire("ens160_vin", "3V3", 0, "3V3"),
    _ens160_wire("ens160_gnd", "GND", 1, "GND"),
    _ens160_wire("ens160_sda", "SDA", 2, "D4"),
    _ens160_wire("ens160_scl", "SCL", 3, "D5"),
)

if VARIANT == "compact":
    # The cable between the sensor and the adapter is a placeholder: a round wire of 3 mm. No route of a flat cable
    # is proven in this layout; see dimensions.md.
    _PMS_WIRES: tuple[Wire, ...] = (
        _pms_wire("pms_5v", "5V", 71.0, "5V"),
        _pms_wire("pms_gnd", "GND", 70.5, "GND"),
        _pms_wire("pms_tx", "PMS_TX", 74.0, "D7"),
        _pms_wire("pms_rx", "PMS_RX", 63.0, "D6"),
        Wire(
            "pms_cable",
            _NET_COLORS["PMS_CABLE"],
            "PMS_CABLE",
            (
                (PMS_PLUG.x1, 45.5, PMS_PLUG.z0 + 3.5),
                (ADAPTER_PLUG_BOX.x0 - 2.6, 45.5, PMS_PLUG.z0 + 3.5),
                (ADAPTER_PLUG_BOX.x0 - 2.6, 45.5, FLOOR + 3.5),
                (ADAPTER_PLUG_BOX.x0, 45.5, FLOOR + 3.5),
            ),
            radius=1.5,
        ),
    )
else:
    # The adapter is behind the sensor, and the flat cable is RIBBON_ROUTE, not a wire. TX has to pass the pad of RX at
    # the same height on the board, so it runs along X 1.3 mm closer to the adapter and turns to the pad at the end.
    _RX_Y = XIAO_PADS["D6"][1]
    _PMS_WIRES = (
        _pms_wire_to_pad_from("pms_5v", "5V", 44.0, XIAO_PADS["5V"][1], "5V"),
        _pms_wire_to_pad_from("pms_gnd", "GND", 45.5, XIAO_PADS["GND"][1], "GND"),
        _pms_wire_to_pad_from("pms_tx", "PMS_TX", 40.0, _RX_Y - 1.3, "D7"),
        _pms_wire_to_pad_from("pms_rx", "PMS_RX", 33.0, _RX_Y, "D6"),
    )

# The harness. Exact wire order on each module is set by the real part; the room for it is what is checked here.
WIRES: tuple[Wire, ...] = (*_SENSOR_WIRES, *_PMS_WIRES)

_CONNECTOR_WIDTH, _CONNECTOR_THICKNESS = WIRE_CONNECTOR_SIZE
# Mated connectors in the sensor room, so a sensor unplugs with the lid off.
WIRE_CONNECTORS: dict[str, Box] = {
    # Standing, above the ENS160 connector, with the SCD41 wires passing through it.
    "scd41": Box(
        SENSOR_WIRE_ROOM.x1 - CONNECTOR_CLEARANCE - _CONNECTOR_THICKNESS, SENSOR_WIRE_ROOM.x1 - CONNECTOR_CLEARANCE,
        SCD41_CENTER_Y - _CONNECTOR_WIDTH / 2, SCD41_CENTER_Y + _CONNECTOR_WIDTH / 2,
        15.0, 15.0 + WIRE_CONNECTOR_MATED,
    ),
    # Lying down on the level of the wire passage, with the ENS160 wires running through it from end to end. It starts
    # right behind the baffle, resting against the foam on the wire slot, and ends before the SCD41 wires come down.
    "ens160": Box(
        SENSOR_WIRE_ROOM.x0 + CONNECTOR_CLEARANCE, SENSOR_WIRE_ROOM.x0 + CONNECTOR_CLEARANCE + _CONNECTOR_WIDTH,
        SENSOR_WIRE_ROOM.y0 + CONNECTOR_CLEARANCE, SENSOR_WIRE_ROOM.y0 + CONNECTOR_CLEARANCE + WIRE_CONNECTOR_MATED,
        WIRE_PASSAGE.z0 + 0.4, WIRE_PASSAGE.z0 + 0.4 + _CONNECTOR_THICKNESS,
    ),
}
# The board side of a connector is pushed through the passage, connector first, from the board bay.
_PASSAGE_CENTER_X = (WIRE_PASSAGE.x0 + WIRE_PASSAGE.x1) / 2
_PASSAGE_CENTER_Z = (WIRE_PASSAGE.z0 + WIRE_PASSAGE.z1) / 2
CONNECTOR_PASSAGE_PATH = Box(
    _PASSAGE_CENTER_X - _CONNECTOR_WIDTH / 2, _PASSAGE_CENTER_X + _CONNECTOR_WIDTH / 2,
    PARTITION_Y0 - 1.0, PARTITION_Y1 + 14.0,
    _PASSAGE_CENTER_Z - _CONNECTOR_THICKNESS / 2, _PASSAGE_CENTER_Z + _CONNECTOR_THICKNESS / 2,
)


def _splice_sleeve(pin: str) -> Box:
    """Heat shrink over a joint under the board, on the wire that rises to the shared pad."""
    pad_x, pad_y = XIAO_PADS[pin]
    half = SPLICE_SLEEVE_WIDTH / 2
    return Box(pad_x - half, pad_x + half, pad_y - half, pad_y + half, XIAO_SHELF_Z - 6.0, XIAO_SHELF_Z - 0.5)


# Foam tape and heat shrink, shown compressed and in place.
ASSEMBLY_AIDS: dict[str, Box] = {
    **{
        f"tape_frame_{name}": Box(x0, x1, PMS_FACE_Y - GASKET_GAP, PMS_FACE_Y, z0, z1)
        for name, (x0, x1, z0, z1) in PMS_FRAME_RIBS.items()
    },
    **{
        f"tape_lid_{side}": Box(x0, x1, *PMS_LID_PAD_Y, PMS_BOX.z1, PMS_BOX.z1 + FOAM_GAP)
        for side, (x0, x1) in zip(("left", "right"), PMS_LID_PADS)
    },
    # Foam strips under the sensor, so that it rests on foam and not on plastic.
    **{
        f"tape_floor_{side}": Box(x0, x1, PMS_BOX.y0 + 1.5, PMS_BOX.y1 - 1.5, FLOOR, PMS_BOX.z0)
        for side, (x0, x1) in zip(("left", "right"), PMS_FLOOR_FOAM_SPANS)
    },
    "foam_passage": Box(
        WIRE_PASSAGE.x0, WIRE_PASSAGE.x1,
        PARTITION_Y0 - 0.8, PARTITION_Y0,
        WIRE_PASSAGE.z0, WIRE_PASSAGE.z1,
    ),
    # Closes the opening in the baffle after the ENS160 wires are through.
    "foam_baffle": Box(
        BAFFLE_WIRE_SLOT.x0 - 0.3, BAFFLE_WIRE_SLOT.x1 + 0.3,
        ENS_SCD_BAFFLE.y1, ENS_SCD_BAFFLE.y1 + 0.8,
        BAFFLE_WIRE_SLOT.z0 - 0.3, BAFFLE_WIRE_SLOT.z1 + 0.3,
    ),
    "sleeve_3v3": _splice_sleeve("3V3"),
    "sleeve_gnd": _splice_sleeve("GND"),
    "sleeve_sda": _splice_sleeve("D4"),
    "sleeve_scl": _splice_sleeve("D5"),
}


def _spread(center: float, count: int) -> list[float]:
    """Positions of `count` slots centered on `center`."""
    return [center + SLOT_PITCH * (i - (count - 1) / 2) for i in range(count)]


def _slot(box: Box, axis: str) -> cq.Workplane:
    """Rounded opening; `axis` is the direction it passes through the wall."""
    selector = {"x": "|X", "y": "|Y", "z": "|Z"}[axis]
    return box.solid().edges(selector).fillet(SLOT_WIDTH / 2 - 0.01)


def _wedge(x0: float, x1: float, profile: list[tuple[float, float]]) -> cq.Workplane:
    """Prism along X from a (y, z) profile."""
    return cq.Workplane("YZ").workplane(offset=x0).polyline(profile).close().extrude(x1 - x0)


def _shell() -> cq.Workplane:
    outer = (
        cq.Workplane("XY")
        .box(OUTER_X, OUTER_Y, BASE_Z, centered=False)
        .edges("|Z")
        .fillet(CORNER_RADIUS)
        .faces("<Z")
        .edges()
        .chamfer(0.6)
    )
    return outer.cut(Box(INNER_X0, INNER_X1, INNER_Y0, INNER_Y1, FLOOR, BASE_Z + 1).solid())


def _pms_frame_and_seats() -> list[Box]:
    pms = PMS_BOX
    y0, y1 = INNER_Y0, INNER_Y0 + PMS_FRAME_DEPTH
    stop_y0 = pms.y1 + CLEARANCE
    stop_y1 = stop_y0 + PMS_STOP_DEPTH
    stop_z1 = FLOOR + 12.0
    return [
        # Frame that seals the air face to the front wall, with a rib between the ports
        *[Box(x0, x1, y0, y1, z0, z1) for x0, x1, z0, z1 in PMS_FRAME_RIBS.values()],
        # No floor ribs: the sensor rests on foam tape, so the fan does not shake a rigid plastic path.
        # Rear stops, clear of the connector
        Box(pms.x0 + 2.5, pms.x0 + 12.5, stop_y0, stop_y1, FLOOR, stop_z1),
        Box(pms.x0 + 17.5, pms.x0 + 25.5, stop_y0, stop_y1, FLOOR, stop_z1),
    ]


def _chamber_walls() -> list[Box]:
    top = BASE_Z - PARTITION_TOP_GAP
    return [
        Box(PMS_WALL_X0, PARTITION_X, INNER_Y0, PARTITION_Y1, FLOOR, top),
        Box(PARTITION_X, INNER_X1, PARTITION_Y0, PARTITION_Y1, FLOOR, top),
        ENS_SCD_BAFFLE,
    ]


def _scd41_rails() -> list[Box]:
    """Open at the top so the module slides in."""
    pcb = SCD41_PCB
    lip_x0, lip_x1 = pcb.x0 - CLEARANCE - RAIL, pcb.x0 - CLEARANCE
    rib_x0 = pcb.x1 + CLEARANCE
    edge_y0 = pcb.y0 - CLEARANCE
    top = SCD41_RAIL_Z1
    return [
        Box(lip_x0, INNER_X1, edge_y0 - RAIL, edge_y0, FLOOR, top),
        Box(rib_x0, INNER_X1, edge_y0, pcb.y0 + RAIL, FLOOR, top),
        Box(lip_x0, lip_x1, edge_y0, pcb.y0 + RAIL, FLOOR, top),
        Box(rib_x0, INNER_X1, pcb.y1 - RAIL, PARTITION_Y0, FLOOR, top),
        Box(lip_x0, lip_x1, pcb.y1 - RAIL, PARTITION_Y0, FLOOR, top),
    ]


def _ens160_seat() -> list[Box]:
    """The module is held only at its short edges: the long ones stay free for the soldered contact row."""
    pcb = ENS160_PCB
    rib_y1 = pcb.y0 - CLEARANCE
    lip_y0 = pcb.y1 + CLEARANCE
    lip_y1 = lip_y0 + RAIL
    return [
        Box(PARTITION_X, pcb.x0 - CLEARANCE, INNER_Y0, lip_y1, FLOOR, pcb.z1),
        Box(pcb.x1 + CLEARANCE, pcb.x1 + CLEARANCE + ENS160_WALL, INNER_Y0, lip_y1, FLOOR, pcb.z1),
        Box(pcb.x0 + 1.1, pcb.x1 - 1.1, INNER_Y0, rib_y1, FLOOR, ENS160_RIB_Z1),
        Box(pcb.x0 + 1.1, pcb.x1 - 1.1, lip_y0, lip_y1, FLOOR, ENS160_RIB_Z1),
    ]


def _adapter_fences() -> list[Box]:
    box = ADAPTER_BOX
    if VARIANT == "deep":
        # Low fences on both sides. The end with the plug is open for the cable.
        return [
            Box(box.x0 - CLEARANCE - RAIL, box.x0 - CLEARANCE, box.y0 + CLEARANCE, box.y1 - CLEARANCE, FLOOR, ADAPTER_FENCE_Z),
            Box(box.x1 + CLEARANCE, box.x1 + CLEARANCE + RAIL, box.y0 + CLEARANCE, box.y1 - CLEARANCE, FLOOR, ADAPTER_FENCE_Z),
        ]
    return [
        Box(box.x0 + 0.4, box.x1 - 0.6, box.y0 - CLEARANCE - RAIL, box.y0 - CLEARANCE, FLOOR, ADAPTER_FENCE_Z),
        Box(box.x0 - CLEARANCE - RAIL, box.x0 - CLEARANCE, box.y0 + CLEARANCE, box.y1 - 1.5, FLOOR, ADAPTER_FENCE_Z),
        Box(box.x1 + CLEARANCE, INNER_X1, box.y0 + CLEARANCE, box.y1 - CLEARANCE, FLOOR, ADAPTER_FENCE_Z),
    ]


def _board_stops() -> list[Box]:
    """Side stops for the board, carried by the partition and the back wall."""
    board = XIAO_BOX
    left = (board.x0 - CLEARANCE - RAIL, board.x0 - CLEARANCE)
    right = (board.x1 + CLEARANCE, board.x1 + CLEARANCE + RAIL)
    z0, z1 = XIAO_SHELF_Z - 1.0, XIAO_SHELF_Z + XIAO_PCB
    return [
        Box(*x_span, *y_span, z0, z1)
        for x_span in (left, right)
        for y_span in ((BOARD_BAY_Y0, board.y0 + 2.0), (board.y1 - 2.2, INNER_Y1))
    ]


def _board_shelves() -> list[cq.Workplane]:
    """45 degree undersides print without support.

    The rear shelf stops at the board edges, so the 5V wire that rises at the right edge of the board near the
    rear wall clears it.
    """
    wide_x0, wide_x1 = XIAO_BOX.x0 - CLEARANCE - RAIL, XIAO_BOX.x1 + CLEARANCE + RAIL
    top, depth = XIAO_SHELF_Z, XIAO_SHELF_DEPTH
    return [
        _wedge(x0, x1, [(wall_y, top - depth), (wall_y + sign * depth, top), (wall_y, top)])
        for wall_y, sign, x0, x1 in (
            (BOARD_BAY_Y0, 1, wide_x0, wide_x1),
            (INNER_Y1, -1, XIAO_BOX.x0, XIAO_BOX.x1),
        )
    ]


def _base_openings() -> list[cq.Workplane]:
    """Cutters overshoot the outer face and go slightly past the inner one to avoid coplanar faces."""
    half = SLOT_WIDTH / 2
    inner_front = INNER_Y0 + CUT_OVERSHOOT
    inner_right = INNER_X1 - CUT_OVERSHOOT
    outside_right = OUTER_X + 1

    def front_slots(positions: list[float], z_span: tuple[float, float]) -> list[cq.Workplane]:
        return [_slot(Box(x - half, x + half, -1, inner_front, *z_span), "y") for x in positions]

    def right_slots(positions: list[float], z_span: tuple[float, float]) -> list[cq.Workplane]:
        return [_slot(Box(inner_right, outside_right, y - half, y + half, *z_span), "x") for y in positions]

    pms_z = (PMS_SLOT_Z0, PMS_SLOT_Z1)
    usb_x, usb_z = USB_OPENING[0] / 2, USB_OPENING[1] / 2
    usb = Box(
        USB_CENTER_X - usb_x, USB_CENTER_X + usb_x,
        INNER_Y1 - CUT_OVERSHOOT, OUTER_Y + 1,
        USB_CENTER_Z - usb_z, USB_CENTER_Z + usb_z,
    )
    return [
        *front_slots([PMS_SMALL_SLOT_X + SLOT_PITCH * i for i in range(PMS_SMALL_SLOT_COUNT)], pms_z),
        *front_slots([PMS_FAN_SLOT_X + SLOT_PITCH * i for i in range(PMS_FAN_SLOT_COUNT)], pms_z),
        *front_slots(_spread(ENS160_CENTER_X, ENS160_SLOT_COUNT), ENS160_SLOT_Z),
        *right_slots(_spread(SCD41_CENTER_Y, SCD41_SLOT_COUNT), SCD41_SLOT_Z),
        *right_slots(_spread((BOARD_BAY_Y0 + INNER_Y1) / 2, BOARD_INLET_SLOT_COUNT), BOARD_INLET_Z),
        usb.solid().edges("|Y").fillet(1.0),
        BOARD_END_POCKET.solid(),
        WIRE_PASSAGE.solid(),
        BAFFLE_WIRE_SLOT.solid(),
        *[Box(w.x0, w.x1, w.y0 - CUT_OVERSHOOT, w.y1 + 1, w.z0, w.z1).solid() for w in SNAP_WINDOWS],
        # Grooves for the rigid front hooks of the lid
        *[
            Box(x0 - 0.5, x1 + 0.5, INNER_Y0 - 0.6, INNER_Y0 + CUT_OVERSHOOT, LID_TONGUE_Z0 + 0.05, HOOK_Z[1] + 0.2).solid()
            for x0, x1 in HOOK_SPANS
        ],
    ]


def build_base() -> cq.Workplane:
    base = _shell()
    boxes = [
        *_pms_frame_and_seats(),
        *_chamber_walls(),
        *_scd41_rails(),
        *_ens160_seat(),
        *_adapter_fences(),
        *_board_stops(),
    ]
    for box in boxes:
        base = base.union(box.solid(), clean=False)
    for shelf in _board_shelves():
        base = base.union(shelf, clean=False)
    for opening in _base_openings():
        base = base.cut(opening, clean=False)
    return base.clean()


def _lid_structure() -> list[Box]:
    pms, board, scd, ens = PMS_BOX, XIAO_BOX, SCD41_PCB, ENS160_PCB
    top = BASE_Z
    pad_z0 = pms.z1 + FOAM_GAP
    finger_z0 = board.z1 + CLEARANCE
    finger_x = (USB_CENTER_X - LID_BAR / 2, USB_CENTER_X + LID_BAR / 2)
    tongue = RAIL
    return [
        # Pads that hold the PMS5003 through foam tape
        *[Box(x0, x1, *PMS_LID_PAD_Y, pad_z0, top) for x0, x1 in PMS_LID_PADS],
        # Fingers that keep the board on its shelves: on the USB shell and on the far end
        Box(*finger_x, board.y1 - 9.2, board.y1 - 0.7, finger_z0, top),
        Box(*finger_x, board.y0 + 1.8, board.y0 + 5.8, finger_z0, top),
        # Retainers above the sensor modules
        Box(scd.x0 - 0.3, scd.x1 + 0.1, scd.y0 + 1.4, scd.y1 - 2.0, scd.z1 + CLEARANCE, top),
        Box(ens.x0 + 1.1, ens.x1 - 1.1, INNER_Y0 + LID_FRONT_GAP, ens.y0 - CLEARANCE, ENS160_RETAINER_Z0, top),
        Box(ens.x0 + 1.1, ens.x1 - 1.1, ens.y1 + CLEARANCE, ens.y1 + CLEARANCE + RAIL, ENS160_RETAINER_Z0, top),
        # Location tongues along the side walls
        Box(INNER_X0 + LID_FIT, INNER_X0 + LID_FIT + tongue, *LEFT_TONGUE_Y, LID_TONGUE_Z0, top),
        Box(INNER_X1 - LID_FIT - tongue, INNER_X1 - LID_FIT, *RIGHT_TONGUE_Y, LID_TONGUE_Z0, top),
    ]


def _lid_catches() -> list[cq.Workplane]:
    top = BASE_Z
    front_y = INNER_Y0 + LID_FRONT_GAP
    catches: list[cq.Workplane] = []
    for x0, x1 in HOOK_SPANS:
        catches.append(Box(x0, x1, front_y, front_y + RAIL, LID_TONGUE_Z0, top).solid())
        catches.append(Box(x0, x1, INNER_Y0 - 0.4, front_y, *HOOK_Z).solid())
    for window in SNAP_WINDOWS:
        x0, x1 = window.x0 + 0.5, window.x1 - 0.5
        ramp_z = window.z0 + 0.2
        # Chamfered tip so the tab rides into the base while the lid is still tilted.
        catches.append(
            _wedge(
                x0,
                x1,
                [
                    (SNAP_OUTER_Y - SNAP_THICKNESS, top),
                    (SNAP_OUTER_Y, top),
                    (SNAP_OUTER_Y, SNAP_BOTTOM_Z + SNAP_LEAD_IN),
                    SNAP_TIP,
                    (SNAP_OUTER_Y - SNAP_THICKNESS, SNAP_BOTTOM_Z),
                ],
            )
        )
        # The ramp faces down so the snap deflects as the lid closes.
        catches.append(
            _wedge(
                x0,
                x1,
                [
                    (SNAP_OUTER_Y, ramp_z),
                    SNAP_BUMP_TIP,
                    (SNAP_OUTER_Y + SNAP_BUMP, ramp_z + 1.0),
                    (SNAP_OUTER_Y, ramp_z + 1.0),
                ],
            )
        )
    return catches


def _lid_openings() -> list[cq.Workplane]:
    z0, z1 = BASE_Z - CUT_OVERSHOOT, OUTER_Z + 1
    pane_y0 = XIAO_BOX.y1 - LID_PANE_DEPTH
    pane_y1 = BOOT_ZONE.y1 + 1.0
    panes = [
        Box(BOOT_ZONE.x0 - 1.0, USB_CENTER_X - LID_BAR / 2, pane_y0, pane_y1, z0, z1),
        Box(USB_CENTER_X + LID_BAR / 2, RESET_ZONE.x1 + 1.0, pane_y0, pane_y1, z0, z1),
    ]
    half = SLOT_WIDTH / 2
    slots = [Box(XIAO_BOX.x0 + 1.5, XIAO_BOX.x1 - 1.5, y - half, y + half, z0, z1) for y in LID_EXIT_SLOTS_Y]
    relief_y, relief_z = LID_FRONT_RELIEF
    relief = _wedge(
        -1.0,
        OUTER_X + 1.0,
        [
            (-1.0, BASE_Z - 0.1),
            (relief_y, BASE_Z - 0.1),
            (relief_y, BASE_Z),
            (0.0, BASE_Z + relief_z),
            (-1.0, BASE_Z + relief_z),
        ],
    )
    return [relief, *[pane.solid().edges("|Z").fillet(1.0) for pane in panes], *[_slot(slot, "z") for slot in slots]]


def build_lid() -> cq.Workplane:
    lid = (
        cq.Workplane("XY")
        .box(OUTER_X, OUTER_Y, LID_PLATE, centered=False)
        .edges("|Z")
        .fillet(CORNER_RADIUS)
        .faces(">Z")
        .edges()
        .fillet(0.8)
        .translate((0, 0, BASE_Z))
    )
    for box in _lid_structure():
        lid = lid.union(box.solid(), clean=False)
    for catch in _lid_catches():
        lid = lid.union(catch, clean=False)
    for opening in _lid_openings():
        lid = lid.cut(opening, clean=False)
    return lid.clean()


def build_assembly() -> cq.Assembly:
    assembly = cq.Assembly(name="air_quality_sensor")
    assembly.add(build_base(), name="base", color=cq.Color(0.92, 0.92, 0.9))
    assembly.add(build_lid(), name="lid", color=cq.Color(0.8, 0.82, 0.85))
    for name, envelope in component_envelopes().items():
        assembly.add(envelope, name=name, color=cq.Color(0.2, 0.45, 0.75))
    if RIBBON_ROUTE is not None:
        assembly.add(ribbon_solid(), name="pms_ribbon", color=cq.Color(0.42, 0.48, 0.45))
    return assembly


def export_all(out_dir: Path) -> list[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    for name, part in (("base", build_base()), ("lid", build_lid())):
        for extension in ("step", "stl"):
            path = out_dir / f"{name}.{extension}"
            cq.exporters.export(part, str(path), tolerance=0.02, angularTolerance=0.1)
            written.append(path)
    assembly_path = out_dir / "assembly.step"
    build_assembly().export(str(assembly_path))
    written.append(assembly_path)
    return written


def _mesh(part: cq.Workplane) -> dict[str, list[float] | list[int]]:
    vertices, triangles = part.val().tessellate(0.03, 0.2)
    return {
        "vertices": [round(value, 2) for vertex in vertices for value in vertex.toTuple()],
        "triangles": [index for triangle in triangles for index in triangle],
    }


def mesh_data() -> dict[str, dict]:
    """Geometry for the browser preview in virtual/3d-layout.html."""
    return {
        "variant": VARIANT,
        "outer": {"x": OUTER_X, "y": OUTER_Y, "z": OUTER_Z},
        "ribbon": _mesh(ribbon_solid()) if RIBBON_ROUTE is not None else None,
        "parts": {"base": _mesh(build_base()), "lid": _mesh(build_lid())},
        "components": {
            name: [box.x0, box.x1, box.y0, box.y1, box.z0, box.z1] for name, box in COMPONENT_BOXES.items()
        },
        "board_details": {
            name: [box.x0, box.x1, box.y0, box.y1, box.z0, box.z1] for name, box in XIAO_DETAILS.items()
        },
        "connectors": {
            name: [box.x0, box.x1, box.y0, box.y1, box.z0, box.z1] for name, box in WIRE_CONNECTORS.items()
        },
        "assembly_aids": {
            name: [box.x0, box.x1, box.y0, box.y1, box.z0, box.z1] for name, box in ASSEMBLY_AIDS.items()
        },
        "wires": [
            {"name": wire.name, "color": wire.color, "radius": wire.radius, "points": wire.points} for wire in WIRES
        ],
    }


def write_viewer_mesh(path: Path) -> None:
    path.write_text(f"window.ENCLOSURE_MESH={json.dumps(mesh_data(), separators=(',', ':'))};\n", encoding="utf-8")


if __name__ == "__main__":
    here = Path(__file__).parent
    suffix = "" if VARIANT == "compact" else "-deep"
    for exported in export_all(here / "out" / VARIANT if VARIANT != "compact" else here / "out"):
        print(exported)
    viewer_mesh = here.parent / "virtual" / f"enclosure-mesh{suffix}.js"
    write_viewer_mesh(viewer_mesh)
    print(viewer_mesh)
