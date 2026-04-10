"""Physical constants and display settings for the solar system simulation."""

# Universal gravitational constant (m^3 kg^-1 s^-2)
G = 6.67430e-11

# Astronomical unit in meters
AU = 1.495978707e11

# Sun properties
SUN_MASS = 1.9885e30
SUN_RADIUS = 6.957e8

# One simulation step equals one hour of real time.
TIME_STEP = 3600.0

# Display settings
WIDTH = 1600
HEIGHT = 1000
FPS = 60
SCALE = 1.5e-10

# Visualization tuning
TRAIL_LENGTH = 1400
STAR_COUNT = 260
MIN_ZOOM = 0.18
# The upper zoom is intentionally high so you can inspect individual planets.
MAX_ZOOM = 50000.0
ZOOM_STEP = 1.2
