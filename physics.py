"""Physics-only helpers for the solar system simulation.

This module contains no Pygame code. It performs the gravitational math and
advances the bodies using a velocity Verlet integrator, which is a good fit
for orbital motion because it is noticeably more stable than basic Euler.
"""

from bodies import Body, Vector, add_vectors, magnitude, scale_vector, subtract_vectors
from constants import G


def gravitational_acceleration(body_position: Vector, source_body: Body) -> Vector:
    """Return the acceleration caused by one gravitating source body."""
    offset = subtract_vectors(body_position, source_body.position)
    distance = magnitude(offset)

    if distance == 0:
        return (0.0, 0.0)

    scale = -G * source_body.mass / (distance ** 3)
    return scale_vector(offset, scale)


def compute_accelerations(bodies: list[Body]) -> list[Vector]:
    """Return the total acceleration for each body from every other body."""
    accelerations: list[Vector] = []

    for index, body in enumerate(bodies):
        total_acceleration = (0.0, 0.0)
        for other_index, other_body in enumerate(bodies):
            if index == other_index:
                continue
            total_acceleration = add_vectors(
                total_acceleration,
                gravitational_acceleration(body.position, other_body),
            )
        accelerations.append(total_acceleration)

    return accelerations


def compute_accelerations_from_sources(target_bodies: list[Body], source_bodies: list[Body]) -> list[Vector]:
    """Return acceleration on each target from a separate source list."""
    accelerations: list[Vector] = []

    for target_body in target_bodies:
        total_acceleration = (0.0, 0.0)
        for source_body in source_bodies:
            if target_body is source_body:
                continue
            total_acceleration = add_vectors(
                total_acceleration,
                gravitational_acceleration(target_body.position, source_body),
            )
        accelerations.append(total_acceleration)

    return accelerations


def velocity_verlet_step(bodies: list[Body], time_step: float) -> None:
    """Advance every body by one time step using velocity Verlet.

    The method works in two passes:
    1. update positions using the current accelerations
    2. recompute accelerations and then update velocities
    """
    current_accelerations = compute_accelerations(bodies)

    for body, acceleration in zip(bodies, current_accelerations, strict=True):
        body.position = add_vectors(
            body.position,
            add_vectors(
                scale_vector(body.velocity, time_step),
                scale_vector(acceleration, 0.5 * time_step * time_step),
            ),
        )

    next_accelerations = compute_accelerations(bodies)

    for body, current_acceleration, next_acceleration in zip(
        bodies,
        current_accelerations,
        next_accelerations,
        strict=True,
    ):
        average_acceleration = scale_vector(
            add_vectors(current_acceleration, next_acceleration),
            0.5,
        )
        body.velocity = add_vectors(body.velocity, scale_vector(average_acceleration, time_step))


def velocity_verlet_step_hierarchical(
    primary_bodies: list[Body],
    secondary_bodies: list[Body],
    time_step: float,
) -> None:
    """Advance a mixed system with a faster hierarchical approximation.

    Primary bodies are integrated in a full mutual N-body solve. Secondary
    bodies are then integrated under the gravity of the primary set only.

    This keeps the major bodies and major moons dynamically coupled while
    allowing hundreds of small irregular moons to remain affordable in a
    student-friendly real-time simulation.
    """
    current_primary_accelerations = compute_accelerations(primary_bodies)
    current_secondary_accelerations = compute_accelerations_from_sources(secondary_bodies, primary_bodies)

    for body, acceleration in zip(primary_bodies, current_primary_accelerations, strict=True):
        body.position = add_vectors(
            body.position,
            add_vectors(
                scale_vector(body.velocity, time_step),
                scale_vector(acceleration, 0.5 * time_step * time_step),
            ),
        )

    for body, acceleration in zip(secondary_bodies, current_secondary_accelerations, strict=True):
        body.position = add_vectors(
            body.position,
            add_vectors(
                scale_vector(body.velocity, time_step),
                scale_vector(acceleration, 0.5 * time_step * time_step),
            ),
        )

    next_primary_accelerations = compute_accelerations(primary_bodies)
    next_secondary_accelerations = compute_accelerations_from_sources(secondary_bodies, primary_bodies)

    for body, current_acceleration, next_acceleration in zip(
        primary_bodies,
        current_primary_accelerations,
        next_primary_accelerations,
        strict=True,
    ):
        average_acceleration = scale_vector(
            add_vectors(current_acceleration, next_acceleration),
            0.5,
        )
        body.velocity = add_vectors(body.velocity, scale_vector(average_acceleration, time_step))

    for body, current_acceleration, next_acceleration in zip(
        secondary_bodies,
        current_secondary_accelerations,
        next_secondary_accelerations,
        strict=True,
    ):
        average_acceleration = scale_vector(
            add_vectors(current_acceleration, next_acceleration),
            0.5,
        )
        body.velocity = add_vectors(body.velocity, scale_vector(average_acceleration, time_step))
