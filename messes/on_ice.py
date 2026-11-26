import pygame
import core

# --------------------
# mess metadata
# --------------------
name = "On Ice!"
description = "zero friction slippery floor"
accent_color = (65, 195, 255)
weight = 12.5

# --------------------
# slippery ice physics multipliers
# --------------------
damping = 0.95
traction = 0.985
player_friction = 0.02
counter_boost = 1.0
force_mult = 1.15
shove_mult = 1.35

# --------------------
# ice background blue tint
# --------------------
def render_background_overlay(surf):
    overlay = pygame.Surface((core.canvas_width, core.canvas_height), pygame.SRCALPHA)
    overlay.fill((30, 110, 225, 65))
    surf.blit(overlay, (0, 0))
