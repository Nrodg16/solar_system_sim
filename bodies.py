"""Body models and small vector helpers for the solar system simulation."""

from dataclasses import dataclass, field


Vector = tuple[float, float]


def add_vectors(a: Vector, b: Vector) -> Vector:
    """Return the component-wise sum of two vectors."""
    return (a[0] + b[0], a[1] + b[1])


def subtract_vectors(a: Vector, b: Vector) -> Vector:
    """Return vector a - b."""
    return (a[0] - b[0], a[1] - b[1])


def scale_vector(vector: Vector, scalar: float) -> Vector:
    """Return a scaled copy of the vector."""
    return (vector[0] * scalar, vector[1] * scalar)


def magnitude(vector: Vector) -> float:
    """Return the Euclidean length of a vector."""
    return (vector[0] ** 2 + vector[1] ** 2) ** 0.5


def normalize_vector(vector: Vector) -> Vector:
    """Return a unit vector, or zero if the input length is zero."""
    length = magnitude(vector)
    if length == 0:
        return (0.0, 0.0)
    return (vector[0] / length, vector[1] / length)


def perpendicular_vector(vector: Vector) -> Vector:
    """Rotate a vector 90 degrees counterclockwise."""
    return (-vector[1], vector[0])


@dataclass
class Body:
    """A simple 2D celestial body stored fully in SI units."""

    name: str
    mass: float
    radius: float
    color: tuple[int, int, int]
    position: Vector
    velocity: Vector
    body_type: str = "planet"
    parent_name: str | None = None
    trail: list[Vector] = field(default_factory=list)
