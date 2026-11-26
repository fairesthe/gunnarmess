import os
import math
import random
import pygame
import core

# --------------------
# mess metadata
# --------------------
name = "Saws everywhere!"
description = "deadly saws patrol the arena bouncing off walls"
accent_color = (255, 45, 45)
weight = 12.0

# --------------------
# modular asset loading
# --------------------
saw_img = None
saw_path = os.path.join(core.res_dir, "minigames", "giant_food_mess", "sawblade.png")
if not os.path.exists(saw_path):
    saw_path = os.path.join(core.res_dir, "minigames", "sliced", "sawblade.png")

if os.path.exists(saw_path):
    raw_saw = pygame.image.load(saw_path)
    saw_img = pygame.transform.scale(raw_saw, (74, 74))

# --------------------
# saws hazard state
# --------------------
saws_data = {
    "active": False,
    "saws": [],
    "spin_angle": 0.0
}

# --------------------
# round initialization
# --------------------
def init_round(space, active_players):
    saws_data["active"] = True
    saws_data["saws"].clear()
    saws_data["spin_angle"] = 0.0

    cw = core.canvas_width
    ch = core.canvas_height

    # spawn 4 bouncing saws around corners/edges
    spawn_zones = [
        (260.0, 220.0),
        (cw - 260.0, 220.0),
        (260.0, ch - 220.0),
        (cw - 260.0, ch - 220.0)
    ]

    for sx, sy in spawn_zones:
        ang = random.uniform(0, math.pi * 2)
        spd = random.uniform(220.0, 310.0)
        saws_data["saws"].append({
            "x": sx,
            "y": sy,
            "vx": math.cos(ang) * spd,
            "vy": math.sin(ang) * spd,
            "radius": 34.0
        })

def cleanup(space=None):
    saws_data["saws"].clear()
    saws_data["active"] = False

# --------------------
# bot ai hazard steering
# --------------------
def get_ai_hazards():
    if not saws_data["active"]:
        return []
    hazards = []
    for s in saws_data["saws"]:
        hazards.append({
            "type": "point",
            "pos": (s["x"], s["y"]),
            "radius": s["radius"] + 120.0,
            "weight": 3.8,
            "danger_level": 1.4
        })
    return hazards

# --------------------
# mess update and touch instakill
# --------------------
def update(dt, player_bodies, player_kill=None, **kwargs):
    if not saws_data["active"]:
        return

    saws_data["spin_angle"] -= dt * 760.0

    cw = core.canvas_width
    ch = core.canvas_height
    min_x = 60.0
    max_x = cw - 60.0
    min_y = 60.0
    max_y = ch - 60.0

    for s in saws_data["saws"]:
        s["x"] += s["vx"] * dt
        s["y"] += s["vy"] * dt

        # bounce off stage boundaries
        if s["x"] <= min_x:
            s["x"] = min_x
            s["vx"] = abs(s["vx"])
        elif s["x"] >= max_x:
            s["x"] = max_x
            s["vx"] = -abs(s["vx"])

        if s["y"] <= min_y:
            s["y"] = min_y
            s["vy"] = abs(s["vy"])
        elif s["y"] >= max_y:
            s["y"] = max_y
            s["vy"] = -abs(s["vy"])

        # player collision instakill
        for p in player_bodies:
            if not p.get("alive"):
                continue
            body = p["body"]
            dist = math.hypot(body.position.x - s["x"], body.position.y - s["y"])
            if dist < (s["radius"] + p["radius"]):
                if callable(player_kill):
                    player_kill(p, how="by a saw")
                else:
                    p["alive"] = False

# --------------------
# entity rendering
# --------------------
def render_entities(surf):
    if not saws_data["active"]:
        return

    # 1. shadows
    for s in saws_data["saws"]:
        sx = int(s["x"])
        sy = int(s["y"])
        sr = int(s["radius"])
        shadow_surf = pygame.Surface((sr * 2 + 16, sr + 12), pygame.SRCALPHA)
        pygame.draw.ellipse(shadow_surf, (0, 0, 0, 110), (0, 0, sr * 2 + 16, sr + 12))
        surf.blit(shadow_surf, (sx - sr - 8, sy + 16))

    # 2. rotating saw sprites
    spin = saws_data["spin_angle"]
    for s in saws_data["saws"]:
        sx = int(s["x"])
        sy = int(s["y"])
        if saw_img:
            rot = pygame.transform.rotate(saw_img, spin)
            surf.blit(rot, rot.get_rect(center=(sx, sy)))
        else:
            pygame.draw.circle(surf, (220, 220, 230), (sx, sy), int(s["radius"]))
            pygame.draw.circle(surf, (70, 70, 80), (sx, sy), int(s["radius"]), width=3)
