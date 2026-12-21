"""Checks added after the design review: part envelopes, thermal separation, the USB seat, connectors,
compliant mounting, the antenna and the cable pocket.

A passing check here is a CAD result. Anything that depends on a part that has not been measured is an
assumption named in enclosure.py and listed in dimensions.md.
"""
import math
import os
import re
import subprocess
import sys
from functools import reduce
from pathlib import Path

import cadquery as cq
import numpy as np
import pytest

import enclosure as enc
from test_enclosure import EMPTY, base, envelopes, lid, open_area_through_wall, overlap, solid_in  # noqa: F401

README = Path(__file__).parent.parent / "README.md"
BOARD_CONFIG = Path(__file__).parent.parent / "firmware" / "main" / "board_config.h"


def inflated(box: enc.Box, margin: float) -> enc.Box:
    return enc.Box(box.x0 - margin, box.x1 + margin, box.y0 - margin, box.y1 + margin, box.z0 - margin, box.z1 + margin)


def wire_path(wire: enc.Wire) -> cq.Workplane:
    return reduce(lambda joined, box: joined.union(box), (box.solid() for box in enc.wire_segments(wire)))


# --- 1. SCD41: the real package, not a 2.6 mm stand-in ---------------------------------------------


def test_scd41_package_is_the_datasheet_size() -> None:
    assert enc.SCD41_PACKAGE == (10.1, 10.1, 6.5)


def test_scd41_front_stack_covers_package_and_listing_thickness() -> None:
    # Sensirion: 6.5 mm package. Listing: 8.2 mm module. The larger of the two is used.
    assert enc.SCD41_FRONT_DEPTH >= enc.SCD41_PACKAGE[2]
    assert enc.SCD41_FRONT_DEPTH + enc.SCD41_PCB_THICKNESS >= enc.SCD41_MODULE_THICKNESS


def test_scd41_package_box_sits_on_the_board_face_and_leaves_air_in_front(
    base: cq.Workplane, lid: cq.Workplane
) -> None:
    box = enc.SCD41_PACKAGE_BOX
    assert box.x0 == pytest.approx(enc.SCD41_PCB.x1)
    assert box.x1 - box.x0 == pytest.approx(enc.SCD41_PACKAGE[2])
    assert enc.INNER_X1 - box.x1 >= enc.CLEARANCE
    assert solid_in(base, box) < EMPTY
    assert solid_in(lid, box) < EMPTY
    # The envelope of the whole front of the module contains the package, so the package is checked as well.
    front = enc.COMPONENT_BOXES["scd41_front"]
    assert front.x0 <= box.x0 and box.x1 <= front.x1
    assert front.y0 <= box.y0 and box.y1 <= front.y1
    assert front.z0 <= box.z0 and box.z1 <= front.z1


def test_scd41_package_square_is_the_datasheet_size_and_inside_the_module() -> None:
    box = enc.SCD41_PACKAGE_BOX
    assert box.y1 - box.y0 == pytest.approx(enc.SCD41_PACKAGE[0])
    assert box.z1 - box.z0 == pytest.approx(enc.SCD41_PACKAGE[1])
    pcb = enc.SCD41_PCB
    assert pcb.y0 <= box.y0 and box.y1 <= pcb.y1
    assert pcb.z0 <= box.z0 and box.z1 <= pcb.z1


@pytest.mark.parametrize("shift", [-0.5, 0.0, 0.5])
def test_scd41_rails_do_not_touch_a_package_that_is_off_centre_by_half_a_millimetre(
    shift: float, base: cq.Workplane
) -> None:
    # The listing does not say where the package sits on the module. Centred is assumed; this allows 0.5 mm.
    box = enc.SCD41_PACKAGE_BOX
    moved = enc.Box(box.x0, box.x1, box.y0 + shift, box.y1 + shift, box.z0, box.z1)
    assert solid_in(base, moved) < EMPTY


def test_scd41_vent_is_open_in_front_of_the_package_wherever_it_sits_on_the_module(base: cq.Workplane) -> None:
    # Worst case over sampled positions of the package on the module: the slots repeat every 3 mm, so the
    # sideways step is 0.25 mm, and the slots run the full height, so the vertical step is 2 mm.
    pcb = enc.SCD41_PCB
    side = enc.SCD41_PACKAGE[0]
    worst = None
    y = pcb.y0
    while y + side <= pcb.y1 + 1e-6:
        z = pcb.z0
        while z + side <= pcb.z1 + 1e-6:
            region = enc.Box(enc.INNER_X1, enc.OUTER_X, y, y + side, z, z + side)
            open_area = open_area_through_wall(base, region, enc.WALL)
            worst = open_area if worst is None else min(worst, open_area)
            z += 2.0
        y += 0.25
    assert worst is not None and worst >= 20


def test_scd41_still_faces_the_wall_away_from_the_pms_and_fan_flow() -> None:
    assert enc.SCD41_SENSOR.x0 - enc.PMS_FAN_PORT.x1 >= 25
    # The PMS5003 ports are in the front wall and the SCD41 vents are in the right wall.
    assert enc.PMS_FAN_PORT.y0 == pytest.approx(enc.INNER_Y0)
    assert enc.SCD41_SENSOR.x1 >= enc.INNER_X1 - enc.CLEARANCE - 1e-6


# --- 5. ENS160 and SCD41: separate chambers, sealed wire opening -----------------------------------


def test_a_baffle_separates_the_ens160_from_the_scd41(base: cq.Workplane) -> None:
    baffle = enc.ENS_SCD_BAFFLE
    assert baffle.y1 - baffle.y0 >= 1.0
    assert baffle.y0 >= enc.COMPONENT_BOXES["ens160_rear"].y1
    assert baffle.y1 <= enc.SCD41_PCB.y0
    assert baffle.x0 <= enc.PARTITION_X + 1e-6 and baffle.x1 >= enc.INNER_X1 - 1e-6
    assert baffle.z1 >= enc.BASE_Z - enc.PARTITION_TOP_GAP - 1e-6
    slot = enc.BAFFLE_WIRE_SLOT
    assert solid_in(base, baffle) == pytest.approx(baffle.volume - slot.volume, abs=0.05)


def test_the_only_opening_in_the_baffle_is_the_wire_slot_and_foam_closes_it(base: cq.Workplane) -> None:
    slot = enc.BAFFLE_WIRE_SLOT
    assert solid_in(base, slot) < EMPTY
    foam = enc.ASSEMBLY_AIDS["foam_baffle"]
    assert foam.x0 <= slot.x0 and foam.x1 >= slot.x1 and foam.z0 <= slot.z0 and foam.z1 >= slot.z1
    assert foam.y1 - foam.y0 >= 0.8
    # The foam lies flat against the chamber side of the baffle, over the whole slot.
    assert foam.y0 == pytest.approx(enc.ENS_SCD_BAFFLE.y1)
    assert foam.x0 < slot.x0 and slot.x1 < foam.x1 and foam.z0 < slot.z0 and slot.z1 < foam.z1


def test_ens160_wires_cross_the_baffle_only_through_the_slot() -> None:
    slot = enc.BAFFLE_WIRE_SLOT
    for wire in enc.WIRES:
        if not wire.name.startswith("ens160"):
            continue
        in_slot = overlap(wire_path(wire), slot.solid())
        crossing = overlap(wire_path(wire), enc.ENS_SCD_BAFFLE.solid())
        assert in_slot > 0 and crossing == pytest.approx(in_slot, abs=EMPTY)


def test_the_two_sensor_chambers_have_their_own_vents(base: cq.Workplane) -> None:
    ens_wall = enc.Box(enc.ENS160_SENSOR.x0, enc.ENS160_SENSOR.x1, 0, enc.WALL, enc.ENS160_SENSOR.z0, enc.ENS160_SENSOR.z1)
    scd_wall = enc.Box(enc.OUTER_X - enc.WALL, enc.OUTER_X, enc.SCD41_SENSOR.y0, enc.SCD41_SENSOR.y1, enc.SCD41_SENSOR.z0, enc.SCD41_SENSOR.z1)
    assert open_area_through_wall(base, ens_wall, enc.WALL) >= 20
    assert open_area_through_wall(base, scd_wall, enc.WALL) >= 20
    # The ENS160 vent is on the front wall and the SCD41 vent on the right wall, so the air paths differ.
    assert enc.ENS160_SENSOR.y1 <= enc.ENS_SCD_BAFFLE.y0
    assert enc.SCD41_SENSOR.y0 >= enc.ENS_SCD_BAFFLE.y1


# --- 3. USB: the plug has to seat, with its overmold ------------------------------------------------


def test_usb_receptacle_face_is_close_to_the_outer_wall_face() -> None:
    gap = enc.OUTER_Y - enc.USB_RECEPTACLE_FACE_Y
    assert 0 <= gap <= 0.5
    assert enc.USB_RECEPTACLE_FACE_Y == pytest.approx(enc.XIAO_BOX.y1 + enc.USB_SHELL[1])


def test_usb_opening_is_sized_for_the_overmold_and_not_only_for_the_metal() -> None:
    assert enc.USB_OPENING[0] >= enc.USB_OVERMOLD[0]
    assert enc.USB_OPENING[1] >= enc.USB_OVERMOLD[1]


def test_usb_plug_can_be_inserted_fully_through_the_opening(base: cq.Workplane, lid: cq.Workplane) -> None:
    path = enc.USB_INSERTION_PATH
    assert path.y0 == pytest.approx(enc.USB_RECEPTACLE_FACE_Y)
    assert path.y1 > enc.OUTER_Y + 20
    assert path.x1 - path.x0 >= enc.USB_OVERMOLD[0] - 1e-6
    assert path.z1 - path.z0 >= enc.USB_OVERMOLD[1] - 1e-6
    assert solid_in(base, path) < EMPTY
    assert solid_in(lid, path) < EMPTY


def test_usb_insertion_path_is_centred_on_the_receptacle() -> None:
    path = enc.USB_INSERTION_PATH
    assert (path.x0 + path.x1) / 2 == pytest.approx(enc.USB_CENTER_X)
    assert (path.z0 + path.z1) / 2 == pytest.approx(enc.USB_CENTER_Z)


def test_board_end_sits_in_a_pocket_of_the_rear_wall(base: cq.Workplane, envelopes: dict[str, cq.Workplane]) -> None:
    pocket = enc.BOARD_END_POCKET
    assert solid_in(base, pocket) < EMPTY
    assert pocket.y1 <= enc.OUTER_Y - 1.0
    board = enc.XIAO_BOX
    assert pocket.x0 <= board.x0 and board.x1 <= pocket.x1
    assert overlap(envelopes["xiao"], base) < EMPTY


def test_board_cannot_slide_along_the_usb_axis() -> None:
    board = enc.XIAO_BOX
    rear_play = enc.BOARD_END_POCKET.y1 - board.y1
    front_play = board.y0 - enc.PARTITION_Y1
    assert 0 <= rear_play <= 0.5
    assert 0 <= front_play <= 0.6


def test_boot_reset_and_led_stay_reachable_with_a_margin(lid: cq.Workplane) -> None:
    zones = (enc.BOOT_ZONE, enc.RESET_ZONE, *enc.LED_POSSIBLE_ZONES)
    for zone in zones:
        above = enc.Box(zone.x0 - 0.5, zone.x1 + 0.5, zone.y0 - 0.5, zone.y1 + 0.5, zone.z1, enc.OUTER_Z)
        assert solid_in(lid, above) < EMPTY, zone


# --- 4. Connectors: tolerances, passage, assembly path, pin mapping --------------------------------


def test_connectors_keep_a_realistic_gap_to_plastic_on_every_side(base: cq.Workplane, lid: cq.Workplane) -> None:
    for name, box in enc.WIRE_CONNECTORS.items():
        around = inflated(box, enc.CONNECTOR_CLEARANCE)
        assert solid_in(base, around) < EMPTY, name
        assert solid_in(lid, around) < EMPTY, name


def test_connectors_keep_a_gap_to_each_other_and_to_the_sensor_parts(envelopes: dict[str, cq.Workplane]) -> None:
    first, second = (inflated(box, enc.CONNECTOR_CLEARANCE / 2) for box in enc.WIRE_CONNECTORS.values())
    assert overlap(first.solid(), second.solid()) < EMPTY
    for name, box in enc.WIRE_CONNECTORS.items():
        around = inflated(box, enc.CONNECTOR_CLEARANCE).solid()
        for part_name, envelope in envelopes.items():
            assert overlap(envelope, around) < EMPTY, (name, part_name)


def inside_length(wire: enc.Wire, box: enc.Box, axis: int) -> float:
    """How much of the wire's centre line runs inside the box along one axis."""
    spans = ((box.x0, box.x1), (box.y0, box.y1), (box.z0, box.z1))
    total = 0.0
    for start, end in zip(wire.points, wire.points[1:]):
        along = next(i for i in range(3) if start[i] != end[i])
        if along != axis or not all(lo <= start[i] <= hi for i, (lo, hi) in enumerate(spans) if i != axis):
            continue
        low, high = sorted((start[axis], end[axis]))
        total += max(0.0, min(high, spans[axis][1]) - max(low, spans[axis][0]))
    return total


@pytest.mark.parametrize("sensor", sorted(enc.WIRE_CONNECTORS))
def test_every_wire_of_a_sensor_passes_through_its_connector(sensor: str) -> None:
    box = enc.WIRE_CONNECTORS[sensor]
    wires = [wire for wire in enc.WIRES if wire.name.startswith(sensor)]
    assert len(wires) == 4
    for wire in wires:
        assert any(inside_length(wire, box, axis) > 0 for axis in range(3)), wire.name


def test_the_ens160_wires_run_through_their_connector_from_end_to_end() -> None:
    # The connector lies along the wires, so each wire enters at one end and leaves at the other, without a bend.
    box = enc.WIRE_CONNECTORS["ens160"]
    assert box.y1 - box.y0 == pytest.approx(enc.WIRE_CONNECTOR_MATED)
    for wire in enc.WIRES:
        if wire.name.startswith("ens160"):
            assert inside_length(wire, box, 1) == pytest.approx(enc.WIRE_CONNECTOR_MATED), wire.name


def test_wire_passage_has_room_around_the_connector_on_every_side(base: cq.Workplane) -> None:
    passage = enc.WIRE_PASSAGE
    width, thickness = enc.WIRE_CONNECTOR_SIZE
    assert passage.x1 - passage.x0 >= width + 2 * enc.PASSAGE_CLEARANCE
    assert passage.z1 - passage.z0 >= thickness + 2 * enc.PASSAGE_CLEARANCE
    assert solid_in(base, passage) < EMPTY


def test_the_board_side_connector_can_be_pushed_through_the_passage_into_the_sensor_room(
    base: cq.Workplane, lid: cq.Workplane
) -> None:
    path = enc.CONNECTOR_PASSAGE_PATH
    assert solid_in(base, path) < EMPTY
    assert solid_in(lid, path) < EMPTY
    assert path.y0 <= enc.WIRE_PASSAGE.y0 and path.y1 >= enc.WIRE_PASSAGE.y1
    width, thickness = enc.WIRE_CONNECTOR_SIZE
    assert path.x1 - path.x0 == pytest.approx(width) and path.z1 - path.z0 == pytest.approx(thickness)


Vec = tuple[float, float, float]


def add(a: Vec, b: Vec, scale: float = 1.0) -> Vec:
    return (a[0] + scale * b[0], a[1] + scale * b[1], a[2] + scale * b[2])


def split_into_runs(points: tuple[Vec, ...], radius: float) -> tuple[list[list], list[str]]:
    """A square-cornered path as runs that can be bent: [axis, signed length, sideways steps inside the run].

    A 90 degree bend takes `radius` of straight wire on each side. A leg shorter than 2R between two corners cannot
    hold both, so it becomes a sideways step inside the longer of its neighbours, bent later as an S of two arcs.
    """
    runs: list[list] = []
    for start, end in zip(points, points[1:]):
        axis = next(i for i in range(3) if start[i] != end[i])
        runs.append([axis, end[axis] - start[axis], []])

    def taken(run: list) -> float:
        return sum((4 * radius * abs(a) - a * a) ** 0.5 for _, a in run[2])

    while True:
        short = [i for i in range(1, len(runs) - 1) if abs(runs[i][1]) < 2 * radius - 1e-9]
        if not short:
            return runs, []
        index = min(short, key=lambda i: abs(runs[i][1]))
        axis, length, steps = runs[index]
        before, after = runs[index - 1], runs[index + 1]
        host = max((before, after), key=lambda run: abs(run[1]) - taken(run))
        host[2].extend([(axis, length), *steps])
        del runs[index]
        if before[0] == after[0]:
            if before[1] * after[1] < 0:
                return runs, [f"a step of {abs(length):.2f} mm between runs that go opposite ways"]
            before[1] += after[1]
            before[2].extend(after[2])
            del runs[index]


def bend_room_problems(points: tuple[Vec, ...], radius: float) -> list[str]:
    """Why a square-cornered path cannot be bent with this radius; empty when it can."""
    runs, problems = split_into_runs(points, radius)
    for i, (_, length, steps) in enumerate(runs):
        corners = (i > 0) + (i < len(runs) - 1)
        needed = corners * radius + sum((4 * radius * abs(a) - a * a) ** 0.5 for _, a in steps)
        if abs(length) < needed - 1e-9:
            problems.append(f"leg {i} is {abs(length):.2f} mm and needs {needed:.2f} mm")
    return problems


def unit(axis: int, sign: float) -> Vec:
    return tuple(float(np.sign(sign)) if i == axis else 0.0 for i in range(3))  # type: ignore[return-value]


def bent_path(points: tuple[Vec, ...], radius: float, step_at: float, spacing: float = 0.4) -> list[Vec]:
    """The centre line of the wire as it can really be bent: straight runs, quarter arcs and S-steps.

    `step_at` places the S-steps along the straight part of their run, 0 at its start and 1 at its end.
    """
    runs, problems = split_into_runs(points, radius)
    assert not problems, problems
    path: list[Vec] = [points[0]]
    position = points[0]

    def straight(direction: Vec, length: float) -> None:
        nonlocal position
        count = max(1, math.ceil(length / spacing))
        for i in range(1, count + 1):
            path.append(add(position, direction, length * i / count))
        position = path[-1]

    def arc(centre: Vec, out: Vec, along: Vec, sweep: float) -> None:
        """From centre + radius * out, turning towards `along` by `sweep` radians."""
        nonlocal position
        count = max(2, math.ceil(radius * sweep / spacing))
        for i in range(1, count + 1):
            t = sweep * i / count
            path.append(add(add(centre, out, radius * math.cos(t)), along, radius * math.sin(t)))
        position = path[-1]

    for i, (axis, length, steps) in enumerate(runs):
        forward = unit(axis, length)
        lead = radius if i > 0 else 0.0
        trail = radius if i < len(runs) - 1 else 0.0
        advance = sum((4 * radius * abs(a) - a * a) ** 0.5 for _, a in steps)
        free = abs(length) - lead - trail - advance
        assert free >= -1e-9, (i, free)
        straight(forward, max(0.0, free) * step_at)
        for step_axis, offset in steps:
            side = unit(step_axis, offset)
            sweep = math.acos(1 - abs(offset) / (2 * radius))
            # First arc bends away from the run, the second bends back into it.
            arc(add(position, side, radius), add((0, 0, 0), side, -1), forward, sweep)
            middle = position
            # The second arc curves the other way, so the run ends parallel to where it started, `offset` to the side.
            centre = add(add(middle, side, -radius * math.cos(sweep)), forward, radius * math.sin(sweep))
            count = max(2, math.ceil(radius * sweep / spacing))
            for k in range(1, count + 1):
                t = sweep * (1 - k / count)
                path.append(add(add(centre, side, radius * math.cos(t)), forward, -radius * math.sin(t)))
            position = path[-1]
        straight(forward, max(0.0, free) * (1 - step_at))
        if i < len(runs) - 1:
            next_direction = unit(runs[i + 1][0], runs[i + 1][1])
            arc(add(position, next_direction, radius), add((0, 0, 0), next_direction, -1), forward, math.pi / 2)
    return path


def distance_to_box(point: Vec, box: enc.Box) -> float:
    spans = ((box.x0, box.x1), (box.y0, box.y1), (box.z0, box.z1))
    return math.dist(point, tuple(min(max(v, lo), hi) for v, (lo, hi) in zip(point, spans)))


def nearest_obstacle(path: list[Vec], wire: enc.Wire, base_shape, lid_shape, others: dict[str, list[Vec]]) -> str:
    """The first thing that the bent wire runs into, or an empty string."""
    slack = 0.02
    radius = wire.radius
    sensor = wire.name.split("_")[0]
    # A wire begins and ends on a part, so the samples next to its two ends are not checked against the parts.
    clear_of_ends = [p for p in path if min(math.dist(p, path[0]), math.dist(p, path[-1])) > radius + 0.1]
    for name, box in enc.COMPONENT_BOXES.items():
        hit = min(distance_to_box(p, box) for p in clear_of_ends)
        if hit < radius - slack:
            return f"{name} at {hit:.2f}"
    for name, box in enc.WIRE_CONNECTORS.items():
        if name != sensor and min(distance_to_box(p, box) for p in path) < radius - slack:
            return f"connector {name}"
    for name, other in others.items():
        array = np.array(other)
        hit = min(float(np.min(np.linalg.norm(array - np.array(p), axis=1))) for p in path)
        if hit < 2 * radius - 0.1:
            return f"wire {name} at {hit:.2f}"
    for name, shape in (("base", base_shape), ("lid", lid_shape)):
        for p in clear_of_ends[::2]:
            vertex = cq.Vertex.makeVertex(*p)
            if shape.distance(vertex) < radius - slack or shape.isInside(cq.Vector(*p)):
                return f"{name} near {tuple(round(v, 1) for v in p)}"
    return ""


def test_bend_room_rejects_a_leg_too_short_for_two_bends() -> None:
    # 6.75 mm between two 90 degree corners of radius 3.6 has no room for two corners: each takes 3.6 mm of it. It
    # can only be a sideways step inside a neighbouring run, and here both runs are 8 mm, too short for the step
    # (7.19 mm) and their own corner (3.6 mm).
    assert bend_room_problems(((0, 0, 0), (8, 0, 0), (8, 6.75, 0), (8, 6.75, 8)), 3.6)
    assert not bend_room_problems(((0, 0, 0), (20, 0, 0), (20, 6.75, 0), (20, 6.75, 20)), 3.6)
    assert not bend_room_problems(((0, 0, 0), (8, 0, 0), (8, 7.25, 0), (8, 7.25, 8)), 3.6)
    # A step of 1.1 mm is taken as an S inside the long run beside it.
    assert not bend_room_problems(((0, 0, 0), (0, 30, 0), (1.1, 30, 0), (1.1, 30, 8)), 3.6)
    # But not when neither run beside it has room for the S and for its own corner.
    assert bend_room_problems(((0, 0, 0), (0, 5, 0), (1.1, 5, 0), (1.1, 5, 5)), 3.6)


def test_the_bent_path_keeps_both_ends_and_the_radius() -> None:
    points = ((0, 0, 0), (0, 30, 0), (1.1, 30, 0), (1.1, 30, 20), (15, 30, 20))
    path = bent_path(points, 3.6, 0.5, spacing=0.05)
    assert path[0] == points[0]
    assert math.dist(path[-1], points[-1]) < 1e-9
    # No joint is kinked: the direction changes by no more than one sample of the arc allows.
    directions = [np.subtract(b, a) / math.dist(a, b) for a, b in zip(path, path[1:]) if math.dist(a, b) > 1e-9]
    worst = max(math.acos(float(np.clip(np.dot(u, v), -1, 1))) for u, v in zip(directions, directions[1:]))
    assert worst <= 0.05 / 3.6 * 1.5


def test_sensor_wires_have_room_to_bend_at_every_corner() -> None:
    # A silicone wire bends no tighter than three times its diameter. This is an assumption, not a measurement.
    # The PMS5003 leads are short placeholders: the pin order on the G5 adapter is not known, so they are not checked.
    for wire in enc.WIRES:
        if wire.name.startswith(("scd41", "ens160")):
            assert not bend_room_problems(wire.points, enc.WIRE_MIN_BEND_RADIUS), wire.name


def test_bent_sensor_wires_fit_between_the_plastic_the_parts_and_the_other_wires(
    base: cq.Workplane, lid: cq.Workplane
) -> None:
    # The square-cornered wires are checked above. Bending them cuts the corners and moves the steps, so the bent
    # centre line is checked again, with each step placed at the middle, the start or the end of its run.
    sensor_wires = [w for w in enc.WIRES if w.name.startswith(("scd41", "ens160"))]
    squared = {
        w.name: [p for a, b in zip(w.points, w.points[1:]) for p in
                 (add(a, tuple(np.subtract(b, a)), i / 60) for i in range(61))]
        for w in enc.WIRES if w not in sensor_wires and w.name != "pms_cable"
    }
    chosen: dict[str, list[Vec]] = {}
    for wire in sensor_wires:
        failures = []
        for step_at in (0.5, 0.0, 1.0):
            path = bent_path(wire.points, enc.WIRE_MIN_BEND_RADIUS, step_at)
            assert path[0] == wire.points[0] and math.dist(path[-1], wire.points[-1]) < 1e-6, wire.name
            others = {
                name: other for name, other in {**squared, **chosen}.items()
                if next(w.net for w in enc.WIRES if w.name == name) != wire.net
            }
            problem = nearest_obstacle(path, wire, base.val(), lid.val(), others)
            if not problem:
                chosen[wire.name] = path
                break
            failures.append(problem)
        assert wire.name in chosen, (wire.name, failures)


def readme_wiring() -> dict[str, tuple[str, int | None]]:
    text = README.read_text(encoding="utf-8")
    table = text.split("## Wiring", 1)[1].split("\n## ", 1)[0]
    rows: dict[str, tuple[str, int | None]] = {}
    for line in table.splitlines():
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if len(cells) < 2 or cells[0] in ("From", "---") or cells[0].startswith("---"):
            continue
        match = re.match(r"(\w+)(?: \(GPIO(\d+)\b)?", cells[1])
        if match:
            rows[cells[0]] = (match.group(1), int(match.group(2)) if match.group(2) else None)
    return rows


def pad_of(wire: enc.Wire) -> str:
    end = wire.points[-1]
    for pin, (x, y) in enc.XIAO_PADS.items():
        if abs(end[0] - x) < 1e-6 and abs(end[1] - y) < 1e-6:
            return pin
    raise AssertionError(f"{wire.name} does not end on a pad")


def test_model_pins_match_the_readme_wiring_table() -> None:
    rows = readme_wiring()
    expected = {
        "scd41_vcc": "SCD41 VCC", "scd41_gnd": "SCD41 GND", "scd41_sda": "SCD41 SDA", "scd41_scl": "SCD41 SCL",
        "ens160_vin": "ENS160+AHT21 VIN", "ens160_gnd": "ENS160 GND", "ens160_sda": "ENS160 SDA",
        "ens160_scl": "ENS160 SCL", "pms_5v": "PMS5003 VCC", "pms_gnd": "PMS5003 GND", "pms_tx": "PMS5003 TX",
        "pms_rx": "PMS5003 RX",
    }
    wires = {wire.name: wire for wire in enc.WIRES}
    for wire_name, label in expected.items():
        assert label in rows, label
        assert pad_of(wires[wire_name]) == rows[label][0], wire_name


def test_readme_gpio_numbers_match_the_firmware_pin_assignment() -> None:
    rows = readme_wiring()
    config = BOARD_CONFIG.read_text(encoding="utf-8").split("#else", 1)[1]
    pins = dict(re.findall(r"#define (BOARD_PIN_\w+) (\d+)", config))
    assert rows["SCD41 SDA"][1] == int(pins["BOARD_PIN_I2C_SDA"])
    assert rows["SCD41 SCL"][1] == int(pins["BOARD_PIN_I2C_SCL"])
    assert rows["ENS160 SDA"][1] == int(pins["BOARD_PIN_I2C_SDA"])
    assert rows["ENS160 SCL"][1] == int(pins["BOARD_PIN_I2C_SCL"])
    # PMS5003 TX goes to the board's UART RX, and PMS5003 RX to its UART TX.
    assert rows["PMS5003 TX"][1] == int(pins["BOARD_PIN_PMS_RX"])
    assert rows["PMS5003 RX"][1] == int(pins["BOARD_PIN_PMS_TX"])


# --- 6. PMS5003 on foam, with seal and port alignment held over the tolerances ---------------------


def test_pms_does_not_rest_on_plastic(base: cq.Workplane) -> None:
    below = enc.Box(enc.PMS_BOX.x0, enc.PMS_BOX.x1, enc.PMS_BOX.y0, enc.PMS_BOX.y1, enc.FLOOR, enc.PMS_BOX.z0)
    assert solid_in(base, below) < EMPTY


@pytest.mark.parametrize("name", ["tape_floor_left", "tape_floor_right"])
def test_floor_foam_fills_the_gap_under_the_sensor(name: str) -> None:
    strip = enc.ASSEMBLY_AIDS[name]
    assert strip.z0 == pytest.approx(enc.FLOOR)
    assert strip.z1 == pytest.approx(enc.PMS_BOX.z0)
    assert enc.PMS_BOX.x0 <= strip.x0 and strip.x1 <= enc.PMS_BOX.x1
    assert enc.PMS_BOX.y0 <= strip.y0 and strip.y1 <= enc.PMS_BOX.y1


def test_foam_compression_stays_in_range_over_the_assumed_tolerances() -> None:
    tol = enc.PMS_STACK_TOLERANCE
    gaps = {
        "floor": enc.PMS_BOX.z0 - enc.FLOOR,
        "lid": enc.ASSEMBLY_AIDS["tape_lid_left"].z1 - enc.PMS_BOX.z1,
        "front": enc.GASKET_GAP,
    }
    for name, gap in gaps.items():
        for shifted in (gap - tol, gap + tol):
            compression = enc.tape_compression(shifted)
            assert 0.10 <= compression <= 0.60, (name, shifted, compression)
        # Even at the loose end the tape still touches both faces.
        assert gap + tol <= enc.GASKET_TAPE + 1e-9, name


def test_lid_pads_touch_the_sensor_only_through_foam(lid: cq.Workplane) -> None:
    gap = enc.Box(enc.PMS_BOX.x0, enc.PMS_BOX.x1, enc.PMS_BOX.y0, enc.PMS_BOX.y1, enc.PMS_BOX.z1, enc.PMS_BOX.z1 + 0.1)
    assert solid_in(lid, gap) < EMPTY


@pytest.mark.parametrize("dx", [-enc.CLEARANCE, 0.0, enc.CLEARANCE])
@pytest.mark.parametrize("dz", [-enc.PMS_STACK_TOLERANCE, 0.0, enc.PMS_STACK_TOLERANCE])
def test_pms_ports_stay_open_when_the_sensor_sits_off_nominal(dx: float, dz: float, base: cq.Workplane) -> None:
    for port, area in ((enc.PMS_SMALL_PORTS, enc.PMS_SMALL_PORTS_AREA), (enc.PMS_FAN_PORT, enc.PMS_FAN_PORT_AREA)):
        wall = enc.Box(port.x0 + dx, port.x1 + dx, 0, enc.WALL, port.z0 + dz, port.z1 + dz)
        assert open_area_through_wall(base, wall, enc.WALL) >= area


# --- 7. Antenna ------------------------------------------------------------------------------------


def test_board_keeps_five_millimetres_from_the_pms_metal_case() -> None:
    assert enc.XIAO_BOX.x0 - enc.PMS_BOX.x1 >= 5.2 - 1e-6


def test_nothing_conductive_enters_the_antenna_keepout(envelopes: dict[str, cq.Workplane]) -> None:
    keepout = enc.ANTENNA_KEEPOUT.solid()
    for name, envelope in envelopes.items():
        if name in ("xiao", "xiao_usb"):
            continue
        assert overlap(envelope, keepout) < EMPTY, name
    for wire in enc.WIRES:
        assert overlap(wire_path(wire), keepout) < EMPTY, wire.name


def test_antenna_keepout_is_at_the_board_end_away_from_the_usb() -> None:
    keepout = enc.ANTENNA_KEEPOUT
    board = enc.XIAO_BOX
    assert keepout.y0 < board.y0 < keepout.y1  # the end opposite the USB connector
    assert keepout.y1 <= board.y0 + 10
    assert keepout.y1 < board.y1 - 5


# --- 2. The flat cable of the PMS5003: a constructive route, or a reason why there is none -------------
#
# The ribbon is 10 x 1 mm, and bends only about its width (along X), so that its route is one plane of Y and Z. It is
# neither twisted nor creased. Both plugs are wider than the ribbon along X, so the ribbon leaves each plug along
# its axis, +Y at the sensor, and arrives at the adapter along +Y into a plug that faces the sensor.

compact_only = pytest.mark.skipif(enc.VARIANT != "compact", reason="checks the compact enclosure")
deep_only = pytest.mark.skipif(enc.VARIANT != "deep", reason="checks the deep variant, ENCLOSURE_VARIANT=deep")


@compact_only
def test_compact_has_no_flat_cable_route() -> None:
    assert enc.RIBBON_ROUTE is None
    with pytest.raises(ValueError):
        enc.ribbon_solid()


@compact_only
def test_compact_plugs_are_in_different_bands_so_a_cable_that_is_not_twisted_cannot_join_them() -> None:
    # A ribbon that bends only about its width stays in one band along X. The band of the sensor plug and the band
    # of the adapter plug have to overlap by the whole width, and here they are apart.
    sensor = enc.RIBBON_BAND_X
    adapter = (enc.ADAPTER_PLUG_BOX.x0, enc.ADAPTER_PLUG_BOX.x1)
    overlap_x = min(sensor[1], adapter[1]) - max(sensor[0], adapter[0])
    assert overlap_x < enc.RIBBON_WIDTH
    assert max(sensor[0], adapter[0]) - min(sensor[1], adapter[1]) > 10


@compact_only
def test_compact_rear_wall_is_closer_than_the_first_bend_of_the_cable() -> None:
    # The cable leaves the end of the plug, and the first bend needs a straight run and the bend radius.
    gap = enc.INNER_Y1 - enc.PMS_PLUG.y1
    assert 0 < gap < enc.RIBBON_END_STRAIGHT + enc.RIBBON_INNER_RADIUS


@compact_only
def test_the_deep_variant_passes_the_whole_suite() -> None:
    # Runs this suite again on the deep variant: every check above, with the flat cable route as well.
    env = {**os.environ, "ENCLOSURE_VARIANT": "deep"}
    result = subprocess.run(
        [sys.executable, "-m", "pytest", str(Path(__file__).parent), "-q", "-p", "no:cacheprovider"],
        env=env, capture_output=True, text=True, timeout=1800, check=False,
    )
    assert result.returncode == 0, result.stdout[-3000:] + result.stderr[-1000:]
    assert " passed" in result.stdout and "failed" not in result.stdout.splitlines()[-1]


@deep_only
def test_the_ribbon_is_as_long_as_the_cable_and_does_not_bend_tighter_than_the_limit() -> None:
    route = enc.RIBBON_ROUTE
    assert route is not None
    assert route.length == pytest.approx(enc.RIBBON_LENGTH, abs=1e-6)
    assert route.min_inner_radius >= enc.RIBBON_MIN_INNER_RADIUS
    assert route.min_inner_radius == pytest.approx(enc.RIBBON_INNER_RADIUS)


@deep_only
def test_the_ribbon_starts_at_the_sensor_plug_and_ends_at_the_adapter_plug_in_line_with_both() -> None:
    route = enc.RIBBON_ROUTE
    assert route is not None
    (start_y, start_z), start_heading = route.samples()[0]
    plug = enc.PMS_PLUG
    assert start_y == pytest.approx(plug.y1) and start_heading == pytest.approx(0)
    assert plug.z0 <= start_z - enc.RIBBON_THICKNESS / 2 and start_z + enc.RIBBON_THICKNESS / 2 <= plug.z1
    adapter = enc.ADAPTER_PLUG_BOX
    assert route.y == pytest.approx(adapter.y0) and route.heading == pytest.approx(0)
    assert adapter.z0 <= route.z - enc.RIBBON_THICKNESS / 2 and route.z + enc.RIBBON_THICKNESS / 2 <= adapter.z1
    # Along X: inside the sensor plug with room on both sides, and as wide as the adapter plug.
    assert plug.x0 + 1.0 <= enc.RIBBON_BAND_X[0] and enc.RIBBON_BAND_X[1] <= plug.x1 - 1.0
    assert enc.RIBBON_BAND_X[0] == pytest.approx(adapter.x0) and enc.RIBBON_BAND_X[1] == pytest.approx(adapter.x1)
    assert enc.RIBBON_BAND_X[1] - enc.RIBBON_BAND_X[0] == pytest.approx(enc.RIBBON_WIDTH)


@deep_only
def test_the_ribbon_has_a_straight_run_at_both_plugs() -> None:
    route = enc.RIBBON_ROUTE
    assert route is not None
    assert route.pieces[0][0] == "line" and route.pieces[0][3] == pytest.approx(enc.RIBBON_END_STRAIGHT)
    assert route.pieces[-1][0] == "line" and route.pieces[-1][3] == pytest.approx(enc.RIBBON_END_STRAIGHT)


@deep_only
def test_neighbouring_layers_of_the_ribbon_do_not_touch() -> None:
    route = enc.RIBBON_ROUTE
    assert route is not None
    assert route.min_layer_gap() >= 2 * enc.RIBBON_CLEARANCE


@deep_only
def test_the_ribbon_solid_is_one_valid_solid_of_the_right_section() -> None:
    solid = enc.ribbon_solid()
    assert len(solid.solids().vals()) == 1
    assert solid.val().isValid()
    box = solid.val().BoundingBox()
    assert box.xlen == pytest.approx(enc.RIBBON_WIDTH)
    # Section area times the width is the volume, so the thickness is the one that was asked for.
    assert solid.val().Volume() == pytest.approx(enc.RIBBON_LENGTH * enc.RIBBON_THICKNESS * enc.RIBBON_WIDTH, rel=1e-4)


@deep_only
def test_the_ribbon_touches_no_plastic_part_or_wire(
    base: cq.Workplane, lid: cq.Workplane, envelopes: dict[str, cq.Workplane]
) -> None:
    ribbon_solid = enc.ribbon_solid()
    assert overlap(base, ribbon_solid) < EMPTY
    assert overlap(lid, ribbon_solid) < EMPTY
    for name, envelope in envelopes.items():
        assert overlap(envelope, ribbon_solid) < EMPTY, name
    for wire in enc.WIRES:
        assert overlap(wire_path(wire), ribbon_solid) < EMPTY, wire.name


@deep_only
def test_the_ribbon_keeps_the_clearance_from_plastic_parts_and_wires(
    base: cq.Workplane, lid: cq.Workplane, envelopes: dict[str, cq.Workplane]
) -> None:
    grown = enc.ribbon_solid(extra=enc.RIBBON_CLEARANCE)
    assert overlap(base, grown) < EMPTY
    assert overlap(lid, grown) < EMPTY
    # The two plugs are where the ribbon starts and ends, so the grown ribbon touches them.
    for name, envelope in envelopes.items():
        if name not in ("pms5003_plug", "adapter_plug"):
            assert overlap(envelope, grown) < EMPTY, name
    for wire in enc.WIRES:
        assert overlap(wire_path(wire), grown) < EMPTY, wire.name


@deep_only
def test_the_ribbon_lies_inside_its_room() -> None:
    box = enc.ribbon_solid().val().BoundingBox()
    room = enc.PMS_CABLE_ROUTE
    assert room.x0 - 1e-6 <= box.xmin and box.xmax <= room.x1 + 1e-6
    assert room.y0 - 1e-6 <= box.ymin and box.ymax <= room.y1 + 1e-6
    assert room.z0 + enc.RIBBON_CLEARANCE <= box.zmin
    assert box.zmax <= enc.BASE_Z - enc.RIBBON_CLEARANCE


@deep_only
def test_the_deep_variant_fits_the_printer_bed() -> None:
    assert enc.OUTER_X <= 180 and enc.OUTER_Y <= 180
