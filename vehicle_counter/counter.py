"""Directional line-crossing counter for tracked vehicles."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from typing import Dict, Optional, Tuple


@dataclass(frozen=True)
class Point:
    """A 2D point in image pixel coordinates."""

    x: float
    y: float

    def as_int_tuple(self) -> Tuple[int, int]:
        return int(round(self.x)), int(round(self.y))


@dataclass(frozen=True)
class CountEvent:
    """One vehicle crossing the counting line."""

    frame_index: int
    timestamp_sec: float
    track_id: int
    class_name: str
    direction: str
    x: int
    y: int


def _cross(a: Point, b: Point, p: Point) -> float:
    """Cross product of vector AB and vector AP."""

    return (b.x - a.x) * (p.y - a.y) - (b.y - a.y) * (p.x - a.x)


def _vector_cross(ax: float, ay: float, bx: float, by: float) -> float:
    return ax * by - ay * bx


def segment_intersection(
    p1: Point,
    p2: Point,
    a: Point,
    b: Point,
    eps: float = 1e-7,
) -> Optional[Tuple[float, float]]:
    """Return the intersection point of segments P1P2 and AB, if it exists."""

    rx = p2.x - p1.x
    ry = p2.y - p1.y
    sx = b.x - a.x
    sy = b.y - a.y
    denominator = _vector_cross(rx, ry, sx, sy)

    if abs(denominator) < eps:
        return None

    qpx = a.x - p1.x
    qpy = a.y - p1.y
    t = _vector_cross(qpx, qpy, sx, sy) / denominator
    u = _vector_cross(qpx, qpy, rx, ry) / denominator

    if -eps <= t <= 1.0 + eps and -eps <= u <= 1.0 + eps:
        x = p1.x + t * rx
        y = p1.y + t * ry
        return x, y

    return None


@dataclass
class _TrackState:
    class_name: str
    previous: Optional[Point] = None
    stable_side: Optional[int] = None
    last_frame: int = -1
    last_time: float = 0.0


class CountingLine:
    """A virtual line that counts tracked objects crossing it once per ID."""

    POSITIVE = "positive"
    NEGATIVE = "negative"

    def __init__(
        self,
        start: Point,
        end: Point,
        name: str = "main_line",
        positive_label: str = "positive",
        negative_label: str = "negative",
        max_track_age: int = 300,
        side_epsilon: float = 1e-6,
    ) -> None:
        self.start = start
        self.end = end
        self.name = name
        self.positive_label = positive_label
        self.negative_label = negative_label
        self.max_track_age = max_track_age
        self.side_epsilon = side_epsilon

        self.total_count = 0
        self.direction_counts = {self.POSITIVE: 0, self.NEGATIVE: 0}
        self.class_counts: Dict[str, Dict[str, int]] = defaultdict(
            lambda: {"total": 0, self.POSITIVE: 0, self.NEGATIVE: 0}
        )
        self.events = []

        self._tracks: Dict[int, _TrackState] = {}
        self._counted_ids: set[int] = set()

    def _side(self, point: Point) -> float:
        return _cross(self.start, self.end, point)

    def update(
        self,
        track_id: int,
        point: Point,
        class_name: str,
        frame_index: int,
        timestamp_sec: float,
    ) -> Optional[CountEvent]:
        """Update one tracked object and return a crossing event if it crosses."""

        state = self._tracks.get(track_id)
        if state is None:
            state = _TrackState(class_name=class_name)
            self._tracks[track_id] = state

        # A tracker ID normally keeps one class. Update it if the model label changes.
        state.class_name = class_name
        state.last_frame = frame_index
        state.last_time = timestamp_sec

        current_side_value = self._side(point)
        current_side = 0
        if current_side_value > self.side_epsilon:
            current_side = 1
        elif current_side_value < -self.side_epsilon:
            current_side = -1

        event: Optional[CountEvent] = None
        previous_point = state.previous
        old_side = state.stable_side

        if (
            track_id not in self._counted_ids
            and previous_point is not None
            and old_side in (-1, 1)
            and current_side in (-1, 1)
            and current_side != old_side
        ):
            intersection = segment_intersection(
                previous_point, point, self.start, self.end
            )
            if intersection is not None:
                direction = (
                    self.POSITIVE
                    if old_side < 0 < current_side
                    else self.NEGATIVE
                )
                x, y = intersection
                event = CountEvent(
                    frame_index=frame_index,
                    timestamp_sec=round(float(timestamp_sec), 3),
                    track_id=track_id,
                    class_name=class_name,
                    direction=direction,
                    x=int(round(x)),
                    y=int(round(y)),
                )
                self._record_event(event)
                self._counted_ids.add(track_id)

        if current_side != 0:
            state.stable_side = current_side
        state.previous = point

        self._prune_old_tracks(frame_index)
        return event

    def _record_event(self, event: CountEvent) -> None:
        self.events.append(event)
        self.total_count += 1
        self.direction_counts[event.direction] += 1

        class_stat = self.class_counts[event.class_name]
        class_stat["total"] += 1
        class_stat[event.direction] += 1

    def _prune_old_tracks(self, current_frame: int) -> None:
        if self.max_track_age <= 0:
            return
        expired = [
            track_id
            for track_id, state in self._tracks.items()
            if current_frame - state.last_frame > self.max_track_age
        ]
        for track_id in expired:
            del self._tracks[track_id]

    def direction_label(self, direction: str) -> str:
        if direction == self.POSITIVE:
            return self.positive_label
        if direction == self.NEGATIVE:
            return self.negative_label
        return direction

    def summary(self) -> dict:
        """Return a JSON-serializable counting summary."""

        return {
            "line_name": self.name,
            "line": {
                "start": self.start.as_int_tuple(),
                "end": self.end.as_int_tuple(),
            },
            "total": self.total_count,
            "directions": {
                self.POSITIVE: {
                    "label": self.positive_label,
                    "count": self.direction_counts[self.POSITIVE],
                },
                self.NEGATIVE: {
                    "label": self.negative_label,
                    "count": self.direction_counts[self.NEGATIVE],
                },
            },
            "by_class": {
                class_name: dict(counts)
                for class_name, counts in sorted(self.class_counts.items())
            },
            "events": [
                {
                    "frame_index": event.frame_index,
                    "timestamp_sec": event.timestamp_sec,
                    "track_id": event.track_id,
                    "class_name": event.class_name,
                    "direction": event.direction,
                    "direction_label": self.direction_label(event.direction),
                    "x": event.x,
                    "y": event.y,
                }
                for event in self.events
            ],
        }
