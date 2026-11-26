import os
import math
import random
import pygame
import pymunk
import core
from minigames.common import (
    screen_bounds,
    generate_spread_positions,
    spawn_square_particles
)

# --------------------
# minigame metadata
# --------------------
name = "giant food mess"
description = "giant food sprites push from the right towards a left wall of saws!"

# --------------------
# modular asset loading
# --------------------
res_dir = os.path.join(core.res_dir, "minigames", "giant_food_mess")
bg_img = None
saw_img = None
warning_img = None

bg_path = os.path.join(res_dir, "background.png")
if os.path.exists(bg_path):
    raw_bg = pygame.image.load(bg_path)
    bg_img = pygame.transform.scale(raw_bg, (core.canvas_width, core.canvas_height))

saw_path = os.path.join(res_dir, "sawblade.png")
if os.path.exists(saw_path):
    raw_saw = pygame.image.load(saw_path)
    saw_img = pygame.transform.scale(raw_saw, (140, 140))

warning_path = os.path.join(res_dir, "warning.png")
if os.path.exists(warning_path):
    raw_warn = pygame.image.load(warning_path)
    warning_img = pygame.transform.scale(raw_warn, (114, 114))

# --------------------
# giant food mess state
# --------------------
bounds = screen_bounds

giant_data = {
    "round_time": 0.0,
    "spawn_timer": 1.5,
    "next_spawn_y": 540.0,
    "giants": [],
    "saw_spin": 0.0
}

# --------------------
# arena setup
# --------------------
def setup_arena(space):
    giant_data["round_time"] = 0.0
    giant_data["spawn_timer"] = 1.0
    giant_data["next_spawn_y"] = random.uniform(180, core.canvas_height - 180)
    giant_data["giants"].clear()
    giant_data["saw_spin"] = 0.0

    # outer walled bounds
    l = bounds["left"]
    t = bounds["top"]
    r = bounds["right"]
    b = bounds["bottom"]

    segments = [
        ((l, t), (r, t)),
        ((r, t), (r, b)),
        ((r, b), (l, b)),
        ((l, b), (l, t))
    ]
    walls = []
    for p1, p2 in segments:
        w = pymunk.Segment(space.static_body, p1, p2, 12)
        w.elasticity = 0.90
        w.friction = 0.30
        space.add(w)
        walls.append(w)

    return walls

# --------------------
# dynamic spawn positions (spawn towards center/right of arena)
# --------------------
def get_spawn_positions(num_players, avoid_zones=None):
    return generate_spread_positions(num_players, (360, 1500), (200, 880), min_dist=240.0, avoid_zones=avoid_zones)

# --------------------
# player out of bounds safety check
# --------------------
def check_out_of_bounds(p_entry):
    body = p_entry["body"]
    px = body.position.x
    py = body.position.y
    if px < -60 or px > (core.canvas_width + 60) or py < -60 or py > (core.canvas_height + 60):
        return True, (1100.0, 540.0)
    return False, None

# --------------------
# giant sprite spawner
# --------------------
def spawn_giant():
    cw = core.canvas_width
    ch = core.canvas_height

    roster = core.get_roster()
    char_entry = random.choice(roster) if roster else None
    char_img = char_entry.get("image") if char_entry else None

    # giant dimensions
    size = random.uniform(210.0, 310.0)
    start_x = cw + size // 2 + 30
    start_y = giant_data["next_spawn_y"]

    # pick the next incoming spawn lane for warning indication
    giant_data["next_spawn_y"] = random.uniform(180, ch - 180)

    # push speed steadily marches left
    spd = random.uniform(220.0, 340.0) + min(180.0, giant_data["round_time"] * 6.0)

    giant_data["giants"].append({
        "x": start_x,
        "y": start_y,
        "size": size,
        "radius": size * 0.44,
        "speed": spd,
        "image": char_img,
        "color": char_entry.get("color", (240, 160, 60)) if char_entry else (240, 160, 60),
        "name": char_entry.get("name", "giant") if char_entry else "giant"
    })

# --------------------
# bot ai steering hazards
# --------------------
def get_ai_hazards():
    hazards = []
    hazards.append({
        "type": "point",
        "pos": (60, 540),
        "radius": 180.0,
        "weight": 5.0,
        "danger_level": 2.0
    })
    for g in giant_data["giants"]:
        hazards.append({
            "type": "point",
            "pos": (g["x"], g["y"]),
            "radius": g["radius"] + 80.0,
            "weight": 4.0,
            "danger_level": 1.6
        })
    return hazards

def get_ai_target(bot_entry, alive_players):
    bx = bot_entry["body"].position.x
    by = bot_entry["body"].position.y

    if bx < 360:
        return (bx + 400, by)

    for g in giant_data["giants"]:
        dist = math.hypot(bx - g["x"], by - g["y"])
        if dist < (g["radius"] + 70.0):
            dy = by - g["y"]
            side = 1.0 if dy >= 0 else -1.0
            return (bx + 120, by + side * 280)

    return (1100.0, 540.0)

def should_bot_dash(bot_entry, alive_players, mess_mod=None):
    bx = bot_entry["body"].position.x
    if bx < 240:
        return True
    return False

# --------------------
# minigame update
# --------------------
def update(dt, player_bodies, player_kill=None, award_point=None, food_particles=None, **kwargs):
    giant_data["round_time"] += dt
    giant_data["saw_spin"] += dt * 650.0
    elapsed = giant_data["round_time"]

    # spawn interval gets significantly faster as time goes on
    giant_data["spawn_timer"] -= dt
    spawn_interval = max(0.48, 2.2 - elapsed * 0.055)
    if giant_data["spawn_timer"] <= 0:
        giant_data["spawn_timer"] = spawn_interval
        spawn_giant()
        # double spawn as round progresses
        if elapsed > 15.0 and random.random() < 0.40:
            spawn_giant()

    saw_line_x = 100.0
    alive_players = [p for p in player_bodies if p.get("alive")]
    active_giants = []

    import sound

    for g in giant_data["giants"]:
        g["x"] -= g["speed"] * dt
        gx = g["x"]
        gy = g["y"]
        gr = g["radius"]

        # push alive players to the left
        for pl in alive_players:
            if not pl.get("alive"):
                continue
            body = pl["body"]
            dx = body.position.x - gx
            dy = body.position.y - gy
            dist = math.hypot(dx, dy)
            touch_r = gr + pl.get("radius", 28.0)

            if dist < touch_r:
                push_f = max(420.0, g["speed"] * 4.2)
                body.apply_impulse_at_world_point((-push_f, dy * 1.5), body.position)
                if random.random() < 0.2:
                    sound.play("smack", volume=0.6)

        # check if giant reached the left saw wall
        if gx - gr <= saw_line_x:
            sound.play("clang", volume=0.85)
            if food_particles is not None:
                wall_sparks = [(255, 140, 30), (255, 230, 50), g["color"]]
                spawn_square_particles(food_particles, (saw_line_x, gy), wall_sparks, count=32, speed_range=(140, 620), life=0.65)
            continue

        active_giants.append(g)

    giant_data["giants"] = active_giants

    # check player contact with the left saw wall
    for pl in alive_players:
        if not pl.get("alive"):
            continue
        body = pl["body"]
        prad = pl.get("radius", 28.0)
        if body.position.x - prad <= saw_line_x + 12:
            sound.play("explosion", volume=0.90)
            if food_particles is not None:
                pcol = pl.get("color", (255, 180, 50))
                boom_colors = [(255, 40, 40), (255, 180, 50), pcol]
                spawn_square_particles(food_particles, (saw_line_x, body.position.y), boom_colors, count=48, speed_range=(140, 720), life=0.85)
            if callable(player_kill):
                player_kill(pl, how="by a saw")
            else:
                pl["alive"] = False

# --------------------
# win condition
# --------------------
def check_winner(minigame_scores, player_bodies):
    alive = [p for p in player_bodies if p.get("alive")]
    if len(alive) == 1:
        return alive[0]["slot_idx"]
    return None

# --------------------
# background rendering
# --------------------
def render_background(surf):
    if bg_img:
        surf.blit(bg_img, (0, 0))
    else:
        surf.fill((22, 24, 30))

# --------------------
# foreground entities, giant shapes, warnings, and wall of spinning saws
# --------------------
def render_foreground(surf):
    # warning indicator on right edge where giant food is coming from
    warn_y = giant_data.get("next_spawn_y", 540.0)
    flash = (int(giant_data["round_time"] * 8.0) % 2) == 0
    if flash:
        warn_x = core.canvas_width - 55
        if warning_img:
            w_rect = warning_img.get_rect(center=(warn_x, int(warn_y)))
            surf.blit(warning_img, w_rect)
        else:
            pygame.draw.polygon(surf, (255, 60, 60), [
                (warn_x - 18, warn_y - 18),
                (warn_x + 18, warn_y),
                (warn_x - 18, warn_y + 18)
            ])

    # render giant player food shapes pushing left without drawn arrows in front
    for g in giant_data["giants"]:
        gx = int(g["x"])
        gy = int(g["y"])
        sz = int(g["size"])
        img = g.get("image")

        if img:
            scaled = pygame.transform.scale(img, (sz, sz))
            surf.blit(scaled, scaled.get_rect(center=(gx, gy)))
        else:
            pygame.draw.circle(surf, g["color"], (gx, gy), int(g["radius"]))
            pygame.draw.circle(surf, core.btn_active, (gx, gy), int(g["radius"]), width=6)

    # saws rotate the other way (negative spin)
    saw_spin = -giant_data["saw_spin"]
    saw_x = 96
    num_saws = 9
    saw_gap = core.canvas_height / num_saws
    saw_rad = 42

    for i in range(num_saws):
        sy = int(saw_gap * i + saw_gap / 2)
        if saw_img:
            rotated_saw = pygame.transform.rotate(saw_img, saw_spin)
            surf.blit(rotated_saw, rotated_saw.get_rect(center=(saw_x, sy)))
        else:
            pygame.draw.circle(surf, (220, 225, 235), (saw_x, sy), saw_rad)
            pygame.draw.circle(surf, (180, 30, 30), (saw_x, sy), saw_rad, width=4)
            for blade in range(4):
                ang = math.radians(saw_spin + blade * 90.0)
                bx = saw_x + math.cos(ang) * (saw_rad + 6)
                by = sy + math.sin(ang) * (saw_rad + 6)
                pygame.draw.circle(surf, (255, 240, 240), (int(bx), int(by)), 5)
