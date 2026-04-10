"""Pygame rendering code for the solar system simulation."""

import random

import pygame

from bodies import Body, Vector, add_vectors, subtract_vectors
from constants import HEIGHT, MAX_ZOOM, MIN_ZOOM, SCALE, STAR_COUNT, WIDTH, ZOOM_STEP
from solar_system import RenderState


BACKGROUND_COLOR = (6, 10, 22)
TEXT_COLOR = (238, 240, 245)
PANEL_COLOR = (10, 18, 38, 190)
BUTTON_COLOR = (35, 55, 95)
BUTTON_HOVER_COLOR = (55, 80, 130)
BUTTON_BORDER_COLOR = (180, 210, 255)
MAX_RENDER_RADIUS = 2000
MAX_GLOW_RADIUS = 2400
MIN_PICK_RADIUS = 8
MOON_LABEL_ZOOM_THRESHOLD = 5000.0


class Renderer:
    """Draw the solar system while keeping physics logic out of Pygame."""

    def __init__(self) -> None:
        self.screen = pygame.display.set_mode((WIDTH, HEIGHT))
        pygame.display.set_caption("Solar System Simulation")
        self.font = pygame.font.SysFont("consolas", 17)
        self.small_font = pygame.font.SysFont("consolas", 13)
        self.button_font = pygame.font.SysFont("consolas", 18)
        self.center = (WIDTH // 2, HEIGHT // 2)
        self.zoom = 1.0
        self.camera_position = (0.0, 0.0)
        self.is_panning = False
        self.focused_body_name: str | None = None
        self.body_pick_regions: list[tuple[str, tuple[int, int], int]] = []
        self.star_field = self.generate_star_field()
        self.reset_button_rect = pygame.Rect(WIDTH - 170, 20, 150, 38)

    def generate_star_field(self) -> list[tuple[int, int, int, tuple[int, int, int]]]:
        """Create stable background stars once at startup."""
        rng = random.Random(7)
        stars: list[tuple[int, int, int, tuple[int, int, int]]] = []

        for _ in range(STAR_COUNT):
            x = rng.randint(0, WIDTH - 1)
            y = rng.randint(0, HEIGHT - 1)
            radius = rng.randint(1, 2)
            brightness = rng.randint(150, 255)
            stars.append((x, y, radius, (brightness, brightness, brightness)))

        return stars

    def world_to_screen(self, position: Vector) -> tuple[int, int]:
        """Convert world-space meters into screen pixels."""
        pixels_per_meter = SCALE * self.zoom
        relative = subtract_vectors(position, self.camera_position)
        x = int(self.center[0] + relative[0] * pixels_per_meter)
        y = int(self.center[1] - relative[1] * pixels_per_meter)
        return (x, y)

    def screen_to_world(self, screen_position: tuple[int, int]) -> Vector:
        """Convert a screen pixel point back into world coordinates."""
        pixels_per_meter = SCALE * self.zoom
        x = self.camera_position[0] + (screen_position[0] - self.center[0]) / pixels_per_meter
        y = self.camera_position[1] - (screen_position[1] - self.center[1]) / pixels_per_meter
        return (x, y)

    def body_radius_pixels(self, body: Body) -> int:
        """Convert a body's true radius to pixels using real relative scale."""
        scaled_radius = round(body.radius * SCALE * self.zoom)
        return max(1, scaled_radius)

    def visible_body_radius_pixels(self, body: Body) -> int:
        """Return a safe draw radius that avoids pathological huge surfaces."""
        return min(self.body_radius_pixels(body), MAX_RENDER_RADIUS)

    def pick_radius_pixels(self, body: Body) -> int:
        """Return a larger invisible click target than the rendered radius."""
        return max(MIN_PICK_RADIUS, self.visible_body_radius_pixels(body))

    def is_circle_visible(self, center: tuple[int, int], radius: int) -> bool:
        """Return True if a circle overlaps the current screen area."""
        return not (
            center[0] + radius < 0
            or center[0] - radius > WIDTH
            or center[1] + radius < 0
            or center[1] - radius > HEIGHT
        )

    def reset_view(self) -> None:
        """Return the camera to the initial full-system view."""
        self.zoom = 1.0
        self.camera_position = (0.0, 0.0)
        self.focused_body_name = None

    def clear_focus(self) -> None:
        """Stop following a focused body."""
        self.focused_body_name = None

    def focus_body_at_point(self, mouse_position: tuple[int, int]) -> bool:
        """Focus the clicked body if one is under the mouse cursor."""
        for body_name, center, radius in reversed(self.body_pick_regions):
            dx = mouse_position[0] - center[0]
            dy = mouse_position[1] - center[1]
            if dx * dx + dy * dy <= radius * radius:
                self.focused_body_name = body_name
                return True

        return False

    def update_focus_camera(self, render_state: RenderState) -> None:
        """Center the camera on the focused body, if there is one."""
        if self.focused_body_name is None:
            return

        for body in render_state.bodies:
            if body.name == self.focused_body_name:
                self.camera_position = body.position
                return

        self.focused_body_name = None

    def adjust_zoom(self, direction: int, mouse_position: tuple[int, int] | None = None) -> None:
        """Zoom toward the mouse cursor so navigation feels natural."""
        if mouse_position is None:
            mouse_position = self.center

        world_before = self.screen_to_world(mouse_position)
        old_zoom = self.zoom

        if direction > 0:
            self.zoom = min(MAX_ZOOM, self.zoom * ZOOM_STEP)
        elif direction < 0:
            self.zoom = max(MIN_ZOOM, self.zoom / ZOOM_STEP)

        if self.zoom == old_zoom:
            return

        world_after = self.screen_to_world(mouse_position)
        self.camera_position = add_vectors(
            self.camera_position,
            subtract_vectors(world_before, world_after),
        )

    def pan_by_pixels(self, delta_pixels: tuple[int, int]) -> None:
        """Move the camera in response to a mouse drag."""
        self.clear_focus()
        pixels_per_meter = SCALE * self.zoom
        dx_world = -delta_pixels[0] / pixels_per_meter
        dy_world = delta_pixels[1] / pixels_per_meter
        self.camera_position = add_vectors(self.camera_position, (dx_world, dy_world))

    def is_reset_button_clicked(self, mouse_position: tuple[int, int]) -> bool:
        return self.reset_button_rect.collidepoint(mouse_position)

    def draw_stars(self) -> None:
        """Draw the background star field."""
        for x, y, radius, color in self.star_field:
            pygame.draw.circle(self.screen, color, (x, y), radius)

    def draw_trail(self, body: Body) -> None:
        """Draw a body's recent orbit trail."""
        if body.body_type == "moon" and self.focused_body_name not in {body.name, body.parent_name}:
            return

        if len(body.trail) < 2:
            return

        points = [self.world_to_screen(position) for position in body.trail]
        pygame.draw.lines(self.screen, body.color, False, points, 1)

    def draw_sun_glow(self, sun: Body) -> None:
        """Add a soft glow around the Sun for readability."""
        center = self.world_to_screen(sun.position)
        radius = self.visible_body_radius_pixels(sun)
        glow_radius = min(radius * 4, MAX_GLOW_RADIUS)
        if not self.is_circle_visible(center, glow_radius):
            return

        surface = pygame.Surface((glow_radius * 2, glow_radius * 2), pygame.SRCALPHA)

        pygame.draw.circle(
            surface,
            (255, 210, 80, 45),
            (glow_radius, glow_radius),
            glow_radius,
        )
        self.screen.blit(surface, surface.get_rect(center=center))

    def draw_body(self, body: Body) -> None:
        """Draw one body as a simple filled circle."""
        center = self.world_to_screen(body.position)
        radius = self.visible_body_radius_pixels(body)
        if not self.is_circle_visible(center, radius):
            return

        self.body_pick_regions.append((body.name, center, self.pick_radius_pixels(body)))

        pygame.draw.circle(
            self.screen,
            body.color,
            center,
            radius,
        )

    def draw_label(self, body: Body) -> None:
        """Draw a small body label near each planet."""
        if body.body_type == "moon":
            show_moon_label = self.focused_body_name in {body.name, body.parent_name} or self.zoom >= MOON_LABEL_ZOOM_THRESHOLD
            if not show_moon_label:
                return

        body_screen_position = self.world_to_screen(body.position)
        body_radius = self.visible_body_radius_pixels(body)
        if not self.is_circle_visible(body_screen_position, body_radius):
            return

        label_surface = self.small_font.render(body.name, True, TEXT_COLOR)
        offset_x = body_radius + 6
        offset_y = -body_radius - 6
        self.screen.blit(label_surface, (body_screen_position[0] + offset_x, body_screen_position[1] + offset_y))

    def draw_reset_button(self) -> None:
        """Draw the reset-view button."""
        mouse_position = pygame.mouse.get_pos()
        hovered = self.reset_button_rect.collidepoint(mouse_position)
        fill_color = BUTTON_HOVER_COLOR if hovered else BUTTON_COLOR

        pygame.draw.rect(self.screen, fill_color, self.reset_button_rect, border_radius=8)
        pygame.draw.rect(self.screen, BUTTON_BORDER_COLOR, self.reset_button_rect, 2, border_radius=8)

        text_surface = self.button_font.render("Reset View", True, TEXT_COLOR)
        text_rect = text_surface.get_rect(center=self.reset_button_rect.center)
        self.screen.blit(text_surface, text_rect)

    def wrap_text(self, text: str, max_width: int) -> list[str]:
        """Wrap one text line to fit inside the HUD panel."""
        words = text.split()
        if not words:
            return [""]

        wrapped_lines = [words[0]]
        for word in words[1:]:
            candidate = f"{wrapped_lines[-1]} {word}"
            if self.font.size(candidate)[0] <= max_width:
                wrapped_lines[-1] = candidate
            else:
                wrapped_lines.append(word)

        return wrapped_lines

    def draw_hud_panel(self, render_state: RenderState) -> None:
        """Draw the simulation status panel."""
        panel_x = 20
        panel_y = 20
        panel_width = 455
        text_x = panel_x + 12
        text_y = panel_y + 12
        line_spacing = 22
        max_text_width = panel_width - 24

        wrapped_lines: list[str] = []
        if self.focused_body_name is not None:
            wrapped_lines.extend(self.wrap_text(f"Focus: {self.focused_body_name}", max_text_width))
        for line in render_state.hud_lines:
            wrapped_lines.extend(self.wrap_text(line, max_text_width))

        panel_height = 24 + len(wrapped_lines) * line_spacing
        panel_surface = pygame.Surface((panel_width, panel_height), pygame.SRCALPHA)
        panel_surface.fill(PANEL_COLOR)
        self.screen.blit(panel_surface, (panel_x, panel_y))

        for index, line in enumerate(wrapped_lines):
            text_surface = self.font.render(line, True, TEXT_COLOR)
            self.screen.blit(text_surface, (text_x, text_y + index * line_spacing))

    def draw_scene(self, render_state: RenderState) -> None:
        """Draw a full frame of the solar system."""
        self.update_focus_camera(render_state)
        self.body_pick_regions = []
        self.screen.fill(BACKGROUND_COLOR)
        self.draw_stars()

        sun = next(body for body in render_state.bodies if body.name == "Sun")
        self.draw_sun_glow(sun)

        for body in render_state.bodies:
            if body.name != "Sun":
                self.draw_trail(body)

        for body in render_state.bodies:
            self.draw_body(body)

        for body in render_state.bodies:
            self.draw_label(body)

        self.draw_hud_panel(render_state)
        self.draw_reset_button()
        pygame.display.flip()
