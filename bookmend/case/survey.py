"""Survey and workshop material vocabulary used by the repair bench."""

import json
from dataclasses import dataclass
from pathlib import Path


RESERVE_UM = {"easy": 100, "normal": 200, "firm": 250}
SAMPLES = Path(__file__).resolve().parents[2] / "samples"


@dataclass(frozen=True)
class Loss:
    key: str
    leaf: str
    start: int
    end: int
    depth: int

    def validate(self, height: int) -> None:
        if not 0 <= self.start < self.end <= height:
            raise ValueError("Loss must have positive length within the spine.")
        if not 1 <= self.depth <= 30:
            raise ValueError("Missing depth must be 1–30 mm.")


@dataclass(frozen=True)
class Reading:
    """One spine interval measured twice.

    ``start``/``end`` are straight-rule positions along the axis, partitioning
    the spine head to tail.  ``tape_mm`` is the same interval measured with a
    soft tape laid on the arched back.  When the back opens flat the two
    coincide, so an unset ``tape_mm`` falls back to the axis length.
    """

    start: int
    end: int
    before_um: int
    trial_um: int
    tape_mm: int | None = None

    @property
    def axis_mm(self) -> int:
        return self.end - self.start

    @property
    def contact_mm(self) -> int:
        return self.axis_mm if self.tape_mm is None else self.tape_mm

    def validate(self) -> None:
        if not all(0 <= gap <= 5000 for gap in (self.before_um, self.trial_um)):
            raise ValueError("Clearance readings must be 0–5000 µm.")
        if self.tape_mm is not None and (type(self.tape_mm) is not int or not 1 <= self.tape_mm <= 5000):
            raise ValueError("Each interval needs a soft-tape length of 1–5000 mm.")


@dataclass(frozen=True)
class Material:
    key: str
    label: str
    role: str
    grain: str
    gauge_um: int
    long_mm: int
    cross_mm: int
    rating: str
    reversible: bool


@dataclass(frozen=True)
class Survey:
    name: str
    height: int
    saddle: int
    readings: tuple[Reading, ...]
    losses: tuple[Loss, ...]

    def validate(self) -> None:
        if not 20 <= self.height <= 400 or not 1 <= self.saddle <= 60:
            raise ValueError("Spine or saddle size is outside the bench range.")
        cursor = 0
        for reading in self.readings:
            reading.validate()
            if reading.start != cursor or not cursor < reading.end <= self.height:
                raise ValueError("Readings must partition the spine from head to tail.")
            cursor = reading.end
        if cursor != self.height:
            raise ValueError("Readings must cover the entire spine.")
        if len({loss.key for loss in self.losses}) != len(self.losses):
            raise ValueError("Loss keys must be unique.")
        for loss in self.losses:
            loss.validate(self.height)

    def reading_at(self, mm: float) -> Reading:
        """Return the survey interval that contains the axis position ``mm``."""
        for reading in self.readings:
            if reading.start <= mm < reading.end:
                return reading
        return self.readings[-1]

    def contact_position(self, mm: float) -> float:
        """Fabric length from the head to the axis position ``mm``.

        Each interval contributes ``contact_mm * distance / axis_mm``, so
        measurements made on the arched back are not rescaled by the whole
        volume at once.
        """
        if not 0 <= mm <= self.height:
            raise ValueError("Spine positions must lie between head and tail.")
        length = 0.0
        for reading in self.readings:
            if mm <= reading.start:
                break
            span = min(mm, reading.end) - reading.start
            length += span * reading.contact_mm / reading.axis_mm
        return length

    def contact_to_axis(self, mm: float) -> float:
        """Inverse of :meth:`contact_position`, interval by interval."""
        if not 0 <= mm <= self.contact_position(self.height):
            raise ValueError("The measured length lies outside the spine.")
        remaining = mm
        for reading in self.readings:
            if remaining <= reading.contact_mm:
                return reading.start + remaining * reading.axis_mm / reading.contact_mm
            remaining -= reading.contact_mm
        return float(self.height)

    def contact_span(self, start: float, end: float) -> float:
        """Fabric length between two axis positions, summed interval by interval."""
        return self.contact_position(end) - self.contact_position(start)


def _read(name: str) -> object:
    return json.loads((SAMPLES / name).read_text(encoding="utf-8"))


def load_bench() -> tuple[dict[str, Material], tuple[Survey, ...]]:
    catalog = {row["key"]: Material(**row) for row in _read("materials.json")}
    surveys = []
    for row in _read("surveys.json"):
        survey = Survey(
            name=row["name"],
            height=row["height"],
            saddle=row["saddle"],
            readings=tuple(Reading(**reading) for reading in row["readings"]),
            losses=tuple(Loss(**loss) for loss in row["losses"]),
        )
        survey.validate()
        surveys.append(survey)
    return catalog, tuple(surveys)
