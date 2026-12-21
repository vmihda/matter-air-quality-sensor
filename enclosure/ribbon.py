"""The flat cable of the PMS5003 as a constructive path.

The ribbon is W wide (along X) and T thick. It bends only about its width axis, so its centre line stays in
one plane perpendicular to X, here the Y-Z plane, and the plane is the same along the whole cable: the ribbon is
neither twisted nor creased. Coordinates in this module are (y, z) pairs; a heading is an angle in that plane,
0 along +Y and pi/2 along +Z.

Nothing here knows about the enclosure. enclosure.py gives the two plug exits and the free space, and asks for a
path of a given length; the tests then check the path against the solids.
"""
import math
from dataclasses import dataclass, field

Point = tuple[float, float]


@dataclass
class Path:
    """A centre line made of straight runs and circular arcs, joined without a kink."""

    y: float
    z: float
    heading: float = 0.0
    thickness: float = 1.0
    pieces: list[tuple] = field(default_factory=list)

    def line(self, length: float) -> "Path":
        if length < -1e-9:
            raise ValueError(f"negative run {length}")
        start = (self.y, self.z)
        self.y += length * math.cos(self.heading)
        self.z += length * math.sin(self.heading)
        self.pieces.append(("line", start, self.heading, length))
        return self

    def arc(self, turn: float, radius: float) -> "Path":
        """Turn left (positive angle) or right by `turn` radians on a centre-line radius."""
        sign = 1.0 if turn > 0 else -1.0
        centre = (
            self.y + sign * radius * -math.sin(self.heading),
            self.z + sign * radius * math.cos(self.heading),
        )
        a0 = math.atan2(self.z - centre[1], self.y - centre[0])
        self.pieces.append(("arc", centre, radius, a0, turn))
        a1 = a0 + turn
        self.y = centre[0] + radius * math.cos(a1)
        self.z = centre[1] + radius * math.sin(a1)
        self.heading += turn
        return self

    @property
    def length(self) -> float:
        return sum(p[3] if p[0] == "line" else abs(p[4]) * p[2] for p in self.pieces)

    @property
    def min_inner_radius(self) -> float:
        radii = [p[2] - self.thickness / 2 for p in self.pieces if p[0] == "arc"]
        return min(radii) if radii else math.inf

    def samples(self, step_deg: float = 2.0, line_step: float = 0.5) -> list[tuple[Point, float]]:
        """Points of the centre line with the heading at each, in order along the cable."""
        out: list[tuple[Point, float]] = []
        for piece in self.pieces:
            if piece[0] == "line":
                _, start, heading, length = piece
                count = max(1, math.ceil(length / line_step))
                for i in range(count):
                    d = length * i / count
                    out.append(((start[0] + d * math.cos(heading), start[1] + d * math.sin(heading)), heading))
            else:
                _, centre, radius, a0, turn = piece
                count = max(1, math.ceil(abs(math.degrees(turn)) / step_deg))
                sign = 1.0 if turn > 0 else -1.0
                for i in range(count):
                    a = a0 + turn * i / count
                    out.append(
                        ((centre[0] + radius * math.cos(a), centre[1] + radius * math.sin(a)), a + sign * math.pi / 2)
                    )
        out.append(((self.y, self.z), self.heading))
        return out

    def at(self, piece: tuple, fraction: float) -> tuple[Point, float]:
        """Point of the centre line and heading at a fraction of the way along one piece."""
        if piece[0] == "line":
            _, start, heading, length = piece
            d = length * fraction
            return (start[0] + d * math.cos(heading), start[1] + d * math.sin(heading)), heading
        _, centre, radius, a0, turn = piece
        a = a0 + turn * fraction
        sign = 1.0 if turn > 0 else -1.0
        return (centre[0] + radius * math.cos(a), centre[1] + radius * math.sin(a)), a + sign * math.pi / 2

    def contour(self, extra: float = 0.0) -> list[tuple]:
        """Closed contour of the ribbon cross-section, grown by `extra` on both faces, in exact lines and arcs.

        The first entry is ("move", point); then ("line", end) or ("arc", middle, end), and the contour closes back
        to the first point.
        """
        half = self.thickness / 2 + extra

        def offset(piece: tuple, fraction: float, side: float) -> Point:
            (y, z), heading = self.at(piece, fraction)
            return (y - side * half * math.sin(heading), z + side * half * math.cos(heading))

        pieces = [p for p in self.pieces if not (p[0] == "line" and p[3] < 1e-9)]
        out: list[tuple] = [("move", offset(pieces[0], 0.0, 1.0))]
        for piece in pieces:
            if piece[0] == "line":
                out.append(("line", offset(piece, 1.0, 1.0)))
            else:
                out.append(("arc", offset(piece, 0.5, 1.0), offset(piece, 1.0, 1.0)))
        out.append(("line", offset(pieces[-1], 1.0, -1.0)))
        for piece in reversed(pieces):
            if piece[0] == "line":
                out.append(("line", offset(piece, 0.0, -1.0)))
            else:
                out.append(("arc", offset(piece, 0.5, -1.0), offset(piece, 0.0, -1.0)))
        return out

    def min_layer_gap(self, skip: float = 12.0) -> float:
        """Smallest air gap between two parts of the ribbon that are not neighbours along its length."""
        points = [p for p, _ in self.samples(step_deg=3.0, line_step=1.0)]
        # Distance along the cable of each sample, to skip the neighbours.
        steps = [0.0]
        for a, b in zip(points, points[1:]):
            steps.append(steps[-1] + math.dist(a, b))
        best = math.inf
        for i, a in enumerate(points):
            for j in range(i + 1, len(points)):
                if steps[j] - steps[i] < skip:
                    continue
                best = min(best, math.dist(a, points[j]))
        return best - self.thickness


def serpentine_route(
    start: Point, end_z: float, radius: float, stub: float, legs: int, bottom_z: float, thickness: float, length: float
) -> Path:
    """From a plug that points along +Y, up, back and forth on vertical legs, and out to a plug that faces -Y.

    `radius` is the radius of the centre line. `bottom_z` is the height of the centres of the bottom turns, and the
    height of the top turns is chosen so that the path is exactly `length` long. `legs` is even, so that the last
    leg runs down and the cable leaves at the height `end_z`. `stub` is the straight run at each plug.
    """

    if legs % 2 or legs < 2:
        raise ValueError("an even number of legs is needed, so that the last one runs down")

    def build(top_z: float) -> Path:
        path = Path(start[0], start[1], 0.0, thickness)
        path.line(stub)
        path.arc(math.pi / 2, radius)
        path.line(top_z - path.z)
        for turn in range(1, legs):
            if turn % 2:
                path.arc(-math.pi, radius)
                # The last leg ends where the closing turn starts, not at the bottom of the others.
                path.line(path.z - (bottom_z if turn < legs - 1 else end_z + radius))
            else:
                path.arc(math.pi, radius)
                path.line(top_z - path.z)
        path.arc(math.pi / 2, radius)
        path.line(stub)
        return path

    # Length grows with top_z, so bisect on it between the lowest sensible turn and a generous upper bound.
    low, high = max(start[1] + radius, bottom_z), 200.0
    if build(low).length > length + 1e-9:
        raise ValueError("even with the turns as low as possible the path is longer than the cable")
    for _ in range(80):
        mid = (low + high) / 2
        if build(mid).length < length:
            low = mid
        else:
            high = mid
    return build((low + high) / 2)
