"""Entry point for the solar system simulation."""

import pygame

from constants import FPS
from renderer import Renderer
from solar_system import SolarSystemSimulation


def main() -> None:
    """Run the simulation loop."""
    pygame.init()

    renderer = Renderer()
    simulation = SolarSystemSimulation()
    clock = pygame.time.Clock()

    paused = False
    last_pan_mouse_position: tuple[int, int] | None = None
    running = True

    while running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_SPACE:
                    paused = not paused
                elif event.key == pygame.K_r:
                    simulation.reset()
                    paused = False
                    renderer.reset_view()
                elif event.key == pygame.K_UP:
                    simulation.increase_speed()
                elif event.key == pygame.K_DOWN:
                    simulation.decrease_speed()
            elif event.type == pygame.MOUSEWHEEL:
                renderer.adjust_zoom(event.y, pygame.mouse.get_pos())
            elif event.type == pygame.MOUSEBUTTONDOWN:
                if event.button == 1 and renderer.is_reset_button_clicked(event.pos):
                    renderer.reset_view()
                elif event.button == 1 and renderer.focus_body_at_point(event.pos):
                    renderer.is_panning = False
                    last_pan_mouse_position = None
                elif event.button == 1:
                    renderer.clear_focus()
                    renderer.is_panning = True
                    last_pan_mouse_position = event.pos
                elif event.button == 4:
                    renderer.adjust_zoom(1, event.pos)
                elif event.button == 5:
                    renderer.adjust_zoom(-1, event.pos)
            elif event.type == pygame.MOUSEBUTTONUP:
                if event.button == 1:
                    renderer.is_panning = False
                    last_pan_mouse_position = None
            elif event.type == pygame.MOUSEMOTION:
                if renderer.is_panning and last_pan_mouse_position is not None:
                    delta_pixels = (
                        event.pos[0] - last_pan_mouse_position[0],
                        event.pos[1] - last_pan_mouse_position[1],
                    )
                    renderer.pan_by_pixels(delta_pixels)
                    last_pan_mouse_position = event.pos

        if not paused:
            simulation.advance_frame()

        renderer.draw_scene(simulation.build_render_state(paused))
        clock.tick(FPS)

    pygame.quit()


if __name__ == "__main__":
    main()
