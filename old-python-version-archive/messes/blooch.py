import os
import math
import random
import pygame
import core

# --------------------
# mess metadata
# --------------------
name = "Blooch."
description = "dodge the giant bouncing blob"
accent_color = (245, 75, 215)
weight = 12.5

# --------------------
# modular asset loading
# --------------------
blooch_img = None
blooch_base_w = 260
blooch_base_h = 672
blooch_path = os.path.join(core.res_dir, "messes", "blooch.png")
if not os.path.exists(blooch_path):
    blooch_path = os.path.join(core.res_dir, "blooch.png")

if os.path.exists(blooch_path):
    raw_blooch = pygame.image.load(blooch_path)
    b_surf = pygame.Surface(raw_blooch.get_size(), pygame.SRCALPHA)
    b_surf.blit(raw_blooch, (0, 0))
    # massive crisp blooch sprite preserving original aspect ratio
    raw_w, raw_h = raw_blooch.get_size()
    aspect = raw_h / max(1, raw_w)
    blooch_base_w = 260
    blooch_base_h = int(blooch_base_w * aspect)
    blooch_img = pygame.transform.scale(b_surf, (blooch_base_w, blooch_base_h))

# --------------------
# blooch state
# --------------------
blooch_data = {
    "active": False,
    "x": 960.0,
    "y": 540.0,
    "radius_x": 130.0,
    "radius_y": 320.0,
    "pulse_timer": 0.0
}

# --------------------
# round initialization
# --------------------
def init_round(space, active_players):
    blooch_data["active"] = True
    # random starting position across the arena avoiding outer border
    blooch_data["x"] = random.uniform(420.0, 1500.0)
    blooch_data["y"] = random.uniform(320.0, 760.0)
    blooch_data["radius_x"] = 130.0
    blooch_data["radius_y"] = 320.0
    blooch_data["pulse_timer"] = 0.0

# --------------------
# spawn avoid zones
# --------------------
def get_spawn_avoid_zones():
    if not blooch_data["active"]:
        return []
    return [{
        "x": blooch_data["x"],
        "y": blooch_data["y"],
        "radius_x": blooch_data["radius_x"] + 110.0,
        "radius_y": blooch_data["radius_y"] + 90.0
    }]

# --------------------
# bot ai steering avoidance
# --------------------
def get_ai_hazards():
    if not blooch_data["active"]:
        return []
    return [{
        "type": "point",
        "pos": (blooch_data["x"], blooch_data["y"]),
        "radius": max(blooch_data["radius_x"], blooch_data["radius_y"]) + 140.0,
        "weight": 4.5,
        "danger_level": 1.6
    }]

# --------------------
# mess update and touch instakill
# --------------------
def update(dt, player_bodies, player_kill=None, **kwargs):
    if not blooch_data["active"]:
        return

    blooch_data["pulse_timer"] += dt

    bx = blooch_data["x"]
    by = blooch_data["y"]
    rx = blooch_data["radius_x"]
    ry = blooch_data["radius_y"]

    # instakill whoever touches massive blooch
    for p in player_bodies:
        if not p.get("alive"):
            continue
        body = p["body"]
        pr = p["radius"]

        # normalized elliptical hitbox collision check
        norm_x = (body.position.x - bx) / (rx + pr)
        norm_y = (body.position.y - by) / (ry + pr)
        if (norm_x * norm_x + norm_y * norm_y) <= 1.0:
            if callable(player_kill):
                player_kill(p, how="by Blooch")
            else:
                p["alive"] = False

# --------------------
# entity rendering
# --------------------
def render_entities(surf):
    if not blooch_data["active"] or not blooch_img:
        return

    bx = int(blooch_data["x"])
    by = int(blooch_data["y"])

    pw = blooch_base_w
    ph = blooch_base_h

    # massive dark ground shadow under blooch base
    shadow_w = int(pw * 1.08)
    shadow_h = 64
    shadow = pygame.Surface((shadow_w, shadow_h), pygame.SRCALPHA)
    pygame.draw.ellipse(shadow, (10, 10, 14, 150), (0, 0, shadow_w, shadow_h))
    surf.blit(shadow, (bx - shadow_w // 2, by + ph // 2 - 24))

    # render blooch sprite centered without scale animation
    surf.blit(blooch_img, blooch_img.get_rect(center=(bx, by)))
