"""Validated problem data and strict, comment-independent legacy input parsing."""
from dataclasses import dataclass
from decimal import Decimal
from functools import cached_property
from pathlib import Path
import math


def number(value: float, name: str, *, allow_zero: bool = False) -> None:
    if not math.isfinite(value) or (value < 0 if allow_zero else value <= 0):
        raise ValueError(f"{name} must be finite and {'nonnegative' if allow_zero else 'positive'}")


@dataclass(frozen=True)
class Package:
    id: int
    x: float
    y: float
    weight: float
    priority: int


@dataclass(frozen=True)
class Problem:
    width: float
    height: float
    capacities: tuple[float, ...]
    packages: tuple[Package, ...]

    def __post_init__(self) -> None:
        number(self.width, "GRID_SIZE_X")
        number(self.height, "GRID_SIZE_Y")
        if not self.capacities:
            raise ValueError("At least one vehicle is required")
        for capacity in self.capacities:
            number(capacity, "Vehicle capacity")
        ids = set()
        for p in self.packages:
            if type(p.id) is not int or p.id <= 0 or p.id in ids:
                raise ValueError(f"Package ID must be a unique positive integer: {p.id}")
            ids.add(p.id)
            number(p.x, f"Package {p.id} x", allow_zero=True)
            number(p.y, f"Package {p.id} y", allow_zero=True)
            number(p.weight, f"Package {p.id} weight")
            if p.x > self.width or p.y > self.height:
                raise ValueError(f"Package {p.id} is outside the declared grid")
            if type(p.priority) is not int or not 1 <= p.priority <= 5:
                raise ValueError(f"Package {p.id} priority must be an integer from 1 to 5")

    @property
    def by_id(self) -> dict[int, Package]:
        return {p.id: p for p in self.packages}

    @cached_property
    def weight_units(self) -> tuple[tuple[int, ...], dict[int, int], int]:
        """Express decimal weights and capacities in a common exact integer unit."""
        capacities = [Decimal(str(value)).as_integer_ratio() for value in self.capacities]
        weights = {p.id: Decimal(str(p.weight)).as_integer_ratio() for p in self.packages}
        unit = math.lcm(*(denominator for _, denominator in (*capacities, *weights.values())))
        return (tuple(numerator * (unit // denominator) for numerator, denominator in capacities),
                {pid: numerator * (unit // denominator)
                 for pid, (numerator, denominator) in weights.items()},
                unit)

    def diagnostics(self) -> list[str]:
        capacities, weights, _ = self.weight_units
        messages = []
        if sum(weights.values()) > sum(capacities):
            messages.append("Total package weight exceeds total fleet capacity: full delivery is impossible.")
        largest_capacity = max(capacities)
        too_heavy = [pid for pid, weight in weights.items() if weight > largest_capacity]
        if too_heavy:
            messages.append(f"Packages exceeding every vehicle capacity: {too_heavy}.")
        return messages


def parse_config(text: str) -> Problem:
    records = [(n, line.split("#", 1)[0].strip())
               for n, line in enumerate(text.lstrip("\ufeff").splitlines(), 1)]
    records = [(n, s) for n, s in records if s]
    cursor = 0

    def take() -> tuple[int, str]:
        nonlocal cursor
        if cursor >= len(records):
            raise ValueError("Unexpected end of configuration")
        result = records[cursor]
        cursor += 1
        return result

    def field(name: str, convert):
        n, line = take()
        key, separator, value = line.partition(":")
        if not separator or key.strip() != name:
            raise ValueError(f"Line {n}: expected {name}: value")
        try:
            return convert(value.strip())
        except ValueError as exc:
            raise ValueError(f"Line {n}: invalid {name}") from exc

    width = field("GRID_SIZE_X", float)
    height = field("GRID_SIZE_Y", float)
    count = field("NUM_VEHICLES", int)
    if count <= 0:
        raise ValueError("NUM_VEHICLES must be positive")
    capacities = []
    for _ in range(count):
        n, line = take()
        try:
            capacities.append(float(line))
        except ValueError as exc:
            raise ValueError(f"Line {n}: expected one vehicle capacity") from exc
    count = field("NUM_PACKAGES", int)
    if count < 0:
        raise ValueError("NUM_PACKAGES must be nonnegative")
    packages = []
    for _ in range(count):
        n, line = take()
        values = line.split()
        if len(values) != 5:
            raise ValueError(f"Line {n}: expected ID X Y WEIGHT PRIORITY")
        try:
            packages.append(Package(int(values[0]), float(values[1]), float(values[2]),
                                    float(values[3]), int(values[4])))
        except ValueError as exc:
            raise ValueError(f"Line {n}: invalid package record") from exc
    if cursor != len(records):
        raise ValueError(f"Line {records[cursor][0]}: unexpected extra data")
    return Problem(width, height, tuple(capacities), tuple(packages))


def load_config(path: str | Path) -> Problem:
    return parse_config(Path(path).read_text(encoding="utf-8-sig"))
