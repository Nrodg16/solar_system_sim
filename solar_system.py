"""Simulation setup and state management for the solar system model."""

from dataclasses import dataclass
import math

from bodies import Body, Vector, add_vectors, perpendicular_vector, scale_vector
from constants import SUN_MASS, SUN_RADIUS, TIME_STEP, TRAIL_LENGTH
from moon_catalog import load_planetary_moon_catalog
from physics import velocity_verlet_step_hierarchical


@dataclass(frozen=True)
class PlanetSpec:
    """Reference data used to build one planet at startup."""

    name: str
    mass: float
    radius: float
    orbital_radius: float
    color: tuple[int, int, int]
    phase_degrees: float


@dataclass(frozen=True)
class MoonSpec:
    """Reference data used to build one moon around a parent planet."""

    name: str
    parent_name: str
    mass: float
    radius: float
    orbital_radius: float
    color: tuple[int, int, int]
    phase_degrees: float
    is_retrograde: bool = False


@dataclass
class RenderState:
    """Everything the renderer needs for one frame."""

    bodies: list[Body]
    hud_lines: list[str]
    paused: bool


# The masses, radii, and orbital distances are based on NASA/NSSDC planetary
# fact-sheet values. The initial phases are chosen simply to spread the planets
# around the Sun so the scene is easier to read.
PLANET_SPECS = [
    PlanetSpec("Mercury", 3.3011e23, 2.4397e6, 5.7909227e10, (180, 170, 160), 25.0),
    PlanetSpec("Venus", 4.8675e24, 6.0518e6, 1.08209475e11, (214, 170, 110), 90.0),
    PlanetSpec("Earth", 5.97217e24, 6.3710e6, 1.495978707e11, (80, 150, 255), 150.0),
    PlanetSpec("Mars", 6.4171e23, 3.3895e6, 2.27943824e11, (210, 110, 85), 220.0),
    PlanetSpec("Jupiter", 1.8982e27, 6.9911e7, 7.785472e11, (215, 180, 130), 300.0),
    PlanetSpec("Saturn", 5.6834e26, 5.8232e7, 1.433529e12, (220, 200, 140), 20.0),
    PlanetSpec("Uranus", 8.6810e25, 2.5362e7, 2.872463e12, (150, 220, 220), 120.0),
    PlanetSpec("Neptune", 1.02413e26, 2.4622e7, 4.49506e12, (95, 125, 255), 250.0),
]

MAJOR_MOON_MASS_THRESHOLD_KG = 1.0e20
OUTER_PLANET_MAJOR_MOONS = {
    "Jupiter": {"Io", "Europa", "Ganymede", "Callisto"},
    "Saturn": {"Mimas", "Enceladus", "Tethys", "Dione", "Rhea", "Titan", "Hyperion", "Iapetus"},
    "Uranus": {"Miranda", "Ariel", "Umbriel", "Titania", "Oberon"},
    "Neptune": {"Triton", "Proteus", "Nereid"},
}


def circular_orbit_velocity(central_mass: float, orbital_radius: float) -> float:
    """Return the speed for a circular orbit at the given radius."""
    from constants import G

    return math.sqrt(G * central_mass / orbital_radius)


def create_planet(spec: PlanetSpec) -> Body:
    """Create one planet in an approximate circular heliocentric orbit."""
    angle = math.radians(spec.phase_degrees)
    position = (
        spec.orbital_radius * math.cos(angle),
        spec.orbital_radius * math.sin(angle),
    )

    orbital_speed = circular_orbit_velocity(SUN_MASS + spec.mass, spec.orbital_radius)
    velocity_direction = perpendicular_vector(position)
    velocity_length = (velocity_direction[0] ** 2 + velocity_direction[1] ** 2) ** 0.5
    velocity = (
        velocity_direction[0] * orbital_speed / velocity_length,
        velocity_direction[1] * orbital_speed / velocity_length,
    )

    return Body(
        name=spec.name,
        mass=spec.mass,
        radius=spec.radius,
        color=spec.color,
        position=position,
        velocity=velocity,
        body_type="planet",
    )


def make_moon_color(parent_color: tuple[int, int, int], moon_name: str) -> tuple[int, int, int]:
    """Generate a readable moon color related to its parent planet."""
    seed = sum(ord(character) for character in moon_name)
    multiplier = 0.78 + (seed % 35) / 100.0
    return tuple(max(110, min(255, round(channel * multiplier))) for channel in parent_color)


def include_moon_in_simulation(parent_name: str, moon_name: str) -> bool:
    """Return True if a moon should be included in this reduced catalog.

    Inner-planet moons are kept in full:
    - Earth: Moon
    - Mars: Phobos, Deimos

    For the outer planets, we intentionally keep only the most commonly cited
    major moons so the simulation stays readable and lighter-weight.
    """
    if parent_name in {"Earth", "Mars"}:
        return True

    return moon_name in OUTER_PLANET_MAJOR_MOONS.get(parent_name, set())


def load_all_moon_specs(planets_by_name: dict[str, Body]) -> list[MoonSpec]:
    """Build moon specs from the local JPL moon catalog."""
    moon_specs: list[MoonSpec] = []
    for moon_data in load_planetary_moon_catalog():
        parent_name = moon_data["parent_name"]
        if parent_name not in planets_by_name:
            continue
        moon_name = str(moon_data["name"])
        if not include_moon_in_simulation(str(parent_name), moon_name):
            continue

        parent_color = planets_by_name[parent_name].color
        moon_specs.append(
            MoonSpec(
                name=moon_name,
                parent_name=str(parent_name),
                mass=float(moon_data["mass_kg"]),
                radius=float(moon_data["radius_m"]),
                orbital_radius=float(moon_data["orbital_radius_m"]),
                color=make_moon_color(parent_color, moon_name),
                phase_degrees=float(moon_data["phase_degrees"]),
                is_retrograde=bool(moon_data["is_retrograde"]),
            )
        )

    return moon_specs


def create_moon(spec: MoonSpec, parent_body: Body) -> Body:
    """Create one moon in an approximate circular orbit around its parent."""
    angle = math.radians(spec.phase_degrees)
    relative_position = (
        spec.orbital_radius * math.cos(angle),
        spec.orbital_radius * math.sin(angle),
    )
    position = add_vectors(parent_body.position, relative_position)

    orbital_speed = circular_orbit_velocity(parent_body.mass + spec.mass, spec.orbital_radius)
    velocity_direction = perpendicular_vector(relative_position)
    velocity_length = (velocity_direction[0] ** 2 + velocity_direction[1] ** 2) ** 0.5
    direction_sign = -1.0 if spec.is_retrograde else 1.0
    relative_velocity = (
        velocity_direction[0] * orbital_speed * direction_sign / velocity_length,
        velocity_direction[1] * orbital_speed * direction_sign / velocity_length,
    )
    velocity = add_vectors(parent_body.velocity, relative_velocity)

    return Body(
        name=spec.name,
        mass=spec.mass,
        radius=spec.radius,
        color=spec.color,
        position=position,
        velocity=velocity,
        body_type="moon",
        parent_name=spec.parent_name,
    )


def create_solar_system_bodies() -> list[Body]:
    """Create the Sun, planets, and selected inner-planet moons."""
    planets = [create_planet(spec) for spec in PLANET_SPECS]
    planets_by_name = {planet.name: planet for planet in planets}
    moon_specs = load_all_moon_specs(planets_by_name)
    moons = [create_moon(spec, planets_by_name[spec.parent_name]) for spec in moon_specs]

    orbiting_bodies = [*planets, *moons]
    total_planet_momentum = (0.0, 0.0)
    total_planet_mass_position = (0.0, 0.0)
    for body in orbiting_bodies:
        total_planet_momentum = add_vectors(
            total_planet_momentum,
            scale_vector(body.velocity, body.mass),
        )
        total_planet_mass_position = add_vectors(
            total_planet_mass_position,
            scale_vector(body.position, body.mass),
        )

    sun = Body(
        name="Sun",
        mass=SUN_MASS,
        radius=SUN_RADIUS,
        color=(255, 220, 90),
        # Offset the Sun very slightly so the center of mass starts near the origin.
        position=scale_vector(total_planet_mass_position, -1.0 / SUN_MASS),
        velocity=scale_vector(total_planet_momentum, -1.0 / SUN_MASS),
        body_type="star",
    )

    return [sun, *planets, *moons]


class SolarSystemSimulation:
    """Own the simulation state and keep main.py lightweight."""

    def __init__(self) -> None:
        self.base_time_step = TIME_STEP
        self.speed_levels = [
            1.0 / 64.0,
            1.0 / 32.0,
            1.0 / 16.0,
            1.0 / 8.0,
            1.0 / 4.0,
            1.0 / 2.0,
            1.0,
            2.0,
            4.0,
            8.0,
            16.0,
            32.0,
            48.0,
            72.0,
        ]
        self.speed_index = self.speed_levels.index(4.0)
        self.speed_multiplier = self.speed_levels[self.speed_index]
        self.step_accumulator = 0.0
        self.reset()

    def reset(self) -> None:
        """Reset the system to its initial heliocentric configuration."""
        self.bodies = create_solar_system_bodies()
        self.simulation_time = 0.0
        self.step_accumulator = 0.0

    def step(self) -> None:
        """Advance the full N-body system by one physics step."""
        primary_bodies = [
            body
            for body in self.bodies
            if body.body_type != "moon" or body.mass >= MAJOR_MOON_MASS_THRESHOLD_KG
        ]
        primary_body_ids = {id(body) for body in primary_bodies}
        secondary_bodies = [body for body in self.bodies if id(body) not in primary_body_ids]

        velocity_verlet_step_hierarchical(primary_bodies, secondary_bodies, self.base_time_step)
        self.simulation_time += self.base_time_step

        for body in self.bodies:
            if body.name == "Sun":
                continue
            body.trail.append(body.position)
            if body.body_type == "planet":
                trail_limit = TRAIL_LENGTH
            elif body.mass >= MAJOR_MOON_MASS_THRESHOLD_KG:
                trail_limit = min(900, TRAIL_LENGTH)
            else:
                trail_limit = 0

            if len(body.trail) > trail_limit:
                body.trail.pop(0)

    def advance_frame(self) -> None:
        """Advance the simulation by the selected speed for one rendered frame."""
        self.step_accumulator += self.speed_multiplier
        while self.step_accumulator >= 1.0:
            self.step()
            self.step_accumulator -= 1.0

    def increase_speed(self) -> None:
        self.speed_index = min(len(self.speed_levels) - 1, self.speed_index + 1)
        self.speed_multiplier = self.speed_levels[self.speed_index]

    def decrease_speed(self) -> None:
        self.speed_index = max(0, self.speed_index - 1)
        self.speed_multiplier = self.speed_levels[self.speed_index]

    def speed_label(self) -> str:
        """Return a user-friendly speed string."""
        if self.speed_multiplier >= 1.0:
            return f"{self.speed_multiplier:.0f}x"

        denominator = round(1.0 / self.speed_multiplier)
        return f"1/{denominator}x"

    def elapsed_days(self) -> float:
        return self.simulation_time / 86400.0

    def elapsed_years(self) -> float:
        return self.elapsed_days() / 365.25

    def build_render_state(self, paused: bool) -> RenderState:
        """Return the draw-ready view of the current simulation state."""
        moon_count = sum(1 for body in self.bodies if body.body_type == "moon")
        hud_lines = [
            "Mode: Solar System",
            f"Sim Time: {self.elapsed_days():.1f} days ({self.elapsed_years():.2f} years)",
            f"Physics Step: {self.base_time_step / 3600:.0f} hour(s)",
            f"Speed: {self.speed_label()}",
            f"System: Sun + 8 planets + {moon_count} selected moons",
            "Mercury and Venus have no known natural moons",
            "Outer planets currently show major moons only",
            "Controls: SPACE pause | R reset | UP/DOWN speed",
            "Mouse: wheel zoom | left drag pan | Reset View button",
            "Note: rendered sizes and spacing now follow the real relative scale",
        ]

        if paused:
            hud_lines.append("Status: Paused")

        return RenderState(
            bodies=self.bodies,
            hud_lines=hud_lines,
            paused=paused,
        )
